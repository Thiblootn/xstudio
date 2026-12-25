"""
CommandRunner - runs xtool commands and streams their output live.

Wraps QProcess so the GUI stays responsive and the console updates line by
line. Knows how to translate a Windows path into a WSL /mnt path and how to
wrap a command for WSL, native or custom execution.
"""

from __future__ import annotations

import re
import shlex
from typing import Optional

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from .config import Config


_WIN_DRIVE = re.compile(r"^([A-Za-z]):[\\/](.*)$")


def win_to_wsl_path(path: str) -> str:
    """C:\\Users\\x -> /mnt/c/Users/x .  Non-Windows paths are returned as-is."""
    if not path:
        return path
    m = _WIN_DRIVE.match(path)
    if not m:
        return path.replace("\\", "/")
    drive, rest = m.group(1).lower(), m.group(2).replace("\\", "/")
    return f"/mnt/{drive}/{rest}"


def process_env() -> QProcessEnvironment:
    env = QProcessEnvironment.systemEnvironment()
    env.insert("WSL_UTF8", "1")  # wsl.exe prints UTF-16 otherwise
    return env


class CommandRunner(QObject):
    output = Signal(str, bool)   # (text, is_error)
    started = Signal(str)        # pretty command string
    finished = Signal(int)       # exit code (-1 = failed to start)

    def __init__(self, cfg: Config, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.proc: Optional[QProcess] = None
        self.stopped = False

    # ------------------------------------------------------------------ state
    def is_running(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def stop(self) -> None:
        if self.is_running():
            self.stopped = True
            self.proc.kill()

    def send(self, text: str) -> None:
        """Answer a prompt of the running command."""
        if self.is_running():
            self.proc.write((text + "\n").encode("utf-8"))

    def host_path(self, path: str) -> str:
        """Path of a file as the xtool process sees it."""
        return win_to_wsl_path(path) if self.cfg["exec_mode"] == "wsl" else path

    # --------------------------------------------------------------- building
    def _wrap(self, xtool_args: list[str], cwd: Optional[str]) -> tuple[str, list[str], Optional[str]]:
        """Return (program, args, native_cwd) for the chosen exec mode."""
        mode = self.cfg["exec_mode"]
        xtool = self.cfg["xtool_path"] or "xtool"

        if mode == "wsl":
            inner = ""
            if cwd:
                inner += f"cd {shlex.quote(win_to_wsl_path(cwd))} && "
            inner += " ".join([shlex.quote(xtool)] + [shlex.quote(a) for a in xtool_args])
            args = []
            distro = (self.cfg["wsl_distro"] or "").strip()
            if distro:
                args += ["-d", distro]
            # --exec skips the default shell, so quoting is only parsed once.
            args += ["--exec", "bash", "-lc", inner]
            return "wsl.exe", args, None

        if mode == "custom":
            prefix = shlex.split(self.cfg["exec_custom_prefix"] or "")
            if not prefix:
                return xtool, xtool_args, cwd
            return prefix[0], prefix[1:] + [xtool] + xtool_args, cwd

        # native
        return xtool, xtool_args, cwd

    def shell(self, script: str) -> tuple[str, list[str]]:
        """Program + args that run a login shell script where xtool lives."""
        mode = self.cfg["exec_mode"]
        if mode == "wsl":
            distro = (self.cfg["wsl_distro"] or "").strip()
            return "wsl.exe", (["-d", distro] if distro else []) + ["--exec", "bash", "-lc", script]
        prefix = shlex.split(self.cfg["exec_custom_prefix"] or "") if mode == "custom" else []
        cmd = prefix + ["bash", "-lc", script]
        return cmd[0], cmd[1:]

    def pretty(self, xtool_args: list[str], cwd: Optional[str]) -> str:
        program, args, _ = self._wrap(xtool_args, cwd)
        return " ".join([program] + args)

    # ----------------------------------------------------------------- run
    def run(self, xtool_args: list[str], cwd: Optional[str] = None) -> bool:
        if self.is_running():
            self.output.emit("A command is already running. Stop it first.\n", True)
            return False

        program, args, native_cwd = self._wrap(xtool_args, cwd)

        self.stopped = False
        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(process_env())
        self.proc.setProcessChannelMode(QProcess.SeparateChannels)
        if native_cwd:
            self.proc.setWorkingDirectory(native_cwd)
        self.proc.readyReadStandardOutput.connect(self._on_stdout)
        self.proc.readyReadStandardError.connect(self._on_stderr)
        self.proc.finished.connect(self._on_finished)
        self.proc.errorOccurred.connect(self._on_error)

        self.started.emit(" ".join([program] + args))
        self.proc.start(program, args)
        return True

    # ----------------------------------------------------------------- slots
    def _on_stdout(self) -> None:
        if self.proc:
            data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
            if data:
                self.output.emit(data, False)

    def _on_stderr(self) -> None:
        if self.proc:
            data = bytes(self.proc.readAllStandardError()).decode("utf-8", "replace")
            if data:
                self.output.emit(data, True)

    def _on_finished(self, code: int, _status) -> None:
        self.finished.emit(int(code))

    def _on_error(self, err) -> None:
        if err != QProcess.FailedToStart:
            return  # a crash/kill also emits finished()
        if self.proc:
            self.output.emit(
                f"\nCould not start: {self.proc.errorString()}\n"
                f"Check the Linux side in Settings.\n",
                True,
            )
        self.finished.emit(-1)
