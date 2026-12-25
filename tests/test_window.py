import os
import sys

import pytest

from xstudio import deploy, updater
from xstudio.config import Config
from xstudio.environment import STEPS, Status
from xstudio.ui.main_window import MainWindow

pytestmark = pytest.mark.skipif(sys.platform.startswith("win"), reason="uses a shell script as a stand-in for xtool")


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setattr("xstudio.config.CONFIG_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(deploy, "altserver_running", lambda: True)
    project = tmp_path / "Demo App"
    (project / "xtool").mkdir(parents=True)
    (project / "xtool.yml").write_text("version: 1\nbundleID: com.example.demo\n")
    fake = tmp_path / "xtool.sh"
    fake.write_text('#!/bin/sh\n[ -f fail ] && { echo "a.swift:1:2: error: oops" >&2; exit 1; }\n'
                    'printf "10%%\\r50%%\\r"; echo x > xtool/Demo.ipa; echo "100%"\n')
    fake.chmod(0o755)
    cfg = Config()
    cfg.data.update(exec_mode="native", xtool_path=str(fake))
    cfg.add_project("Demo", str(project))
    win = MainWindow(cfg, auto_check=False)
    win.show()
    win.projects.open(str(project))
    win.demo = project
    yield win
    win.close()


def test_build_and_install(window, qtbot_loop):
    window.build._to_phone()
    qtbot_loop(lambda: window.build.result.isVisible())
    assert window.build.ipa.endswith("Demo.ipa")
    assert "50%" not in window.console.view.toPlainText()  # progress collapsed into one line
    assert not window.console_holder.isVisible()
    window.ctx.runner.run(["devices"])
    qtbot_loop(lambda: not window.ctx.runner.is_running())
    assert window.build._install == ""


def test_failed_build_explains_itself(window, qtbot_loop):
    (window.demo / "fail").write_text("")
    window.build._build()
    qtbot_loop(lambda: window.notice.isVisible())
    assert "Swift code" in window.notice_title.text()
    assert not window.build.result.isVisible()


def test_setup_states(window):
    for step in STEPS:
        window.home._status(step, Status("ok", "x"))
    assert window.home.hero_title.text() == "Everything is ready"
    window.home._status("wsl", Status("broken", "Ubuntu does not start"))
    assert window.home.rows["wsl"].actions.count() == 1


def test_update_banner(window):
    window._update_found(updater.Release("9.9.9", "n", "", "", ""))
    assert window.update_box.isVisible()
    window._update_failed("no network")
    assert window.update_btn.text() == "Try again" and window.update_btn.isEnabled()


def test_every_page_renders(window):
    for i in range(5):
        window.go(i)
        assert not window.grab().isNull()


def test_hiding_the_console_gives_the_page_its_space_back(window, qtbot_loop):
    full = window.stack.height()
    window.show_console(True)
    qtbot_loop(lambda: window.stack.height() < full)
    window.console.hide_me.emit()
    qtbot_loop(lambda: window.stack.height() == full)


def test_self_test_leaves_settings_alone(tmp_path):
    """The build check once replaced the user's settings with the defaults."""
    import os
    import subprocess
    folder = tmp_path / "XStudio"
    folder.mkdir()
    settings = folder / "settings.json"
    settings.write_text('{"projects": [{"name": "Mine", "path": "/x"}]}')
    result = subprocess.run([sys.executable, "run.py", "--self-test"], timeout=60,
                            env={**os.environ, "APPDATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"})
    assert result.returncode == 0
    assert "Mine" in settings.read_text()


def test_xtool_row_offers_an_update(window):
    window.home._status("xtool", Status("ok", "xtool 1.26.0"))
    labels = [window.home.rows["xtool"].actions.itemAt(i).widget().text()
              for i in range(window.home.rows["xtool"].actions.count())]
    assert any("Update xtool" in t for t in labels)


def buttons(window, step):
    row = window.home.rows[step].actions
    return [row.itemAt(i).widget().text() for i in range(row.count())]


def test_every_missing_part_can_be_installed(window, monkeypatch):
    window.go(0)
    called = []
    for name in ("_install_wsl", "_install_tools", "_xcode", "_itunes", "_altserver"):
        monkeypatch.setattr(window.home, name, lambda n=name: called.append(n))
    for step in STEPS:
        window.home._status(step, Status("missing", "Not installed"))
    for step in STEPS:
        assert window.home.btn_next.isVisible()
        window.home.btn_next.click()
        window.home._status("wsl", window.home.states["wsl"])
        assert buttons(window, step), step
        window.home._status(step, Status("ok", "Installed"))
    assert called == ["_install_wsl", "_install_tools", "_xcode", "_itunes", "_altserver"]
    assert not window.home.btn_next.isVisible()
    assert all(buttons(window, step) for step in STEPS)
    assert "Update xtool" in buttons(window, "xtool")


def test_steps_that_must_wait_show_a_disabled_button(window):
    for step in STEPS:
        window.home._status(step, Status("missing", "Not installed"))
    tools, xip = (window.home.rows[s].actions for s in ("xtool", "sdk"))
    assert not tools.itemAt(0).widget().isEnabled() and not xip.itemAt(1).widget().isEnabled()
    window.home._status("wsl", Status("ok", "Ubuntu"))
    assert tools.itemAt(0).widget().isEnabled() and not xip.itemAt(1).widget().isEnabled()
    window.home._status("xtool", Status("ok", "x"))
    assert xip.itemAt(1).widget().isEnabled()


def test_wrong_linux_side_has_a_way_back(window, monkeypatch):
    monkeypatch.setattr("xstudio.ui.pages.linux_side_works", lambda c: c["exec_mode"] == "wsl")
    monkeypatch.setattr(window.home, "check", lambda: None)
    window.home._status("wsl", Status("broken", "XStudio is not set to use it"))
    assert buttons(window, "wsl") == ["Use WSL"]
    window.home.btn_next.click()
    assert window.cfg["exec_mode"] == "wsl" and window.settings.mode.currentText() == "wsl"


def test_scrolling_does_not_change_settings(window):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    window.go(4)
    before = window.cfg["exec_mode"]
    for y in (-120, 120):
        QApplication.sendEvent(window.settings.mode, QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, y),
                                                               Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
    assert window.cfg["exec_mode"] == before


def test_the_app_is_confirmed_on_the_phone(window, qtbot_loop, monkeypatch):
    from xstudio import phone
    now = [phone.App("com.example.demo", "/old")]
    monkeypatch.setattr(phone, "look", lambda _id: [phone.Phone("u", "My iPhone", now[0])])
    window.build.watch_timer.setInterval(50)
    window.build._to_phone()
    qtbot_loop(lambda: window.build.result.isVisible() and "previous copy" in window.build.live_text.text())
    assert window.build.steps.isVisible()
    now[0] = phone.App("com.example.demo", "/new")
    qtbot_loop(lambda: "Installed on My iPhone" in window.build.live_text.text())
    assert "is on your iPhone" in window.build.result_title.text()
    assert not window.build.steps.isVisible() and not window.build.watch_timer.isActive()
    window.build._build()
    qtbot_loop(lambda: window.build.result.isVisible())
    assert not window.build.live.isVisible()


def test_an_unreadable_phone_changes_nothing(window, qtbot_loop, monkeypatch):
    from xstudio import phone

    def look(_id):
        raise phone.PhoneError("x")
    monkeypatch.setattr(phone, "look", look)
    window.build._to_phone()
    qtbot_loop(lambda: window.build.result.isVisible() and "cannot look" in window.build.live_text.text())
    assert window.build.steps.isVisible()


@pytest.fixture
def usb(window, tmp_path, monkeypatch):
    """A stand-in wsl.exe where the drive is only readable after it was mounted as root."""
    log = tmp_path / "wsl.log"
    folder = tmp_path / "bin"
    folder.mkdir()
    wsl = folder / "wsl.exe"
    wsl.write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in
  *"-u root"*) sleep ${{SLOW:-0}}; touch {tmp_path}/mounted;;
  *) [ -f {tmp_path}/mounted ] && echo fine || {{ echo "Error: Could not read file or directory at path 'x'." >&2; exit 64; }};;
