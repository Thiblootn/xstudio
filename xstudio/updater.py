"""Checks GitHub Releases for a newer version, downloads it and starts the installer.

Nothing is installed without a click. The download must match the SHA-256 that
GitHub publishes for the file; without that checksum the update is refused.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import __version__, build_info

INSTALLER = "XStudio-Setup.exe"
MAX_BYTES = 400 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    page: str
    url: str
    sha256: str


def version_key(text: str) -> tuple[int, ...]:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    return tuple(int(x) for x in m.groups()) if m else ()


def is_newer(candidate: str, current: str = __version__) -> bool:
    a, b = version_key(candidate), version_key(current)
    return bool(a and b and a > b)


def parse_release(raw: bytes, repo: str) -> Release | None:
    """Returns None when the release cannot be installed safely."""
    try:
        data = json.loads(raw)
        tag = data["tag_name"]
        asset = next(a for a in data["assets"] if a["name"] == INSTALLER)
        url = asset["browser_download_url"]
        digest = asset.get("digest") or ""
    except (ValueError, KeyError, TypeError, StopIteration):
        return None
    sha = re.fullmatch(r"sha256:([0-9a-f]{64})", digest)
    if not version_key(tag) or not sha or not url.lower().startswith(f"https://github.com/{repo}/releases/download/".lower()):
        return None
    return Release(tag.lstrip("v"), data.get("body") or "", data.get("html_url") or "", url, sha.group(1))


class Updater(QObject):
    available = Signal(object)      # Release
    up_to_date = Signal()
    failed = Signal(str)
    progress = Signal(int)          # percent
    ready = Signal(str)             # path of the verified installer

    def __init__(self, parent: QObject | None = None, repo: str | None = None) -> None:
        super().__init__(parent)
        self.repo = build_info.REPO if repo is None else repo
        self.net = QNetworkAccessManager(self)
        self._busy = False

    @property
    def enabled(self) -> bool:
        return bool(re.fullmatch(r"[\w.-]+/[\w.-]+", self.repo))

    def _get(self, url: str) -> QNetworkReply:
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b"User-Agent", f"XStudio/{__version__}".encode())
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.NoLessSafeRedirectPolicy)
        req.setTransferTimeout(30_000)
        return self.net.get(req)

    def check(self) -> None:
        if not self.enabled:
            self.failed.emit("This is a local build, so it has no update source.")
            return
        reply = self._get(f"https://api.github.com/repos/{self.repo}/releases/latest")
        reply.finished.connect(lambda: self._checked(reply))

    def _checked(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply.error() == QNetworkReply.ContentNotFoundError:
            self.up_to_date.emit()  # no release yet
            return
        if reply.error() != QNetworkReply.NoError:
            self.failed.emit("Could not reach GitHub. Check your connection and try again.")
            return
        self.handle_release(bytes(reply.readAll()))

    def handle_release(self, raw: bytes) -> None:
        release = parse_release(raw, self.repo)
        if release is None:
            self.failed.emit("The latest release has no verifiable installer.")
        elif is_newer(release.version):
            self.available.emit(release)
        else:
            self.up_to_date.emit()

    def download(self, release: Release) -> None:
        if self._busy:
            return
        self._busy = True
        folder = tempfile.mkdtemp(prefix="xstudio-update-")
        path = os.path.join(folder, INSTALLER)
        out = open(path, "wb")
        digest = hashlib.sha256()
        reply = self._get(release.url)

        def read() -> None:
            chunk = bytes(reply.readAll())
            digest.update(chunk)
            out.write(chunk)
            if out.tell() > MAX_BYTES:
                reply.abort()

        def done() -> None:
            read_ok = reply.error() == QNetworkReply.NoError
            if read_ok:
                read()
            out.close()
            reply.deleteLater()
            self._busy = False
            if read_ok and digest.hexdigest() == release.sha256:
                self.ready.emit(path)
                return
            os.remove(path)
            os.rmdir(folder)
            self.failed.emit("The download was damaged and has been deleted. Try again." if read_ok
                             else "The download failed. Try again.")

        reply.readyRead.connect(read)
        reply.downloadProgress.connect(lambda got, total: self.progress.emit(int(got * 100 / total) if total > 0 else 0))
        reply.finished.connect(done)


def start_installer(path: str) -> None:
    """The installer closes XStudio, updates it and opens it again."""
    subprocess.Popen([path, "/SILENT", "/NORESTART"], close_fds=True)
