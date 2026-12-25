"""Entry point."""

from __future__ import annotations

import sys

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket, QSslSocket
from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__
from .config import Config
from .ui.main_window import MainWindow
from .ui.widgets import ASSETS

INSTANCE = "xstudio-single-instance"


def self_test() -> int:
    """Used by the release build: starts the real window and checks the packaged files."""
    needed = ("logo.svg", "check.svg", "install-xtool.sh", "repair-wsl.ps1", "iphone-driver.ps1", "update-xtool.sh")
    missing = [n for n in needed if not (ASSETS / n).is_file()]
    crlf = b"\r" in (ASSETS / "install-xtool.sh").read_bytes() if not missing else False
    win = MainWindow(Config(persistent=False), auto_check=False)
    win.show()
    QTimer.singleShot(1200, QApplication.quit)
    QApplication.exec()
    win.ctx.shutdown()
    ok = not missing and not crlf and QSslSocket.supportsSsl() and not win.grab().isNull()
    return 0 if ok else 1


def main() -> int:
    if sys.platform.startswith("win"):
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("XStudio.App")
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    if "--self-test" in sys.argv:
        return self_test()

    probe = QLocalSocket()
    probe.connectToServer(INSTANCE)
    if probe.waitForConnected(300):  # already open: bring that window forward
        return 0
    QLocalServer.removeServer(INSTANCE)
    server = QLocalServer()
    server.listen(INSTANCE)
    win = MainWindow(Config.load())

    def show() -> None:
        win.showNormal() if win.isMinimized() else win.show()
        win.raise_()
        win.activateWindow()
    server.newConnection.connect(show)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