esac
""")
    wsl.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")
    window.cfg.data.update(exec_mode="wsl", wsl_distro="Ubuntu", xtool_path="xtool")
    return lambda: log.read_text() if log.exists() else ""


def finish(window, qtbot_loop):
    codes = []
    window.ctx.runner.finished.connect(codes.append)
    return codes, lambda: qtbot_loop(lambda: codes)


def test_a_usb_drive_is_connected_first(window, qtbot_loop, usb):
    codes, wait = finish(window, qtbot_loop)
    assert window.ctx.runner.run(["sdk", "install", "/mnt/e/Tools/Xcode.xip"])
    assert window.ctx.runner.is_running()
    wait()
    assert codes == [0]
    assert "mount -t drvfs E: /mnt/e" in usb() and usb().index("-u root") < usb().index("sdk install")


def test_the_c_drive_needs_no_root(window, qtbot_loop, usb):
    codes, wait = finish(window, qtbot_loop)
    window.ctx.runner.run(["sdk", "install", "/mnt/c/Xcode.xip"])
    wait()
    assert codes == [64] and "root" not in usb()


def test_new_project_on_a_usb_drive(window, qtbot_loop, usb):
    done = []
    window.ctx.capture(["new", "Demo"], "E:\\Apps", lambda code, text: done.append((code, text.strip())))
    qtbot_loop(lambda: done)
    assert done == [(0, "fine")]


def test_stop_while_the_drive_is_being_connected(window, qtbot_loop, usb, monkeypatch):
    monkeypatch.setenv("SLOW", "5")
    codes, wait = finish(window, qtbot_loop)
    window.ctx.runner.run(["sdk", "install", "/mnt/e/Xcode.xip"])
    qtbot_loop(lambda: usb())
    window.ctx.runner.stop()
    wait()
    assert len(codes) == 1 and codes[0] != 0 and "sdk install" not in usb()
