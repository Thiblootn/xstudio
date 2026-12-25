"""App icon handling and hand-off to AltServer. No UI code in here."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

ICON_PATH = "Resources/AppIcon.png"
ICON_SIZE = 1024


def set_icon(project: str, source: str) -> str:
    """Turn any image into a square, opaque PNG and register it in xtool.yml."""
    yml = Path(project) / "xtool.yml"
    if not yml.is_file():
        raise ValueError("xtool.yml not found in this project.")
    src = QImage(source)
    if src.isNull():
        raise ValueError("This image could not be read. Use a PNG or JPG.")

    scaled = src.scaled(ICON_SIZE, ICON_SIZE, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QImage(ICON_SIZE, ICON_SIZE, QImage.Format_RGB888)  # iOS shows transparency as black
    out.fill(QColor("white"))
    p = QPainter(out)
    p.drawImage((ICON_SIZE - scaled.width()) // 2, (ICON_SIZE - scaled.height()) // 2, scaled)
    p.end()

    target = Path(project) / ICON_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    if not out.save(str(target), "PNG"):
        raise ValueError(f"Could not write {target}")

    text = yml.read_text(encoding="utf-8")
    line = f"iconPath: {ICON_PATH}"
    if re.search(r"(?m)^iconPath:.*$", text):
        text = re.sub(r"(?m)^iconPath:.*$", line, text)
    else:
        text = text.rstrip("\n") + f"\n{line}\n"
    yml.write_text(text, encoding="utf-8", newline="\n")
    return str(target)


def current_icon(project: str) -> str:
    try:
        text = (Path(project) / "xtool.yml").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"(?m)^iconPath:\s*(\S.*?)\s*$", text)
    path = Path(project) / m.group(1).strip("\"'") if m else None
    return str(path) if path and path.is_file() else ""


def bundle_id(project: str) -> str:
    try:
        text = (Path(project) / "xtool.yml").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"(?m)^bundleID:\s*[\"']?([\w.-]+)", text)
    return m.group(1) if m else ""


def set_bundle_id(project: str, value: str) -> None:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*(\.[A-Za-z0-9-]+)+", value):
        raise ValueError("Use a bundle ID such as com.yourname.app: letters, digits, dots and hyphens.")
    yml = Path(project) / "xtool.yml"
    text = yml.read_text(encoding="utf-8")
    line = f"bundleID: {value}"
    text = re.sub(r"(?m)^bundleID:.*$", line, text) if re.search(r"(?m)^bundleID:", text) \
        else text.rstrip("\n") + f"\n{line}\n"
    yml.write_text(text, encoding="utf-8", newline="\n")


def newest_ipa(project: str) -> str:
    files = sorted((Path(project) / "xtool").glob("*.ipa"), key=lambda f: f.stat().st_mtime)
    return os.path.normpath(str(files[-1])) if files else ""


def find_altserver(configured: str = "") -> str:
    candidates = [configured] if configured else []
    for var in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(var)
        if base:
            candidates.append(os.path.join(base, "AltServer", "AltServer.exe"))
    return next((c for c in candidates if os.path.isfile(c)), "")


def find_itunes() -> str:
    base = os.environ.get("ProgramFiles", "")
    path = os.path.join(base, "iTunes", "iTunes.exe")
    return path if base and os.path.isfile(path) else ""


def altserver_running() -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq AltServer.exe", "/NH"],
            capture_output=True, text=True, errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "altserver.exe" in out.lower()


def show_in_folder(path: str) -> None:
    if sys.platform.startswith("win"):
        subprocess.Popen(f'explorer /select,"{path}"')
