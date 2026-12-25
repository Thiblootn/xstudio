"""Small building blocks shared by the pages."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPainterPath, QPixmap, QTextCursor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QVBoxLayout, QWidget,
)

from .. import theme
from ..config import Config

ASSETS = Path(__file__).resolve().parent.parent / "assets"

_PATHS = {
    "home": '<path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "tools": '<path d="M4 6h10M18 6h2M4 12h2M10 12h10M4 18h7M15 18h5"/><circle cx="16" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="13" cy="18" r="2"/>',
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M5.6 18.4l2.2-2.2M16.2 7.8l2.2-2.2"/>',
    "terminal": '<path d="M4 6l5 5-5 5M12 18h8"/>',
    "ok": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>',
    "missing": '<circle cx="12" cy="12" r="9" stroke-dasharray="3 3"/>',
    "broken": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.1"/>',
    "checking": '<path d="M12 3a9 9 0 1 0 9 9"/>',
}


def icon_pixmap(name: str, color: str, size: int = 20) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{_PATHS[name]}</svg>')
    ratio = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    pix = QPixmap(int(size * ratio), int(size * ratio))
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pix.setDevicePixelRatio(ratio)
    return pix


def nav_icon(name: str) -> QIcon:
    icon = QIcon()
    icon.addPixmap(icon_pixmap(name, theme.MUTED), QIcon.Normal, QIcon.Off)
    icon.addPixmap(icon_pixmap(name, "#FFFFFF"), QIcon.Normal, QIcon.On)
    return icon


def label(text: str, kind: str = "", wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName(kind)
    lbl.setWordWrap(wrap)
    lbl.setTextFormat(Qt.PlainText)
    return lbl


def button(text: str, on_click=None, kind: str = "") -> QPushButton:
    b = QPushButton(text.replace("&", "&&"))
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if on_click:
        b.clicked.connect(lambda _checked=False: on_click())
    return b


def card(kind: str = "Card", vertical: bool = True, margins: int = 20, spacing: int = 12):
    frame = QFrame()
    frame.setObjectName(kind)
    lay = QVBoxLayout(frame) if vertical else QHBoxLayout(frame)
    lay.setContentsMargins(margins, margins - 2, margins, margins - 2)
    lay.setSpacing(spacing)
    return frame, lay


def rounded(path: str, size: int) -> QPixmap:
    src = QPixmap(path)
    out = QPixmap(size * 2, size * 2)
    out.fill(Qt.transparent)
    if not src.isNull():
        p = QPainter(out)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(out.rect()), size * 0.45, size * 0.45)
        p.setClipPath(clip)
        p.drawPixmap(out.rect(), src)
        p.end()
    out.setDevicePixelRatio(2)
    return out


class Page(QScrollArea):
    """A scrolling page with a title, a subtitle and room for content in self.body."""

    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("Plain")
        inner.setMaximumWidth(1080)  # long lines are hard to read on wide screens
        self.viewport().setAutoFillBackground(False)
        self.setWidget(inner)
        inner.setAutoFillBackground(False)
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(30, 20, 30, 24)
        self.body.setSpacing(14)
        self.head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(4)
        self.title = label(title, "H1")
        self.subtitle = label(subtitle, "Muted", wrap=True)
        col.addWidget(self.title)
        col.addWidget(self.subtitle)
        self.head.addLayout(col, 1)
        self.body.addLayout(self.head)


class ClickCard(QFrame):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("ProjectCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)


class Console(QPlainTextEdit):
    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.setObjectName("Console")
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        font = QFont(cfg["console_font"], int(cfg["console_font_size"]))
        font.setStyleHint(QFont.Monospace)
        self.document().setDefaultFont(font)
        self._cr = False

    def write(self, text: str, color: str = "#C8D0E2") -> None:
        """Append text. A lone carriage return rewrites the current line (progress bars)."""
        follow = self.verticalScrollBar().value() >= self.verticalScrollBar().maximum() - 4
        cur = QTextCursor(self.document())
        cur.movePosition(QTextCursor.End)
        fmt = cur.charFormat()
        fmt.setForeground(QColor(color))
        text = (("\r" if self._cr else "") + text).replace("\r\n", "\n")
        self._cr = text.endswith("\r")
        first, *rest = (text[:-1] if self._cr else text).split("\r")
        cur.insertText(first, fmt)
        for part in rest:
            cur.movePosition(QTextCursor.StartOfBlock, QTextCursor.KeepAnchor)
            cur.removeSelectedText()
            cur.insertText(part, fmt)
        if follow:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())


class ConsolePanel(QFrame):
    """Console with a toolbar, a thin activity bar and an input for prompts."""

    answered = Signal(str)
    stop = Signal()
    hide_me = Signal()

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.setObjectName("ConsolePanel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 10, 10)
        lay.setSpacing(6)
        bar = QHBoxLayout()
        self.status = label("Console", "Muted")
        bar.addWidget(self.status)
        bar.addStretch(1)
        self.btn_stop = button("Stop", self.stop.emit, "Danger")
        bar.addWidget(self.btn_stop)
        bar.addWidget(button("Copy", lambda: QGuiApplication.clipboard().setText(self.view.toPlainText()), "Ghost"))
        bar.addWidget(button("Clear", lambda: self.view.clear(), "Ghost"))
        bar.addWidget(button("Hide", self.hide_me.emit, "Ghost"))
        lay.addLayout(bar)
        self.activity = QProgressBar()
        self.activity.setRange(0, 0)
        self.activity.setTextVisible(False)
        lay.addWidget(self.activity)
        self.view = Console(cfg)
        lay.addWidget(self.view, 1)
        self.answer = QLineEdit()
        self.answer.setPlaceholderText("Does xtool ask something? Type your answer and press Enter")
        self.answer.returnPressed.connect(self._send)
        lay.addWidget(self.answer)
        self.set_busy(False)

    def set_busy(self, busy: bool) -> None:
        self.activity.setVisible(busy)
        self.answer.setVisible(busy)
        self.btn_stop.setVisible(busy)

    def _send(self) -> None:
        self.answered.emit(self.answer.text())
        self.answer.clear()


class ComboBox(QComboBox):
    """Scrolling the page must not change a setting that happens to be under the mouse."""

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class SpinBox(QSpinBox):
    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class SetupRow(QFrame):
    """One line of the setup checklist."""

    COLORS = {"ok": theme.GOOD, "missing": theme.MUTED, "broken": theme.WARN, "checking": theme.FAINT}

    def __init__(self, title: str, why: str) -> None:
        super().__init__()
        self.setObjectName("Plain")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 7, 0, 7)
        lay.setSpacing(14)
        self.icon = QLabel()
        self.icon.setFixedSize(QSize(24, 24))
        lay.addWidget(self.icon)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(title, "H2"))
        self.detail = label(why, "Muted", wrap=True)
        col.addWidget(self.detail)
        lay.addLayout(col, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        lay.addLayout(self.actions)
        self.why = why

    def set_status(self, state: str, detail: str, buttons: list[QPushButton]) -> None:
        self.icon.setPixmap(icon_pixmap(state, self.COLORS[state], 24))
        self.detail.setText(f"{detail}. {self.why}" if state == "missing" else detail)
        while self.actions.count():
            w = self.actions.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for b in buttons:
            self.actions.addWidget(b)
