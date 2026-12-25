import hashlib
import json
import os
import sys

import pytest
from PySide6.QtGui import QColor, QImage

from xstudio import deploy, hints, updater, xtool
from xstudio import config
from xstudio.config import Config
from xstudio.environment import MISSING, OK, parse_distros, parse_toolchain, pick_distro, error_code
from xstudio.runner import CommandRunner, win_to_wsl_path

REPO = "owner/xstudio"


def release(**changes) -> bytes:
    asset = {"name": updater.INSTALLER, "digest": "sha256:" + "a" * 64,
             "browser_download_url": f"https://github.com/{REPO}/releases/download/v9.0.0/{updater.INSTALLER}"}
    asset.update(changes)
    return json.dumps({"tag_name": "v9.0.0", "body": "notes", "assets": [asset]}).encode()


def test_wsl_paths():
    assert win_to_wsl_path(r"F:\my apps\x") == "/mnt/f/my apps/x"
    assert win_to_wsl_path("/home/me") == "/home/me"


def test_wsl_command_quotes_spaces():
    cfg = Config()
    program, args, _ = CommandRunner(cfg)._wrap(["new", "A b"], r"C:\my app")
    assert program == "wsl.exe"
    assert args == ["-d", "Ubuntu", "--exec", "bash", "-lc", "cd '/mnt/c/my app' && xtool new 'A b'"]


def test_commands_never_block_or_prompt():
    assert "--no-wait" in xtool.devices()
    assert "--skip-setup" in xtool.new_project("App")


def test_distros():
    names = parse_distros("Ubuntu\r\ndocker-desktop\r\nDebian\r\n")
    assert names == ["Ubuntu", "Debian"]
    assert pick_distro(names, "Debian") == "Debian"
    assert pick_distro(["Ubuntu-24.04"], "Ubuntu") == "Ubuntu-24.04"
    assert pick_distro(["Debian"], "Ubuntu") == ""
    assert error_code("Foutcode: Wsl/Service/CreateInstance/CreateVm/HCS/ERROR_NOT_FOUND") == "ERROR_NOT_FOUND"


def test_toolchain_states():
    full = "@@swift\nSwift version 6.4.4 (x)\n@@xtool\nxtool 1.26.0\n@@sdk\nDarwin SDK is installed\n@@end\n"
    assert {k: v.state for k, v in parse_toolchain(full).items()} == {"xtool": OK, "sdk": OK}
    no_sdk = full.replace("Darwin SDK is installed", "Not installed")
    assert parse_toolchain(no_sdk)["sdk"].state == MISSING
    nothing = "@@swift\nbash: swift: command not found\n@@xtool\nbash: xtool: command not found\n@@sdk\nbash: xtool: command not found\n@@end\n"
    assert {v.state for v in parse_toolchain(nothing).values()} == {MISSING}


def test_versions():
    assert updater.is_newer("v0.10.0", "0.9.9")
    assert not updater.is_newer("v0.3.0", "0.3.0")
    assert not updater.is_newer("nightly", "0.3.0")


def test_release_needs_checksum_and_own_repo():
    assert updater.parse_release(release(), REPO).version == "9.0.0"
    assert updater.parse_release(release(digest=None), REPO) is None
    assert updater.parse_release(release(browser_download_url="https://evil.example/x.exe"), REPO) is None
    assert updater.parse_release(release(name="other.exe"), REPO) is None
    assert updater.parse_release(b"<html>", REPO) is None


@pytest.mark.parametrize("good", [True, False])
def test_download_is_verified(qtbot_loop, server, good):
    data = os.urandom(200_000)
    server.files["/s.exe"] = data
    digest = hashlib.sha256(data if good else b"other").hexdigest()
    up = updater.Updater(repo=REPO)
    got = {}
    up.ready.connect(lambda p: got.update(path=p))
    up.failed.connect(lambda t: got.update(error=t))
    up.download(updater.Release("9.0.0", "", "", server.url + "/s.exe", digest))
    qtbot_loop(lambda: got)
    if good:
        assert open(got["path"], "rb").read() == data
    else:
        assert "damaged" in got["error"]


