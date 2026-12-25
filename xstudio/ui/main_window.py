"""Frameless main window: title bar, sidebar, pages, notices and console."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QIcon, QMouseEvent
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QHBoxLayout, QMessageBox, QPushButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__, hints, theme, updater
from ..cobweb import CobwebBackground
from ..config import Config
from ..context import AppContext
from .pages import AdvancedPage, BuildPage, HomePage, ProjectsPage, SettingsPage
from .widgets import ASSETS, ConsolePanel, button, card, label, nav_icon

EDGE = 6


class TitleBar(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.win = window
        self.setFixedHeight(42)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 6, 8, 0)
        lay.setSpacing(2)
        lay.addStretch(1)
        for text, name, kind, slot in (("\u2013", "Minimize", "WinBtn", window.showMinimized),
                                       ("\u25a1", "Maximize", "WinBtn", window.toggle_max),
                                       ("\u2715", "Close", "WinClose", window.close)):
            b = button(text, slot, kind)
            b.setAccessibleName(name)
            b.setToolTip(name)
            b.setCursor(Qt.ArrowCursor)
            b.setFocusPolicy(Qt.NoFocus)
            lay.addWidget(b)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton and self.win.windowHandle():
            self.win.windowHandle().startSystemMove()  # keeps Windows snapping

    def mouseDoubleClickEvent(self, _e: QMouseEvent) -> None:  # noqa: N802
        self.win.toggle_max()


class MainWindow(QWidget):
    def __init__(self, cfg: Config, auto_check: bool = True) -> None:
        super().__init__()
        self.cfg = cfg
        self.ctx = AppContext(cfg)
        self.ctx.notify = self.notify
        self.ctx.on_success = None
        self._tail = ""
        self._release: updater.Release | None = None
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ASSETS / "logo.svg")))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint)
        self.setMinimumSize(940, 620)
        self.resize(int(cfg["win_w"]), int(cfg["win_h"]))

        self.cobweb = CobwebBackground(cfg, self)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._sidebar())

        right = QVBoxLayout()
        right.setSpacing(0)
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(TitleBar(self))
        banners = QVBoxLayout()
        banners.setContentsMargins(30, 0, 30, 0)
        banners.setSpacing(8)
        banners.addWidget(self._update_banner())
        banners.addWidget(self._notice_banner())
        right.addLayout(banners)

        self.home = HomePage(self.ctx)
        self.projects = ProjectsPage(self.ctx)
        self.build = BuildPage(self.ctx)
        self.advanced = AdvancedPage(self.ctx)
        self.settings = SettingsPage(self.ctx)
        self.stack = QStackedWidget()
        self.stack.setObjectName("Plain")
        for page in (self.home, self.projects, self.build, self.advanced, self.settings):
            self.stack.addWidget(page)
        self.split = QSplitter(Qt.Vertical)
        self.split.setObjectName("Plain")
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(self.stack)
        holder = QWidget()
        holder.setObjectName("Plain")
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(30, 0, 30, 18)
        self.console = ConsolePanel(cfg)
        self.console.setMinimumHeight(150)
        hl.addWidget(self.console)
        self.console_holder = holder
        self.split.addWidget(holder)
        self.split.setSizes([460, 230])
        right.addWidget(self.split, 1)
        root.addLayout(right, 1)
        holder.hide()

        self.home.go_projects.connect(lambda: self.go(1))
        self.home.use_wsl.connect(self._use_wsl)
        self.home.status_changed.connect(self._setup_status)
        self.projects.opened.connect(lambda _p: self.go(2))
        self.build.go_projects.connect(lambda: self.go(1))
        self.settings.changed.connect(self.reload_theme)
        self.settings.check_updates.connect(self._manual_update_check)
        runner = self.ctx.runner
        runner.started.connect(self._started)
        runner.output.connect(self._output)
        runner.finished.connect(self._finished)
        self.console.answered.connect(self._answer)
        self.console.stop.connect(runner.stop)
        self.console.hide_me.connect(lambda: self.show_console(False))

        self.updates = updater.Updater(self)
        self._manual = False
        self.updates.available.connect(self._update_found)
        self.updates.up_to_date.connect(lambda: self._update_text("You have the latest version."))
        self.updates.failed.connect(self._update_failed)
        self.updates.progress.connect(lambda p: self.update_btn.setText(f"Downloading {p}%"))
        self.updates.ready.connect(self._install_update)

        self.reload_theme()
        self.go(1 if cfg.projects() else 0)
        QApplication.instance().installEventFilter(self)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setFocus()
        if auto_check:
            self.home.check()
            if cfg["check_updates"] and self.updates.enabled:
                self.updates.check()

    # layout parts -----------------------------------------------------------
    def _sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(204)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(12, 16, 12, 14)
        lay.setSpacing(4)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 16)
        brand.setSpacing(10)
        logo = QSvgWidget(str(ASSETS / "logo.svg"))
        logo.setFixedSize(30, 30)
        brand.addWidget(logo)
        brand.addWidget(label(APP_NAME, "Brand"), 1)
        lay.addLayout(brand)
        self.nav = QButtonGroup(self)
        for i, (text, icon) in enumerate((("Setup", "home"), ("Projects", "folder"), ("Build", "phone"),
                                          ("Advanced", "tools"), ("Settings", "gear"))):
            b = QPushButton("  " + text)
            b.setObjectName("Nav")
            b.setIcon(nav_icon(icon))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setShortcut(f"F{i + 1}")  # digits need Shift on AZERTY keyboards
            b.setToolTip(f"F{i + 1}")
            b.clicked.connect(lambda _c, n=i: self.go(n))
            self.nav.addButton(b, i)
            lay.addWidget(b)
        lay.addStretch(1)
        b = QPushButton("  Console")
        b.setObjectName("Nav")
        b.setIcon(nav_icon("terminal"))
        b.setCursor(Qt.PointingHandCursor)
        b.setShortcut("F12")
        b.setToolTip("F12")
        b.clicked.connect(lambda _c: self.show_console(self.console_holder.isHidden()))
        lay.addWidget(b)
        self.foot = label("", "Faint")
        self.foot.setContentsMargins(10, 8, 0, 0)
        lay.addWidget(self.foot)
        version = label(f"Version {__version__}", "Faint")
        version.setContentsMargins(10, 0, 0, 0)
        lay.addWidget(version)
        return side

    def _notice_banner(self) -> QWidget:
        self.notice, lay = card("Notice", vertical=False, margins=14)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.notice_title = label("", "H2")
        self.notice_text = label("", "Muted", wrap=True)
        col.addWidget(self.notice_title)
        col.addWidget(self.notice_text)
        lay.addLayout(col, 1)
        lay.addWidget(button("Dismiss", self.notice.hide, "Ghost"), 0, Qt.AlignTop)
        self.notice.hide()
        return self.notice

    def _update_banner(self) -> QWidget:
        self.update_box, lay = card("Update", vertical=False, margins=14)
        self.update_title = label("", "H2")
        lay.addWidget(self.update_title, 1)
        lay.addWidget(button("What's new", self._show_notes, "Ghost"))
        self.update_btn = button("Update now", self._start_update, "Primary")
        lay.addWidget(self.update_btn)
        lay.addWidget(button("Later", self.update_box.hide, "Ghost"))
        self.update_box.hide()
        return self.update_box

    # general ------------------------------------------------------------------
    def go(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav.button(index).setChecked(True)

    def notify(self, title: str, text: str) -> None:
        self.notice_title.setText(title)
        self.notice_text.setText(text)
        self.notice.show()

    def show_console(self, on: bool) -> None:
        self.console_holder.setVisible(on)

    def reload_theme(self) -> None:
        assets = str(ASSETS).replace("\\", "/")
        self.setStyleSheet(theme.stylesheet(self.cfg).replace("url(ASSETS/", f"url({assets}/"))
        self.cobweb.reload()

    def _use_wsl(self) -> None:
        self.settings.mode.setCurrentText("wsl")  # saves it too
        self.home.check()

    def _setup_status(self, done: int, total: int) -> None:
        self.foot.setText("Checking setup" if done < 0 else "Setup complete" if done == total else f"Setup: {done} of {total} done")

    # runner -------------------------------------------------------------------
    def _started(self, cmd: str) -> None:
        self._tail = ""
        self.notice.hide()
        if self.cfg["clear_console_on_run"]:
            self.console.view.clear()
        self.show_console(True)
        self.console.status.setText("Working")
        self.console.set_busy(True)
        self.console.view.write(f"$ {cmd}\n", theme.MUTED)

    def _output(self, text: str, is_error: bool) -> None:
        self._tail = (self._tail + text)[-20000:]
        self.console.view.write(text, theme.BAD if is_error else "#C8D0E2")

    def _answer(self, text: str) -> None:
        self.console.view.write(f"> {text}\n", theme.MUTED)
        self.ctx.runner.send(text)

    def _finished(self, code: int) -> None:
        self.console.set_busy(False)
        stopped = self.ctx.runner.stopped
        self.console.status.setText("Finished" if code == 0 else "Stopped" if stopped else "Failed")
        callback, self.ctx.on_success = self.ctx.on_success, None
        if code == 0:
            if self.stack.currentWidget() is self.build and self.build.result.isVisible():
                self.show_console(False)  # the result card says it all
            if callback:
                callback()
        elif not stopped:
            self.notify(*(hints.explain(self._tail) or
                          ("That did not work", "The console shows what went wrong. The first error is usually the cause.")))

    # updates ------------------------------------------------------------------
    def _update_text(self, text: str) -> None:
        self.settings.update_text.setText(text)
        self.settings.btn_update.setEnabled(True)

    def _manual_update_check(self) -> None:
        self._manual = True
        self.settings.btn_update.setEnabled(False)
        self.settings.update_text.setText("Looking for updates")
        self.updates.check()

    def _update_found(self, release: updater.Release) -> None:
        self._release = release
        self.update_title.setText(f"XStudio {release.version} is available")
        self.update_btn.setText("Update now")
        self.update_btn.setEnabled(True)
        self.update_box.show()
        self._update_text(f"Version {release.version} is available.")

    def _update_failed(self, text: str) -> None:
        self._update_text(text)
        self.update_btn.setText("Try again")
        self.update_btn.setEnabled(True)
        if self.update_box.isVisible():
            self.notify("The update did not finish", text)

    def _show_notes(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle(f"XStudio {self._release.version}")
        box.setTextFormat(Qt.PlainText)
        box.setText(self._release.notes[:3000] or "No release notes.")
        box.exec()

    def _start_update(self) -> None:
        self.update_btn.setEnabled(False)
        self.update_btn.setText("Downloading 0%")
        self.updates.download(self._release)

    def _install_update(self, path: str) -> None:
        if self.ctx.runner.is_running():
            self._update_failed("Wait until the current task is finished, then try again.")
            return
        updater.start_installer(path)
        self.close()

    # window ---------------------------------------------------------------------
    def toggle_max(self) -> None:
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _edges(self, pos) -> Qt.Edges:
        edges = Qt.Edges()
        if self.isMaximized() or not self.rect().contains(pos):
            return edges
        if pos.x() < EDGE:
            edges |= Qt.LeftEdge
        elif pos.x() >= self.width() - EDGE:
            edges |= Qt.RightEdge
        if pos.y() < EDGE:
            edges |= Qt.TopEdge
        elif pos.y() >= self.height() - EDGE:
            edges |= Qt.BottomEdge
        return edges

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        """Resizing for a window without a frame."""
        if event.type() in (QEvent.HoverMove, QEvent.MouseButtonPress) and isinstance(obj, QWidget) and obj.window() is self:
            pos = self.mapFromGlobal(event.globalPosition().toPoint())
            edges = self._edges(pos)
            if event.type() == QEvent.MouseButtonPress:
                if edges and event.button() == Qt.LeftButton and self.windowHandle():
                    self.windowHandle().startSystemResize(edges)
                    return True
            elif obj is self:
                both = edges & (Qt.LeftEdge | Qt.RightEdge) and edges & (Qt.TopEdge | Qt.BottomEdge)
                if both:
                    fdiag = edges in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge)
                    self.setCursor(Qt.SizeFDiagCursor if fdiag else Qt.SizeBDiagCursor)
                elif edges:
                    self.setCursor(Qt.SizeHorCursor if edges & (Qt.LeftEdge | Qt.RightEdge) else Qt.SizeVerCursor)
                else:
                    self.unsetCursor()
        return False

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        self.setAttribute(Qt.WA_Hover)
        if sys.platform.startswith("win"):
            try:  # rounded corners on Windows 11
                value = ctypes.c_int(2)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(int(self.winId()), 33, ctypes.byref(value), 4)
            except (OSError, AttributeError):
                pass

    def resizeEvent(self, e) -> None:  # noqa: N802
        self.cobweb.setGeometry(self.rect())
        self.cobweb.lower()
        super().resizeEvent(e)

    def closeEvent(self, e) -> None:  # noqa: N802
        if self.ctx.runner.is_running() and QMessageBox.question(
                self, "Close XStudio", "A task is still running. Stop it and close XStudio?") != QMessageBox.Yes:
            e.ignore()
            return
        if not self.isMaximized():
            self.cfg["win_w"], self.cfg["win_h"] = self.width(), self.height()
        self.cfg.save()
        QApplication.instance().removeEventFilter(self)
        self.ctx.shutdown()
        super().closeEvent(e)
