"""Asks a connected iPhone whether an app is installed. Read-only, standard library only.

Windows: Apple's own iTunes service listens on 127.0.0.1:27015 and forwards connections to the
iPhone over the cable. The pairing made when you tapped Trust is used, nothing new is paired.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import socket
import ssl
import struct
import tempfile
from dataclasses import dataclass
from pathlib import Path

MUX = ("127.0.0.1", 27015)
LOCKDOWN_PORT = 62078
TIMEOUT = 6.0
MAX_REPLY = 64 * 1024 * 1024


class PhoneError(Exception):
    pass


@dataclass(frozen=True)
class App:
    bundle_id: str
    path: str  # iOS gives every installation a new folder


@dataclass(frozen=True)
class Phone:
    udid: str
    name: str
    app: App | None


def _read(sock, count: int) -> bytes:
    if count > MAX_REPLY:
        raise PhoneError("Unexpected reply")
    data = bytearray()
    while len(data) < count:
        chunk = sock.recv(min(count - len(data), 65536))
        if not chunk:
            raise PhoneError("The connection was closed")
        data += chunk
    return bytes(data)


def _mux(address, message: dict):
    """Send one request to the iTunes service. Returns the open socket and the answer."""
    sock = socket.create_connection(address, TIMEOUT)
    try:
        body = plistlib.dumps({"ClientVersionString": "XStudio", "ProgName": "XStudio", "kLibUSBMuxVersion": 3, **message})
        sock.sendall(struct.pack("<IIII", len(body) + 16, 1, 8, 1) + body)
        size = struct.unpack("<IIII", _read(sock, 16))[0]
        return sock, plistlib.loads(_read(sock, size - 16))
    except BaseException:
        sock.close()
        raise


def _ask(address, message: dict) -> dict:
    sock, reply = _mux(address, message)
    sock.close()
    return reply


def _connect(address, device_id: int, port: int):
    sock, reply = _mux(address, {"MessageType": "Connect", "DeviceID": device_id, "PortNumber": socket.htons(port)})
    if reply.get("Number") != 0:
        sock.close()
        raise PhoneError("The iPhone refused the connection")
    return sock


def _call(sock, message: dict) -> dict:
    body = plistlib.dumps(message)
    sock.sendall(struct.pack(">I", len(body)) + body)
    reply = plistlib.loads(_read(sock, struct.unpack(">I", _read(sock, 4))[0]))
    if reply.get("Error"):
        raise PhoneError(str(reply["Error"]))
    return reply


def _pairing(address, udid: str) -> dict:
    raw = _ask(address, {"MessageType": "ReadPairRecord", "PairRecordID": udid}).get("PairRecordData")
    if not raw:
        path = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Apple" / "Lockdown" / f"{udid}.plist"
        try:
            raw = path.read_bytes()
        except OSError:
            raise PhoneError("This PC is not trusted by the iPhone yet") from None
    return plistlib.loads(raw)


def _tls(record: dict) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # The iPhone has a self-made certificate, and older ones use old algorithms.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.set_ciphers("ALL:!aNULL:!eNULL:@SECLEVEL=0")
    context.options |= 0x4  # OP_LEGACY_SERVER_CONNECT
    folder = tempfile.mkdtemp(prefix="xstudio-")  # Python only loads a key from a file
    try:
        path = os.path.join(folder, "pair.pem")
        with open(path, "wb") as f:
            f.write(record["HostCertificate"].strip() + b"\n" + record["HostPrivateKey"].strip() + b"\n")
        context.load_cert_chain(path)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return context


def _apps(address, device_id: int, udid: str) -> tuple[str, dict]:
    record = _pairing(address, udid)
    tls = _tls(record)
    sock = _connect(address, device_id, LOCKDOWN_PORT)
    try:
        session = _call(sock, {"Label": "XStudio", "Request": "StartSession",
                               "HostID": record["HostID"], "SystemBUID": record["SystemBUID"]})
        if session.get("EnableSessionSSL"):
            sock = tls.wrap_socket(sock)
        name = _call(sock, {"Label": "XStudio", "Request": "GetValue", "Key": "DeviceName"}).get("Value", "iPhone")
        service = _call(sock, {"Label": "XStudio", "Request": "StartService", "Service": "com.apple.mobile.installation_proxy"})
        proxy = _connect(address, device_id, service["Port"])
        try:
            if service.get("EnableServiceSSL"):
                proxy = tls.wrap_socket(proxy)
            reply = _call(proxy, {"Command": "Lookup", "ClientOptions": {
                "ApplicationType": "User", "ReturnAttributes": ["CFBundleIdentifier", "Path"]}})
        finally:
            proxy.close()
    finally:
        sock.close()
    return str(name), reply.get("LookupResult") or {}


def match(apps: dict, bundle_id: str) -> App | None:
    """AltServer adds the team of a free Apple ID to the end of the bundle ID."""
    wanted = bundle_id.lower()
    for found, info in apps.items():
        head, _, team = found.lower().rpartition(".")
        if found.lower() == wanted or (head == wanted and len(team) == 10 and team.isalnum()):
            return App(found, str(info.get("Path", "")))
    return None


def look(bundle_id: str, address=MUX) -> list[Phone]:
    """Every phone on a cable, and the app on it. Raises PhoneError when that cannot be read."""
    try:
        devices = _ask(address, {"MessageType": "ListDevices"}).get("DeviceList", [])
        phones = []
        for device in devices:
            info = device.get("Properties", {})
            if info.get("ConnectionType") != "USB":
                continue
            udid = info["SerialNumber"]
            name, apps = _apps(address, device["DeviceID"], udid)
            phones.append(Phone(udid, name, match(apps, bundle_id)))
        return phones
    except PhoneError:
        raise
    except (OSError, ssl.SSLError, plistlib.InvalidFileException, struct.error, KeyError, ValueError, TypeError, AttributeError) as e:
        raise PhoneError(f"{type(e).__name__}: {e}") from e


NO_PHONE, UNREADABLE, WAITING, OLD_COPY, DONE = "no phone", "unreadable", "waiting", "old copy", "done"


class InstallWatch:
    """Tells a fresh installation apart from a copy that was already on the phone."""

    def __init__(self, bundle_id: str) -> None:
        self.bundle_id = bundle_id
        self.before: dict[str, App | None] = {}
        self.phone = ""

    def update(self, phones: list[Phone]) -> str:
        if not phones:
            return NO_PHONE
        state = WAITING
        for phone in phones:
            first = self.before.setdefault(phone.udid, phone.app)
            if phone.app and phone.app != first:
                self.phone = phone.name
                return DONE
            if phone.app:
                state = OLD_COPY
        return state
