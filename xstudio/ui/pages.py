"""The pages of XStudio."""

from __future__ import annotations

import os
import re
import threading

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from .. import __version__, deploy, environment, phone, terminal, theme, xtool
from ..config import DEFAULTS, linux_side_works
from ..context import AppContext
from ..environment import BROKEN, CHECKING, MISSING, OK, Status
from .widgets import ClickCard, ComboBox, Page, SetupRow, SpinBox, button, card, icon_pixmap, label, rounded

UDID_RE = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{16}|[0-9A-Fa-f]{25,40}")
LINKS = {
    "xcode": "https://developer.apple.com/download/all/?q=Xcode",
    "altserver": "https://cdn.altstore.io/file/altstore/altinstaller.zip",
    "xtool": "https://xtool.sh",
}


def _field(text: str):
    """A form label that lines up with the middle of its input."""
    lbl = label(text, "Muted")
    lbl.setMinimumHeight(34)
    lbl.setMinimumWidth(150)
    lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    return lbl


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


# ---------------------------------------------------------------------------
class HomePage(Page):
    status_changed = Signal(int, int)  # done, total
    go_projects = Signal()
    use_wsl = Signal()

    ROWS = {
        "wsl": ("Windows Subsystem for Linux", "Free part of Windows. The iOS compiler runs inside it"),
        "xtool": ("Swift and xtool", "They compile your app. XStudio downloads and installs both"),
        "sdk": ("iOS SDK", "Download Xcode from Apple, then choose the .xip here"),
        "itunes": ("iTunes", "Its driver lets Windows talk to your iPhone. XStudio downloads and installs it"),
        "altserver": ("AltServer", "Puts the app on your iPhone. Open the downloaded zip and run the setup inside"),
    }
    NEXT = {
        "wsl": "Install WSL", "xtool": "Install Swift and xtool", "sdk": "Download Xcode",
        "itunes": "Install iTunes", "altserver": "Download AltServer",
    }

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Setup", "XStudio checks this PC and helps you install what is missing.")
        self.ctx = ctx
        self.states = {step: Status(MISSING, "Not checked yet") for step in environment.STEPS}
        self.btn_check = button("Check again", self.check)
        self.head.addWidget(self.btn_check, 0, Qt.AlignTop)

        self.hero, hl = card("Hero", vertical=False, margins=24)
        col = QWidget()
        col.setObjectName("Plain")
        cl = QVBoxLayout(col)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(4)
        self.hero_title = label("Checking this PC", "H2")
        self.hero_text = label("", "Muted", wrap=True)
        cl.addWidget(self.hero_title)
        cl.addWidget(self.hero_text)
        hl.addWidget(col, 1)
        self.btn_go = button("Open projects", self.go_projects.emit, "Primary")
        self.btn_next = button("", self._do_next, "Primary")
        self.btn_next.hide()
        hl.addWidget(self.btn_next)
        hl.addWidget(self.btn_go)
        self.body.addWidget(self.hero)

        box, bl = card(spacing=4)
        self.rows = {}
        for step, (title, why) in self.ROWS.items():
            self.rows[step] = SetupRow(title, why)
            bl.addWidget(self.rows[step])
        self.body.addWidget(box)
        self.body.addStretch(1)
        self.checker = environment.EnvironmentCheck(ctx, self._status)

    def check(self) -> None:
        self.btn_check.setEnabled(False)
        self.checker.run()

    def _buttons(self, step: str, state: str) -> list[QPushButton]:
        """What a step offers. Always something, so everyone can see where each part comes from."""
        if state == CHECKING:
            return []
        done = state == OK
        kind = "" if done else "Primary"
        linux_ready = self.states["wsl"].state == OK
        tools_ready = self.states["xtool"].state == OK
        install = "Install again" if done else "Install"

        def after(ready: bool, first: str, b: QPushButton) -> QPushButton:
            b.setEnabled(ready)
            b.setToolTip("" if ready else f"Install {first} first")
            return b
        if step == "wsl":
            if not linux_side_works(self.ctx.cfg):
                return [button("Use WSL", self.use_wsl.emit, kind)]
            return [button("Repair", self._repair_wsl, kind)] if state == BROKEN \
                else [button(install, self._install_wsl, kind)]
        if step == "xtool":
            return [button("Update xtool", self._update_xtool)] if done \
                else [after(linux_ready, "WSL", button(install, self._install_tools, kind))]
        if step == "sdk":
            return [button("Download Xcode", self._xcode),
                    after(tools_ready, "Swift and xtool", button("Choose .xip", self._install_sdk, kind))]
        if step == "itunes":
            return [button("Install driver", self._driver, kind)] if state == BROKEN \
                else [button(install, self._itunes, kind)]
        return [button("Download AltServer", self._altserver, kind)]

    def _next_step(self) -> str:
        """The first unfinished step."""
        return next((s for s in environment.STEPS if self.states[s].state != OK), "")

    def _do_next(self) -> None:
        step = self._next_step()
        if not step:
            return
        broken = self.states[step].state == BROKEN
        if step == "wsl" and not linux_side_works(self.ctx.cfg):
            self.use_wsl.emit()
        elif step == "wsl" and broken:
            self._repair_wsl()
        elif step == "itunes" and broken:
            self._driver()
        else:
            {"wsl": self._install_wsl, "xtool": self._install_tools, "sdk": self._xcode,
             "itunes": self._itunes, "altserver": self._altserver}[step]()

    def _next_label(self, step: str) -> str:
        if step == "wsl" and not linux_side_works(self.ctx.cfg):
            return "Use WSL"
        if self.states[step].state == BROKEN:
            return {"wsl": "Repair WSL", "itunes": "Install driver"}.get(step, self.NEXT[step])
        return self.NEXT[step]

    def _draw_rows(self) -> None:
        for name, st in self.states.items():
            self.rows[name].set_status(st.state, st.detail, self._buttons(name, st.state))

    def _status(self, step: str, status: Status) -> None:
        self.states[step] = status
        self._draw_rows()
        busy = any(s.state == CHECKING for s in self.states.values())
        done = sum(s.state == OK for s in self.states.values())
        total = len(environment.STEPS)
        self.btn_check.setEnabled(not busy)
        can_build = all(self.states[s].state == OK for s in ("wsl", "xtool", "sdk"))
        self.btn_go.setVisible(can_build and not busy)
        step = "" if busy else self._next_step()
        self.btn_next.setVisible(bool(step))
        if step:
            self.btn_next.setText(self._next_label(step))
        if busy:
            self.hero_title.setText("Checking this PC")
            self.hero_text.setText("This takes a few seconds.")
        elif done == total:
            self.hero_title.setText("Everything is ready")
            self.hero_text.setText("You can build apps and put them on your iPhone.")
        elif can_build:
            self.hero_title.setText("You can build apps")
            self.hero_text.setText("Finish the last steps below to put them on your iPhone.")
        else:
            self.hero_title.setText(f"{done} of {total} steps done")
            self.hero_text.setText("The button starts the next step. Press Check again when it is done.")
        self.status_changed.emit(-1 if busy else done, total)

    # actions ----------------------------------------------------------------
    def _note(self, started: bool, text: str) -> None:
        self.hero_text.setText(text if started else "That window could not be opened, or the administrator prompt was refused.")

    def _xcode(self) -> None:
        open_url(LINKS["xcode"])
        self._note(True, "Sign in on Apple's site and download an Xcode .xip. Do not unpack it: press Choose .xip below when it is ready.")

    def _altserver(self) -> None:
        open_url(LINKS["altserver"])
        self._note(True, "Open the downloaded zip, run the setup inside and start AltServer. Then press Check again.")

    def _install_wsl(self) -> None:
        self._note(terminal.elevated("cmd.exe", "/k wsl.exe --install -d Ubuntu"),
                   "Choose a Linux user name and password in the new window. Restart Windows if it asks, then press Check again.")

    def _repair_wsl(self) -> None:
        self._note(terminal.elevated_script("repair-wsl.ps1", f'-Distro "{self.ctx.cfg["wsl_distro"]}"'),
                   "Follow the new window. It asks before it changes anything.")

    def _update_xtool(self) -> None:
        self._note(terminal.update_xtool(self.ctx.cfg),
                   "Updating xtool in the new window. Press Check again when it is done.")

    def _install_tools(self) -> None:
        self._note(terminal.install_toolchain(self.ctx.cfg),
                   "Type your Linux password in the new window. Press Check again when it says Done.")

    def _install_sdk(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the Xcode .xip", "", "Xcode (*.xip)")
        if path:
            self.ctx.on_success = self.check
            self.ctx.runner.run(xtool.sdk_install(self.ctx.runner.host_path(path)))

    def _itunes(self) -> None:
        self._note(terminal.windows(["winget", "install", "--id", "Apple.iTunes", "--exact", "--source", "winget"]),
                   "Follow the new window. Restart your PC afterwards, then press Check again.")

    def _driver(self) -> None:
        self._note(terminal.elevated_script("iphone-driver.ps1"),
                   "Follow the new window. Restart your PC afterwards, then press Check again.")


# ---------------------------------------------------------------------------
class ProjectsPage(Page):
    opened = Signal(str)

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Projects", "Your apps. Choose one to build it.")
        self.ctx = ctx
        self.head.addWidget(button("Add folder", self.add_existing), 0, Qt.AlignTop)
        self.head.addWidget(button("New app", self.new_project, "Primary"), 0, Qt.AlignTop)
        self.items = QVBoxLayout()
        self.items.setSpacing(10)
        self.body.addLayout(self.items)
        self.body.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        while self.items.count():
            w = self.items.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        projects = self.ctx.cfg.projects()
        if not projects:
            box, lay = card("Hero", margins=30)
            lay.addWidget(label("Make your first app", "H2"))
            lay.addWidget(label("XStudio creates a working SwiftUI app. Change the code, build it and see it on your iPhone.", "Muted", True))
            row = QHBoxLayout()
            row.addWidget(button("New app", self.new_project, "Primary"))
            row.addStretch(1)
            lay.addLayout(row)
            self.items.addWidget(box)
        for proj in projects:
            self.items.addWidget(self._card(proj.get("name", "?"), proj.get("path", "")))

    def _card(self, name: str, path: str) -> QWidget:
        c = ClickCard()
        lay = QHBoxLayout(c)
        lay.setContentsMargins(16, 13, 13, 13)
        lay.setSpacing(15)
        exists = os.path.isdir(path)
        pic = label(name[:1].upper(), "Icon")
        pic.setFixedSize(46, 46)
        pic.setAlignment(Qt.AlignCenter)
        icon = deploy.current_icon(path)
        if icon:
            pic.setObjectName("Plain")
            pic.setPixmap(rounded(icon, 46))
        lay.addWidget(pic)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(name, "H2"))
        col.addWidget(label(os.path.normpath(path) if exists else f"Folder not found: {path}", "Muted" if exists else "Bad"))
        lay.addLayout(col, 1)
        remove = button("Remove", lambda: self._remove(path), "Ghost")
        remove.setToolTip("Removes it from this list. The files stay on your disk.")
        lay.addWidget(remove)
        if exists:
            c.clicked.connect(lambda: self.open(path))
        return c

    def open(self, path: str) -> None:
        self.ctx.set_project(path)
        self.opened.emit(path)

    def _remove(self, path: str) -> None:
        self.ctx.cfg.remove_project(path)
        if self.ctx.project == path:
            self.ctx.set_project("")
        self.refresh()

    def add_existing(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose a folder with a Package.swift")
        if not path:
            return
        if not os.path.isfile(os.path.join(path, "Package.swift")):
            QMessageBox.warning(self, "Not an app project", "This folder has no Package.swift. Choose the folder of an xtool project.")
            return
        self.ctx.cfg.add_project(os.path.basename(path.rstrip("/\\")), path)
        self.refresh()
        self.open(path)

    def new_project(self) -> None:
        name, ok = QInputDialog.getText(self, "New app", "App name (letters, digits, - and _):")
        name = name.strip()
        if not ok or not name:
            return
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
            QMessageBox.warning(self, "New app", "Start with a letter and use only letters, digits, - and _. Spaces are not allowed.")
            return
        parent = QFileDialog.getExistingDirectory(self, "Where should the app folder be created?")
        if not parent:
            return
        path = os.path.join(parent, name)
        if os.path.exists(path):
            QMessageBox.warning(self, "New app", f"{path} already exists. Choose another name or folder.")
            return

        def done(code: int, out: str) -> None:
            self.ctx.runner.output.emit(out + "\n", code != 0)
            if code != 0 or not os.path.isdir(path):
                self.ctx.notify("The app could not be created", "The console shows why. Check Setup if xtool is missing.")
                return
            prefix = self.ctx.cfg["default_bundle_prefix"].strip(".") or DEFAULTS["default_bundle_prefix"]
            try:
                deploy.set_bundle_id(path, f"{prefix}.{name.replace('_', '-')}")
            except (ValueError, OSError):
                pass  # keep the bundle ID that xtool chose
            self.ctx.cfg.add_project(name, path)
            self.refresh()
            self.open(path)

        self.ctx.capture(xtool.new_project(name), parent, done)


# ---------------------------------------------------------------------------
class BuildPage(Page):
    go_projects = Signal()
    looked = Signal(object, object)  # InstallWatch, list of phones or None when they could not be read

    WATCH = {
        phone.NO_PHONE: ("checking", "Waiting for your iPhone. Connect it with a cable and unlock it."),
        phone.UNREADABLE: ("checking", "XStudio cannot look at your iPhone right now. Unlock it, and tap Trust if it asks."),
        phone.WAITING: ("checking", "Your iPhone is connected. Waiting until the app is on it."),
        phone.OLD_COPY: ("checking", "Your iPhone still has the previous copy. Waiting for the new one."),
    }

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Build")
        self.ctx = ctx
        self._install = ""
        self.head.addWidget(button("All projects", self.go_projects.emit), 0, Qt.AlignTop)

        self.main, ml = card("Hero", vertical=False, margins=24, spacing=22)
        self.icon = QPushButton()
        self.icon.setObjectName("Icon")
        self.icon.setFixedSize(92, 92)
        self.icon.setIconSize(QSize(88, 88))
        self.icon.setCursor(Qt.PointingHandCursor)
        self.icon.setToolTip("Choose the app icon")
        self.icon.setAccessibleName("Choose the app icon")
        self.icon.clicked.connect(lambda _c: self._choose_icon())
        ml.addWidget(self.icon, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(12)
        form = QHBoxLayout()
        form.addWidget(label("Bundle ID", "Muted"))
        self.bundle = QLineEdit()
        self.bundle.editingFinished.connect(self._save_bundle)
        form.addWidget(self.bundle, 1)
        self.config = ComboBox()
        self.config.addItems(["Debug", "Release"])
        self.config.setAccessibleName("Build configuration")
        form.addWidget(self.config)
        col.addLayout(form)
        row = QHBoxLayout()
        self.btn_install = button("Install on iPhone", self._to_phone, "Primary")
        self.btn_build = button("Build only", self._build)
        row.addWidget(self.btn_install)
        row.addWidget(self.btn_build)
        row.addStretch(1)
        row.addWidget(button("Open in VS Code", self._code, "Ghost"))
        row.addWidget(button("Open folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.ctx.project)), "Ghost"))
        col.addLayout(row)
        ml.addLayout(col, 1)
        self.body.addWidget(self.main)

        self.result, rl = card()
        self.result_title = label("", "H2")
        self.result_path = label("", "Muted", wrap=True)
        rl.addWidget(self.result_title)
        rl.addWidget(self.result_path)
        self.steps = QWidget()
        self.steps.setObjectName("Plain")
        sl = QVBoxLayout(self.steps)
        sl.setContentsMargins(0, 6, 0, 0)
        sl.setSpacing(9)
        for i, text in enumerate((
            "Connect and unlock your iPhone.",
            "Hold Shift, click the AltServer icon next to the clock and choose Sideload .ipa.",
            "Press Ctrl+V to paste the path (already copied), then Enter. Sign in with your Apple ID.",
            "First time only: trust your Apple ID in Settings > General > VPN & Device Management, and turn on Developer Mode in Privacy & Security.",
        ), 1):
            line = QHBoxLayout()
            no = label(str(i), "StepNo")
            no.setFixedSize(22, 22)
            no.setAlignment(Qt.AlignCenter)
            line.addWidget(no, 0, Qt.AlignTop)
            line.addWidget(label(text, "", wrap=True), 1)
            sl.addLayout(line)
        rl.addWidget(self.steps)
        self.live = QWidget()
        self.live.setObjectName("Plain")
        ll = QHBoxLayout(self.live)
        ll.setContentsMargins(0, 6, 0, 4)
        ll.setSpacing(12)
        self.live_icon = label("")
        self.live_icon.setFixedSize(22, 22)
        self.live_text = label("", "", wrap=True)
        ll.addWidget(self.live_icon, 0, Qt.AlignTop)
        ll.addWidget(self.live_text, 1)
        rl.addWidget(self.live)
        rr = QHBoxLayout()
        rr.addWidget(button("Copy path", lambda: QGuiApplication.clipboard().setText(self.ipa)))
        rr.addWidget(button("Show file", lambda: deploy.show_in_folder(self.ipa)))
        rr.addStretch(1)
        rl.addLayout(rr)
        self.body.addWidget(self.result)

        self.empty, el = card("Hero", margins=30)
        el.addWidget(label("No app selected", "H2"))
        el.addWidget(label("Choose a project first, or create a new app.", "Muted"))
        er = QHBoxLayout()
        er.addWidget(button("Open projects", self.go_projects.emit, "Primary"))
        er.addStretch(1)
        el.addLayout(er)
        self.body.addWidget(self.empty)
        self.body.addStretch(1)

        self.ipa = ""
        self.watch: phone.InstallWatch | None = None
        self._looking = False
        self.watch_timer = QTimer(self)
        self.watch_timer.setInterval(3000)
        self.watch_timer.timeout.connect(self._look)
        self.looked.connect(self._looked)
        ctx.project_changed.connect(lambda _p: self.refresh())
        ctx.busy_changed.connect(self._busy)
        ctx.runner.finished.connect(self._finished)
        self.refresh()

    def refresh(self) -> None:
        path = self.ctx.project
        has = bool(path) and os.path.isdir(path)
        self.main.setVisible(has)
        self.empty.setVisible(not has)
        self.result.hide()
        self._stop_watch()
        self.title.setText(os.path.basename(os.path.normpath(path)) if has else "Build")
        self.subtitle.setText(os.path.normpath(path) if has else "")
        if has:
            self.bundle.setText(deploy.bundle_id(path))
            self._show_icon()

    def _show_icon(self) -> None:
        icon = deploy.current_icon(self.ctx.project)
        self.icon.setText("" if icon else "Add icon")
        self.icon.setIcon(QIcon(rounded(icon, 88)) if icon else QIcon())

    def _busy(self, busy: bool) -> None:
        for b in (self.btn_install, self.btn_build, self.icon, self.bundle, self.config):
            b.setEnabled(not busy)

    def _save_bundle(self) -> None:
        value = self.bundle.text().strip()
        if not self.ctx.project or value == deploy.bundle_id(self.ctx.project):
            return
        try:
            deploy.set_bundle_id(self.ctx.project, value)
        except (ValueError, OSError) as e:
            self.bundle.setText(deploy.bundle_id(self.ctx.project))
            self.ctx.notify("The bundle ID was not changed", str(e))

    def _choose_icon(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose an app icon", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        try:
            deploy.set_icon(self.ctx.project, path)
        except (ValueError, OSError) as e:
            self.ctx.notify("The icon was not changed", str(e))
            return
        self._show_icon()

    def _code(self) -> None:
        open_url("vscode://file/" + self.ctx.project.replace("\\", "/"))

    def _start(self, install: bool) -> None:
        self.result.hide()
        self._stop_watch()
        if self.ctx.runner.run(xtool.build(self.config.currentText() == "Release", ipa=True), cwd=self.ctx.project):
            self._install = "install" if install else "build"
            if install:  # look before the installation too, to know what was already there
                self.watch = phone.InstallWatch(deploy.bundle_id(self.ctx.project))
                self._look()

    # is it on the phone yet? --------------------------------------------------
    def _stop_watch(self) -> None:
        self.watch = None
        self.watch_timer.stop()
        self.live.hide()

    def _look(self) -> None:
        if self._looking or not self.watch:
            return
        self._looking = True
        watch = self.watch

        def work() -> None:
            try:
                phones = phone.look(watch.bundle_id)
            except phone.PhoneError:
                phones = None
            try:
                self.looked.emit(watch, phones)
            except RuntimeError:
                pass  # XStudio was closed meanwhile
        threading.Thread(target=work, daemon=True).start()

    def _looked(self, watch, phones) -> None:
        self._looking = False
        if watch is not self.watch:
            return
        state = phone.UNREADABLE if phones is None else watch.update(phones)
        if state == phone.DONE:
            self.watch_timer.stop()
            self.steps.hide()
            self.result_title.setText(f"{self.title.text()} is on your iPhone")
            self._show_live("ok", f"Installed on {watch.phone}. Open it there. Does it not open the first time? Trust your Apple ID in "
                                  "Settings > General > VPN & Device Management, and turn on Developer Mode in Privacy & Security.")
        else:
            self._show_live(*self.WATCH[state])

    def _show_live(self, icon: str, text: str) -> None:
        self.live_icon.setPixmap(icon_pixmap(icon, theme.GOOD if icon == "ok" else theme.MUTED, 22))
        self.live_text.setText(text)
        self.live.show()

    def _build(self) -> None:
        self._start(False)

    def _to_phone(self) -> None:
        self._start(True)

    def _finished(self, code: int) -> None:
        mode, self._install = self._install, ""
        if not mode or code != 0:
            self._stop_watch()
            return
        self.ipa = deploy.newest_ipa(self.ctx.project)
        if not self.ipa:
            self._stop_watch()
            self.ctx.notify("No app file was found", "The build finished without an .ipa. The console shows the details.")
            return
        size = os.path.getsize(self.ipa) / 1024
        self.result_path.setText(f"{self.ipa}  ({size / 1024:.1f} MB)" if size > 1024 else f"{self.ipa}  ({size:.0f} KB)")
        self.steps.setVisible(mode == "install")
        self.result_title.setText("Your app is built")
        if mode == "install":
            QGuiApplication.clipboard().setText(self.ipa)
            exe = deploy.find_altserver(self.ctx.cfg["altserver_path"])
            if not deploy.altserver_running():
                if exe:
                    os.startfile(exe)  # type: ignore[attr-defined]
                else:
                    self.steps.hide()
                    self._stop_watch()
                    self.ctx.notify("AltServer was not found", "Install it from Setup, or set its path in Settings. Your app is built and ready.")
            self.result_title.setText("Your app is built. Now put it on your iPhone")
        self.result.show()
        if self.watch:
            self._look()
            self.watch_timer.start()


# ---------------------------------------------------------------------------
class AdvancedPage(Page):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Advanced", "You do not need this page. Install on iPhone, on the Build page, already does the job through AltServer.")
        self.ctx = ctx
        run = ctx.runner.run
        box, lay = card()
        lay.addWidget(label("Apple login for xtool", "H2"))
        lay.addWidget(label("Only for installing without AltServer. Since December 2026 Apple refuses many of these logins with error -29004, "
                            "even with the right password. Do not keep trying: Apple may limit your account. "
                            "You sign in yourself in a terminal; XStudio never sees your password. "
                            "When xtool ships a fix, Update xtool brings it in.", "Muted", True))
        row = QHBoxLayout()
        row.addWidget(button("Sign in", self._sign_in))
        row.addWidget(button("Show status", lambda: run(xtool.auth_status()), "Ghost"))
        row.addStretch(1)
        row.addWidget(button("Update xtool", lambda: terminal.update_xtool(ctx.cfg), "Ghost"))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(box)

        box, lay = card()
        lay.addWidget(label("iPhones that Linux can see", "H2"))
        self.list = QListWidget()
        self.list.setObjectName("Plain")
        self.list.setMaximumHeight(110)
        self.list.hide()
        self.list.itemSelectionChanged.connect(self._picked)
        lay.addWidget(self.list)
        self.hint = label("Press Refresh to look for devices.", "Muted", True)
        lay.addWidget(self.hint)
        row = QHBoxLayout()
        row.addWidget(button("Refresh", self.refresh))
        row.addWidget(button("Build and run", self._run, "Primary"))
        row.addWidget(button("Install .ipa", self._ipa))
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.bundle = QLineEdit()
        self.bundle.setPlaceholderText("Bundle ID of an installed app")
        row.addWidget(self.bundle, 1)
        row.addWidget(button("Launch", lambda: self._app(xtool.launch)))
        row.addWidget(button("Uninstall", self._uninstall, "Danger"))
        lay.addLayout(row)
        self.body.addWidget(box)
        self.body.addStretch(1)

    def _sign_in(self) -> None:
        if QMessageBox.question(
                self, "Sign in to xtool",
                "You do not need this to put apps on your iPhone: Install on iPhone uses AltServer.\n\n"
                "Apple currently refuses many xtool logins (-29004). Open the sign-in terminal anyway?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            terminal.linux(self.ctx.cfg, f'{self.ctx.cfg["xtool_path"]} auth login')

    def _picked(self) -> None:
        item = self.list.currentItem()
        self.ctx.set_udid(item.data(Qt.UserRole) if item else "")

    def refresh(self) -> None:
        self.hint.setText("Looking for devices")

        def done(code: int, out: str) -> None:
            self.list.clear()
            for line in out.splitlines() if code == 0 else []:
                m = UDID_RE.search(line)
                if m:
                    item = QListWidgetItem(line.replace(m.group(0), "").strip(" \t-()|:") + "   " + m.group(0))
                    item.setData(Qt.UserRole, m.group(0))
                    self.list.addItem(item)
            if self.list.count():
                self.list.setCurrentRow(0)
            self.hint.setText("" if self.list.count() else "No iPhone found. Attach it to WSL with usbipd first; the README explains how.")
            self.hint.setVisible(not self.list.count())
            self.list.setVisible(bool(self.list.count()))
        self.hint.show()
        self.ctx.capture(xtool.devices(), None, done)

    def _run(self) -> None:
        if not self.ctx.project:
            self.ctx.notify("No app selected", "Open a project first.")
            return
        self.ctx.runner.run(xtool.run(self.ctx.udid), cwd=self.ctx.project)

    def _ipa(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose an app", "", "iOS app (*.ipa)")
        if path:
            self.ctx.runner.run(xtool.install(self.ctx.runner.host_path(path), self.ctx.udid))

    def _app(self, command) -> None:
        if self.bundle.text().strip():
            self.ctx.runner.run(command(self.bundle.text().strip(), self.ctx.udid))

    def _uninstall(self) -> None:
        name = self.bundle.text().strip()
        if name and QMessageBox.question(self, "Uninstall", f"Remove {name} and its data from the iPhone?") == QMessageBox.Yes:
            self._app(xtool.uninstall)


# ---------------------------------------------------------------------------
class SettingsPage(Page):
    changed = Signal()
    check_updates = Signal()

    def __init__(self, ctx: AppContext) -> None:
        super().__init__("Settings", "Changes are saved right away.")
        self.ctx = ctx
        cfg = ctx.cfg

        f = self._group("Apps")
        self._text(f, "Bundle ID prefix", "default_bundle_prefix", "com.example")
        self._text(f, "AltServer path", "altserver_path", "Found automatically")

        f = self._group("Appearance")
        self._colour(f, "First accent colour", "accent")
        self._colour(f, "Second accent colour", "accent_2")
        self._check(f, "Moving web in the background", "cobweb_enabled")
        self._number(f, "Points in the web", "cobweb_nodes", 10, 200)

        f = self._group("Updates")
        self._check(f, "Look for updates when XStudio starts", "check_updates")
        row = QHBoxLayout()
        self.btn_update = button("Check for updates", self.check_updates.emit)
        row.setSpacing(14)
        row.addWidget(self.btn_update)
        self.update_text = label(f"You have version {__version__}.", "Muted")
        row.addWidget(self.update_text, 1)
        f.addRow("", row)

        f = self._group("Linux side")
        self.mode = mode = ComboBox()
        mode.addItems(["wsl", "native", "custom"])
        mode.setCurrentText(cfg["exec_mode"])
        mode.currentTextChanged.connect(lambda t: self._save("exec_mode", t))
        f.addRow(_field("Where xtool runs"), mode)
        self._text(f, "WSL distribution", "wsl_distro", "Ubuntu")
        self._text(f, "xtool command", "xtool_path", "xtool")
        self._text(f, "Custom prefix", "exec_custom_prefix", "docker exec -i xtool")
        self.body.addStretch(1)

    def _group(self, title: str) -> QFormLayout:
        box, lay = card()
        lay.addWidget(label(title, "H2"))
        form = QFormLayout()
        form.setHorizontalSpacing(22)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft)
        lay.addLayout(form)
        self.body.addWidget(box)
        return form

    def _save(self, key: str, value) -> None:
        if self.ctx.cfg[key] != value:
            self.ctx.cfg[key] = value
            self.ctx.cfg.save()
            self.changed.emit()

    def _text(self, form: QFormLayout, text: str, key: str, hint: str) -> None:
        edit = QLineEdit(self.ctx.cfg[key])
        edit.setPlaceholderText(hint)
        edit.setAccessibleName(text)
        edit.editingFinished.connect(lambda: self._save(key, edit.text().strip() or ("xtool" if key == "xtool_path" else "")))
        form.addRow(_field(text), edit)

    def _check(self, form: QFormLayout, text: str, key: str) -> None:
        box = QCheckBox(text)
        box.setChecked(bool(self.ctx.cfg[key]))
        box.toggled.connect(lambda on: self._save(key, on))
        form.addRow("", box)

    def _number(self, form: QFormLayout, text: str, key: str, low: int, high: int) -> None:
        spin = SpinBox()
        spin.setRange(low, high)
        spin.setValue(int(self.ctx.cfg[key]))
        spin.setAccessibleName(text)
        spin.valueChanged.connect(lambda v: self._save(key, v))
        form.addRow(_field(text), spin)

    def _colour(self, form: QFormLayout, text: str, key: str) -> None:
        b = button(self.ctx.cfg[key])

        def paint() -> None:
            c = QColor(self.ctx.cfg[key])
            b.setText(c.name().upper())
            b.setStyleSheet(f"background: {c.name()}; color: {'#10121A' if c.lightness() > 140 else 'white'};")

        def pick() -> None:
            c = QColorDialog.getColor(QColor(self.ctx.cfg[key]), self, text)
            if c.isValid():
                self._save(key, c.name())
                paint()
        b.clicked.connect(lambda _c: pick())
        paint()
        row = QHBoxLayout()
        row.addWidget(b)
        row.addStretch(1)
        form.addRow(_field(text), row)
