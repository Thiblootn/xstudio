"""What is installed on this PC, and what is still missing. Pure parsing + checks, no UI."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass

from . import deploy
from .config import linux_side_works
from .context import AppContext

OK, MISSING, BROKEN, CHECKING = "ok", "missing", "broken", "checking"
STEPS = ("wsl", "xtool", "sdk", "itunes", "altserver")


@dataclass(frozen=True)
class Status:
    state: str
    detail: str = ""


def parse_distros(output: str) -> list[str]:
    names = [line.strip().strip("\ufeff\x00") for line in output.replace("\x00", "").splitlines()]
    return [n for n in names if re.fullmatch(r"[A-Za-z0-9._-]+", n) and not n.lower().startswith("docker-")]


def pick_distro(distros: list[str], wanted: str) -> str:
    if wanted in distros:
        return wanted
    return next((d for d in distros if d.lower().startswith("ubuntu")), "")


def error_code(output: str) -> str:
    m = re.search(r"\b(Wsl/[\w/]+)", output)
    return m.group(1).rsplit("/", 1)[-1] if m else ""


def parse_toolchain(output: str) -> dict[str, Status]:
    """Reads the marker output of TOOLCHAIN_SCRIPT."""
    parts = dict(re.findall(r"@@(\w+)\n(.*?)(?=@@|\Z)", output.replace("\r\n", "\n"), re.S))
    swift = re.search(r"Swift version (\S+)", parts.get("swift", ""))
    xtool = re.search(r"^xtool (\d\S*)", parts.get("xtool", "").strip(), re.M)
    if swift and xtool:
        tools = Status(OK, f"Swift {swift.group(1)}, xtool {xtool.group(1)}")
    elif swift or xtool:
        tools = Status(MISSING, "xtool is missing" if swift else "Swift is missing")
    else:
        tools = Status(MISSING, "Not installed")
    sdk = parts.get("sdk", "")
    if "sdk is installed" in sdk.lower():
        return {"xtool": tools, "sdk": Status(OK, "Installed")}
    return {"xtool": tools, "sdk": Status(MISSING, "Not installed" if xtool else "Install xtool first")}


def toolchain_script(xtool: str) -> str:
    return (f"echo @@swift; swift --version 2>&1; echo @@xtool; {xtool} --version 2>&1; "
            f"echo @@sdk; {xtool} sdk status 2>&1; echo @@end")


class EnvironmentCheck:
    """Runs every check in the background and reports each step through on_status(step, Status)."""

    def __init__(self, ctx: AppContext, on_status) -> None:
        self.ctx = ctx
        self.on_status = on_status
        self.windows = sys.platform.startswith("win")

    def run(self) -> None:
        for step in STEPS:
            self.on_status(step, Status(CHECKING, "Checking"))
        if self.ctx.cfg["exec_mode"] == "wsl":
            self.ctx.capture_raw("wsl.exe", ["-l", "-q"], self._distros)
        elif not linux_side_works(self.ctx.cfg):
            self._fail_linux(Status(BROKEN, "XStudio is not set to use it"))
        else:
            self.on_status("wsl", Status(OK, f"Not used ({self.ctx.cfg['exec_mode']} mode)"))
            self._toolchain()
        self._phone()

    # Linux side -------------------------------------------------------------
    def _fail_linux(self, status: Status) -> None:
        self.on_status("wsl", status)
        for step in ("xtool", "sdk"):
            self.on_status(step, Status(MISSING, "Needs WSL first"))

    def _distros(self, code: int, out: str) -> None:
        distros = parse_distros(out) if code == 0 else []
        distro = pick_distro(distros, self.ctx.cfg["wsl_distro"])
        if not distro:
            self._fail_linux(Status(MISSING, "Ubuntu is not installed"))
            return
        if distro != self.ctx.cfg["wsl_distro"]:
            self.ctx.cfg["wsl_distro"] = distro
            self.ctx.cfg.save()
        self.ctx.capture_raw("wsl.exe", ["-d", distro, "--exec", "true"],
                             lambda c, o: self._started(distro, c, o))

    def _started(self, distro: str, code: int, out: str) -> None:
        if code != 0:
            self._fail_linux(Status(BROKEN, f"{distro} does not start {error_code(out)}".strip()))
            return
        self.on_status("wsl", Status(OK, distro))
        self._toolchain()

    def _toolchain(self) -> None:
        def done(_code: int, out: str) -> None:
            for step, status in parse_toolchain(out).items():
                self.on_status(step, status)
        self.ctx.capture_shell(toolchain_script(self.ctx.cfg["xtool_path"] or "xtool"), done)

    # iPhone side --------------------------------------------------------------
    def _phone(self) -> None:
        if not self.windows:
            for step in ("itunes", "altserver"):
                self.on_status(step, Status(MISSING, "Windows only"))
            return

        def service(_c: int, out: str) -> None:
            if "RUNNING" in out:
                self.on_status("itunes", Status(OK, "iPhone driver is running"))
            else:
                # The Microsoft Store edition runs a process instead of a service.
                self.ctx.capture_raw("tasklist", ["/FI", "IMAGENAME eq AppleMobileDeviceProcess.exe", "/NH"], process)

        def process(_c: int, out: str) -> None:
            if "applemobiledeviceprocess" in out.lower():
                self.on_status("itunes", Status(OK, "iPhone driver is running"))
            elif deploy.find_itunes():
                self.on_status("itunes", Status(BROKEN, "iTunes is there, its iPhone driver is not running"))
            else:
                self.on_status("itunes", Status(MISSING, "Not installed"))

        self.ctx.capture_raw("sc.exe", ["query", "Apple Mobile Device Service"], service)
        found = deploy.find_altserver(self.ctx.cfg["altserver_path"])
        self.on_status("altserver", Status(OK, "Installed") if found else Status(MISSING, "Not installed"))