def test_project_files(tmp_path):
    (tmp_path / "xtool.yml").write_text("version: 1\nbundleID: com.example.a\n")
    deploy.set_bundle_id(str(tmp_path), "com.me.app")
    assert deploy.bundle_id(str(tmp_path)) == "com.me.app"
    with pytest.raises(ValueError):
        deploy.set_bundle_id(str(tmp_path), "no spaces allowed")
    img = QImage(300, 100, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    img.save(str(tmp_path / "in.png"))
    for _ in range(2):
        deploy.set_icon(str(tmp_path), str(tmp_path / "in.png"))
    out = QImage(deploy.current_icon(str(tmp_path)))
    assert (out.width(), out.height(), out.hasAlphaChannel()) == (1024, 1024, False)
    assert (tmp_path / "xtool.yml").read_text().count("iconPath") == 1


def test_hints():
    assert "login identity" in hints.explain("Error: possible environment mismatch. (-29004)")[0]
    assert "virtual machine" in hints.explain("Wsl/Service/CreateInstance/CreateVm/HCS/ERROR_NOT_FOUND")[0]
    assert "xtool is not installed" in hints.explain("bash: line 1: xtool: command not found")[0]
    assert hints.explain("Build complete!") is None


def test_broken_settings_do_not_crash(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr("xstudio.config.CONFIG_PATH", path)
    path.write_text('{"cobweb_nodes": "many", "accent": "#112233", "unknown": 1}')
    cfg = Config.load()
    assert cfg["cobweb_nodes"] == 80 and cfg["accent"] == "#112233" and "unknown" not in cfg.data
    path.write_text("{broken")
    assert Config.load()["exec_mode"] == "wsl"


def test_a_linux_side_that_cannot_work_is_noticed():
    works = config.linux_side_works
    cfg = Config()
    assert works(cfg, "win32")
    cfg["exec_mode"] = "custom"
    assert not works(cfg, "win32") and works(cfg, "linux")
    cfg["exec_custom_prefix"] = "docker exec -i xtool"
    assert works(cfg, "win32")
    cfg["exec_custom_prefix"] = 'bad "quote'
    assert not works(cfg, "win32")
    cfg["exec_mode"] = "native"
    assert not works(cfg, "win32")


def test_a_broken_linux_side_is_repaired_at_start(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    works = config.linux_side_works
    path.write_text('{"exec_mode": "custom", "last_project": "x"}')
    monkeypatch.setattr("xstudio.config.CONFIG_PATH", path)
    monkeypatch.setattr("xstudio.config.linux_side_works", lambda c: works(c, "win32"))
    assert Config.load()["exec_mode"] == "wsl" and Config.load()["last_project"] == "x"


def test_update_scripts_are_lf_and_valid():
    import subprocess
    from pathlib import Path
    for name in ("install-xtool.sh", "update-xtool.sh"):
        path = Path("xstudio/assets") / name
        assert b"\r" not in path.read_bytes(), f"{name} must use LF line endings"
        if not sys.platform.startswith("win"):  # there, bash is WSL and may have no Linux installed
            subprocess.run(["bash", "-n", str(path)], check=True)


def test_drives_that_wsl_may_miss():
    from xstudio.runner import drives_in
    assert drives_in("/mnt/e/Tools/Xcode.xip", "F:\\apps\\x", "C:\\x", "/mnt/c/x", "/mnt/wsl/x", "sdk", None) == ["e", "f"]
    assert drives_in("https://x", "--no-wait", "/home/me") == []


def test_unreadable_drive_is_explained():
    from xstudio.hints import explain
    for text in ("Error: Could not read file or directory at path '/mnt/e/a/Xcode_27.3.xip'.",
                 "bash: line 1: cd: /mnt/e/App: No such file or directory"):
        assert "C: drive" in explain(text)[1]


def test_scripts_fit_in_a_windows_command_line(monkeypatch):
    import base64
    from xstudio import terminal
    sent = []
    monkeypatch.setattr(terminal, "linux", lambda _c, command: sent.append(command) or True)
    assert terminal.update_xtool(Config()) and terminal.install_toolchain(Config())
    for command, name in zip(sent, ("update-xtool.sh", "install-xtool.sh")):
        assert len(command) < 7800 and ";" not in command and '"' not in command and "%" not in command
        assert base64.b64decode(command.split()[1]) == (terminal.ASSETS / name).read_bytes()


def test_builds_travel_with_their_script():
    runner = CommandRunner(Config())
    program, args, _ = runner._wrap(["dev", "build", "--ipa"], "C:\\my apps\\x")
    assert args[-1].startswith("cd '/mnt/c/my apps/x' && ") and args[-1].endswith("build.sh xtool dev build --ipa")
    assert len(args[-1]) < 8000 and '"' not in args[-1]
    assert runner.pretty(["dev", "build", "--ipa"], "C:\\x") == "wsl.exe -d Ubuntu --exec bash -lc cd /mnt/c/x && xtool dev build --ipa"
    assert "build.sh" not in runner._wrap(["devices"], "C:\\x")[1][-1]
