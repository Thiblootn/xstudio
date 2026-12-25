"""Shared application context passed to every page."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from .config import Config
from .runner import CommandRunner, process_env


class AppContext(QObject):
    project_changed = Signal(str)   # active project path
    devices_changed = Signal(list)  # list of (udid, name)
    busy_changed = Signal(bool)

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        self.runner = CommandRunner(cfg, self)
        self.devices: list[tuple[str, str]] = []
        self._captures: list[QProcess] = []
        self.runner.started.connect(lambda _c: self.busy_changed.emit(True))
        self.runner.finished.connect(lambda _c: self.busy_changed.emit(False))

    def capture(self, xtool_args: list[str], cwd: Optional[str], on_done) -> None:
        """Run an xtool command silently; on_done(code, text) gets the full output."""
        program, args, native_cwd = self.runner._wrap(xtool_args, cwd)
        mount = self.runner.mount(cwd, *xtool_args)
        if mount:
            self.capture_raw(*mount, lambda _c, _t: self.capture_raw(program, args, on_done, native_cwd))
        else:
            self.capture_raw(program, args, on_done, native_cwd)

    def capture_shell(self, script: str, on_done) -> None:
        """Run a shell script on the Linux side."""
        program, args = self.runner.shell(script)
        self.capture_raw(program, args, on_done)

    def capture_raw(self, program: str, args: list[str], on_done, cwd: Optional[str] = None,
                    timeout_ms: int = 60_000) -> None:
        proc = QProcess(self)
        proc.setProcessEnvironment(process_env())
        if cwd:
            proc.setWorkingDirectory(cwd)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        self._captures.append(proc)
        timer = QTimer(proc)
        timer.setSingleShot(True)
        timer.timeout.connect(proc.kill)

        def finish(code: int, text: str) -> None:
            if proc not in self._captures:
                return
            self._captures.remove(proc)
            proc.deleteLater()
            on_done(code, text)

        def failed(err) -> None:
            if err == QProcess.FailedToStart:
                finish(-1, proc.errorString())

        proc.finished.connect(
            lambda code, _s: finish(int(code), bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")))
        proc.errorOccurred.connect(failed)
        timer.start(timeout_ms)
        proc.start(program, args)

    def shutdown(self) -> None:
        for proc in list(self._captures):
            self._captures.remove(proc)
            proc.kill()
            proc.waitForFinished(500)
        self.runner.stop()

    # active project ---------------------------------------------------------
    @property
    def project(self) -> str:
        return self.cfg["last_project"] or ""

    def set_project(self, path: str) -> None:
        self.cfg["last_project"] = path
        self.cfg.save()
        self.project_changed.emit(path)

    # active device ----------------------------------------------------------
    @property
    def udid(self) -> Optional[str]:
        return self.cfg["last_udid"] or None

    def set_udid(self, udid: str) -> None:
        self.cfg["last_udid"] = udid or ""
        self.cfg.save()
