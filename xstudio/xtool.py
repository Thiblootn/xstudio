"""
xtool command builders.

Each function returns the argument list (without the `xtool` binary itself -
the runner prepends that). Keeping them here means the whole xtool surface is
in one place and easy to extend as xtool grows.
"""

from __future__ import annotations


def version() -> list[str]:
    return ["--version"]


def help_() -> list[str]:
    return ["--help"]


# --- setup / services -------------------------------------------------------
def setup() -> list[str]:
    return ["setup"]


def auth_status() -> list[str]:
    return ["auth", "status"]


def sdk_status() -> list[str]:
    return ["sdk", "status"]


def sdk_install(xip_path: str | None = None) -> list[str]:
    args = ["sdk", "install"]
    if xip_path:
        args += [xip_path]
    return args


# --- projects ---------------------------------------------------------------
def new_project(name: str) -> list[str]:
    # Without --skip-setup xtool starts asking login questions first.
    return ["new", name, "--skip-setup"]


def build(release: bool = False, ipa: bool = False) -> list[str]:
    args = ["dev", "build"]
    if release:
        args += ["--configuration", "release"]
    if ipa:
        args += ["--ipa"]
    return args


def run(udid: str | None = None, release: bool = False) -> list[str]:
    args = ["dev", "run"]
    if release:
        args += ["--configuration", "release"]
    if udid:
        args += ["--udid", udid]
    return args


# --- devices ----------------------------------------------------------------
def devices() -> list[str]:
    # Default is --wait, which blocks forever when nothing is plugged in.
    return ["devices", "--no-wait"]


def install(artifact_path: str, udid: str | None = None) -> list[str]:
    args = ["install", artifact_path]
    if udid:
        args += ["--udid", udid]
    return args


def uninstall(bundle_id: str, udid: str | None = None) -> list[str]:
    args = ["uninstall", bundle_id]
    if udid:
        args += ["--udid", udid]
    return args


def launch(bundle_id: str, udid: str | None = None) -> list[str]:
    args = ["launch", bundle_id]
    if udid:
        args += ["--udid", udid]
    return args
