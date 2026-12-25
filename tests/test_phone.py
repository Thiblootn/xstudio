"""Talks to a stand-in for the iTunes service and an iPhone, with real sockets and TLS."""
import plistlib
import shutil
import socket
import socketserver
import ssl
import struct
import subprocess
import threading

import pytest

from xstudio import phone
from xstudio.phone import App, InstallWatch, Phone

UDID = "00008140-000A1B2C3D4E5F67"


def test_match():
    apps = {"com.me.App.widget": {}, "com.me.App2": {}, "com.me.App.AB12CD34EF": {"Path": "/x"}}
    assert phone.match(apps, "com.me.App") == App("com.me.App.AB12CD34EF", "/x")
    assert phone.match(apps, "com.me") is None
    assert phone.match({"com.me.app": {}}, "com.me.App") == App("com.me.app", "")


def test_watch_only_accepts_a_new_installation():
    old, new = App("a.b", "/1"), App("a.b", "/2")
    w = InstallWatch("a.b")
    assert w.update([]) == phone.NO_PHONE
    assert w.update([Phone("u", "Me", old)]) == phone.OLD_COPY
    assert w.update([Phone("u", "Me", None)]) == phone.WAITING
    assert w.update([Phone("u", "Me", new)]) == phone.DONE and w.phone == "Me"
    w = InstallWatch("a.b")
    assert w.update([Phone("u", "Me", None)]) == phone.WAITING
    assert w.update([Phone("u", "Me", old)]) == phone.DONE


@pytest.fixture
def iphone(tmp_path):
    if not shutil.which("openssl"):
        pytest.skip("needs openssl")
    key, cert = tmp_path / "k.pem", tmp_path / "c.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=test", "-days", "2",
                    "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    tls.load_verify_locations(cert)
    tls.verify_mode = ssl.CERT_REQUIRED  # the iPhone checks who is asking
    record = plistlib.dumps({"HostID": "H", "SystemBUID": "B", "HostCertificate": cert.read_bytes(), "HostPrivateKey": key.read_bytes()})

    def recv(s, n):
        out = b""
        while len(out) < n:
            out += s.recv(n - len(out)) or pytest.fail("closed")
        return out

    def get(s):
        return plistlib.loads(recv(s, struct.unpack(">I", recv(s, 4))[0]))

    def put(s, d):
        b = plistlib.dumps(d)
        s.sendall(struct.pack(">I", len(b)) + b)

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            s = self.request
            m = plistlib.loads(recv(s, struct.unpack("<IIII", recv(s, 16))[0] - 16))
            kind = m["MessageType"]
            reply = {"MessageType": "Result", "Number": 0}
            if kind == "ListDevices":
                reply = {"DeviceList": [{"DeviceID": 7, "Properties": {"ConnectionType": c, "SerialNumber": UDID}} for c in srv.links]}
            elif kind == "ReadPairRecord":
                reply = {"PairRecordData": record} if srv.trusted else {"MessageType": "Result", "Number": 2}
            b = plistlib.dumps(reply)
            s.sendall(struct.pack("<IIII", len(b) + 16, 1, 8, 1) + b)
            if kind != "Connect":
                return
            if socket.ntohs(m["PortNumber"]) == 62078:
                assert get(s) == {"Label": "XStudio", "Request": "StartSession", "HostID": "H", "SystemBUID": "B"}
                put(s, {"SessionID": "1", "EnableSessionSSL": True})
                s = tls.wrap_socket(s, server_side=True)
                assert get(s)["Key"] == "DeviceName"
                put(s, {"Value": "Test iPhone"})
                assert get(s)["Service"] == "com.apple.mobile.installation_proxy"
                put(s, {"Error": "PasswordProtected"} if srv.locked else {"Port": 50001, "EnableServiceSSL": True})
            else:
                assert socket.ntohs(m["PortNumber"]) == 50001
                s = tls.wrap_socket(s, server_side=True)
                assert get(s)["Command"] == "Lookup"
                put(s, {"LookupResult": srv.apps, "Status": "Complete"})
            s.close()

    class Server(socketserver.ThreadingTCPServer):
        daemon_threads = True

    srv = Server(("127.0.0.1", 0), Handler)
    srv.links, srv.trusted, srv.locked, srv.apps = ["USB"], True, False, {}
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_reads_the_phone(iphone):
    assert phone.look("com.me.App", iphone.server_address) == [Phone(UDID, "Test iPhone", None)]
    iphone.apps = {"com.me.App.AB12CD34EF": {"Path": "/var/x"}}
    assert phone.look("com.me.App", iphone.server_address)[0].app == App("com.me.App.AB12CD34EF", "/var/x")
    iphone.links = ["Network"]
    assert phone.look("com.me.App", iphone.server_address) == []


def test_problems_are_one_kind_of_error(iphone, monkeypatch, tmp_path):
    monkeypatch.setenv("ProgramData", str(tmp_path))
    iphone.locked = True
    with pytest.raises(phone.PhoneError, match="PasswordProtected"):
        phone.look("a.b", iphone.server_address)
    iphone.trusted = False
    with pytest.raises(phone.PhoneError, match="not trusted"):
        phone.look("a.b", iphone.server_address)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        closed = s.getsockname()
    with pytest.raises(phone.PhoneError):
        phone.look("a.b", closed)
