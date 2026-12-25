"""
Config - all tunable settings live here, config-variable driven.

Settings persist to %APPDATA%/XStudio/settings.json (falls back to ~/.xstudio).
Edit DEFAULTS to change built-in defaults, or change them live in the Settings page.
"""

from __future__ import annotations

import copy
import json
import os
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Built-in defaults - every knob the app exposes.
# ---------------------------------------------------------------------------
DEFAULTS: dict[str, Any] = {
    # --- How xtool gets executed -------------------------------------------
    #   "wsl"    -> run through: wsl.exe -d <distro> -- bash -lc "..."  (Windows)
    #   "native" -> run xtool directly (Linux / macOS, or native Windows build)
    #   "custom" -> use exec_custom_prefix as the command prefix
    "exec_mode": "wsl",
    "wsl_distro": "Ubuntu",      # empty = default WSL distro
    "xtool_path": "xtool",       # command or absolute path to the xtool binary
    "exec_custom_prefix": "",    # e.g. "docker exec xtool" (space separated)

    "altserver_path": "",        # empty = look in Program Files

    # --- iOS / project defaults --------------------------------------------
    "default_bundle_prefix": "com.example",
    "check_updates": True,
    "projects": [],              # list of {"name": str, "path": str}
    "last_project": "",          # path of last opened project
    "last_udid": "",             # last selected device udid

    # --- Appearance (cobweb look) ------------------------------------------
    "accent": "#4ea1ff",
    "accent_2": "#8a5bff",
    "bg": "#0b0d12",
    "bg_panel": "#12151d",
    "cobweb_enabled": True,
    "cobweb_nodes": 80,          # number of drifting nodes
    "cobweb_link_dist": 150,     # px distance to draw a link between nodes
    "cobweb_speed": 0.35,        # node drift speed
    "cobweb_fps": 30,

    # --- Console ------------------------------------------------------------
    "console_font": "Consolas",
    "console_font_size": 10,
    "clear_console_on_run": True,

    # --- Window -------------------------------------------------------------
    "win_w": 1180,
    "win_h": 760,
}


def _config_dir() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        p = Path(base) / "XStudio"
    else:
        p = Path.home() / ".xstudio"
    p.mkdir(parents=True, exist_ok=True)
    return p


def linux_side_works(cfg, platform: str = sys.platform) -> bool:
    """False for settings that cannot work on Windows, where xtool only runs inside something else."""
    if not platform.startswith("win") or cfg["exec_mode"] == "wsl":
        return True
    try:
        return cfg["exec_mode"] == "custom" and bool(shlex.split(cfg["exec_custom_prefix"]))
    except ValueError:  # unbalanced quotes
        return False


CONFIG_PATH = _config_dir() / "settings.json"


@dataclass
class Config:
    persistent: bool = True  # False: never touch the settings file
    data: dict[str, Any] = field(default_factory=lambda: copy.deepcopy(DEFAULTS))

    # dict-style access ------------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self.data.get(key, DEFAULTS.get(key))

    def __setitem__(self, key: str, value: Any) -> None:
        self.data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, DEFAULTS.get(key, default))

    # persistence ------------------------------------------------------------
    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        try:
            if CONFIG_PATH.exists():
                saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                cfg.data = {**copy.deepcopy(DEFAULTS), **{k: v for k, v in saved.items()
                                                 if k in DEFAULTS and type(v) is type(DEFAULTS[k])}}
        except Exception:
            # Corrupt config -> fall back to defaults, never crash on start.
            cfg.data = copy.deepcopy(DEFAULTS)
        if not linux_side_works(cfg):
            cfg["exec_mode"] = "wsl"
        return cfg

    def save(self) -> None:
        if not self.persistent:
            return
        try:
            CONFIG_PATH.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except Exception:
            pass

    # project helpers --------------------------------------------------------
    def projects(self) -> list[dict[str, str]]:
        return list(self.data.get("projects", []))

    def add_project(self, name: str, path: str) -> None:
        projs = [p for p in self.projects() if p.get("path") != path]
        projs.insert(0, {"name": name, "path": path})
        self.data["projects"] = projs[:30]
        self.save()

    def remove_project(self, path: str) -> None:
        self.data["projects"] = [p for p in self.projects() if p.get("path") != path]
        self.save()
