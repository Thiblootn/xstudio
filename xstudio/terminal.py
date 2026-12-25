"""Opens real terminal windows for steps that need the user's own input."""

from __future__ import annotations

import base64
import sys
from pathlib import Path

from PySide6.QtCore import QProcess

from .config import Config

ASSETS = Path(__file__).resolve().parent / "assets"


def _started(result) -> bool:
    return bool(result[0] if isinstance(result, tuple) else result)


def linux(cfg: Config, command: str) -> bool:
    """Run a command on the Linux side in a new window that stays open.

    No semicolons: Windows Terminal would split the command line on them.
    """
    inner = f"({command}) || true && exec bash -l"
    distro = (cfg["wsl_distro"] or "").strip()
    if cfg["exec_mode"] == "wsl":
        args = ["/c", "start", "XStudio terminal", "wsl.exe"] + (["-d", distro] if distro else [])
        return _started(QProcess.startDetached("cmd.exe", args + ["--exec", "bash", "-lc", inner]))
    if sys.platform.startswith("win"):
        return _started(QProcess.startDetached("cmd.exe", ["/c", "start", "XStudio terminal", "cmd.exe", "/k", command]))
    return _started(QProcess.startDetached("x-terminal-emulator", ["-e", "bash", "-lc", inner]))


def linux_script(cfg: Config, name: str) -> bool:
    """The script travels inside the command, because WSL may not see the drive XStudio is on."""
    code = base64.b64encode((ASSETS / name).read_bytes()).decode()
    return linux(cfg, f"echo {code} | base64 -d > /tmp/xstudio-{name} && bash /tmp/xstudio-{name}")


def update_xtool(cfg: Config) -> bool:
    return linux_script(cfg, "update-xtool.sh")


def install_toolchain(cfg: Config) -> bool:
    return linux_script(cfg, "install-xtool.sh")


def windows(command: list[str]) -> bool:
    return _started(QProcess.startDetached("cmd.exe", ["/c", "start", "XStudio terminal", "cmd.exe", "/k"] + command))


def elevated(program: str, arguments: str) -> bool:
    """Start a program after the Windows administrator prompt. False when refused."""
    if not sys.platform.startswith("win"):
        return False
    import ctypes
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", program, arguments, None, 1) > 32


def elevated_script(name: str, arguments: str = "") -> bool:
    return elevated("powershell.exe", f'-NoProfile -ExecutionPolicy Bypass -File "{ASSETS / name}" {arguments}'.strip())
