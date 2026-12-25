"""The moving web behind the interface. Points drift by themselves and lean towards the mouse."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QLineF, QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .config import Config
from . import theme


class Node:
    __slots__ = ("x", "y", "vx", "vy", "r")

    def __init__(self, w: int, h: int, speed: float) -> None:
        self.x, self.y = random.uniform(0, w), random.uniform(0, h)
        angle = random.uniform(0, math.tau)
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.r = random.uniform(1.2, 2.5)


class CobwebBackground(QWidget):
    LEVELS = 6  # lines are drawn per brightness level, which is much faster than one by one

    def __init__(self, cfg: Config, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._nodes: list[Node] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.reload()

    def reload(self) -> None:
        cfg = self.cfg
        self._a, self._b = QColor(theme.color(cfg, "accent")), QColor(theme.color(cfg, "accent_2"))
        self._link = max(40, int(cfg["cobweb_link_dist"]))
        count, speed = max(10, int(cfg["cobweb_nodes"])), float(cfg["cobweb_speed"])
        w, h = max(self.width(), 100), max(self.height(), 100)
        self._nodes = (self._nodes + [Node(w, h, speed) for _ in range(count - len(self._nodes))])[:count]
        if cfg["cobweb_enabled"]:
            self._timer.start(int(1000 / min(60, max(10, int(cfg["cobweb_fps"])))))
        else:
            self._timer.stop()
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        old = event.oldSize()
        ow, oh = max(old.width(), 100), max(old.height(), 100)
        for n in self._nodes:
            n.x *= self.width() / ow
            n.y *= self.height() / oh
        super().resizeEvent(event)

    def _tick(self) -> None:
        if not self.isVisible() or self.window().isMinimized():
            return
        w, h = self.width(), self.height()
        mouse = self.mapFromGlobal(QCursor.pos())
        near = self.rect().contains(mouse)
        for n in self._nodes:
            n.x += n.vx
            n.y += n.vy
            if near:
                dx, dy = mouse.x() - n.x, mouse.y() - n.y
                d = math.hypot(dx, dy)
                if 40 < d < 170:
                    n.x += dx / d * 0.35
                    n.y += dy / d * 0.35
            if not 0 <= n.x <= w:
                n.vx = abs(n.vx) if n.x < 0 else -abs(n.vx)
                n.x = min(max(n.x, 0), w)
            if not 0 <= n.y <= h:
                n.vy = abs(n.vy) if n.y < 0 else -abs(n.vy)
                n.y = min(max(n.y, 0), h)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        for colour, x, y in ((self._a, 0.95, 0.0), (self._b, 0.25, 1.05)):
            glow = QRadialGradient(w * x, h * y, max(w, h) * 0.62)
            glow.setColorAt(0, QColor(colour.red(), colour.green(), colour.blue(), 34))
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            p.fillRect(self.rect(), glow)
        if self.cfg["cobweb_enabled"]:
            groups: list[list[QLineF]] = [[] for _ in range(self.LEVELS)]
            nodes, link = self._nodes, self._link
            for i, a in enumerate(nodes):
                for b in nodes[i + 1:]:
                    dx, dy = a.x - b.x, a.y - b.y
                    if abs(dx) < link and abs(dy) < link:
                        d = math.hypot(dx, dy)
                        if d < link:
                            groups[int((1 - d / link) * (self.LEVELS - 0.01))].append(QLineF(a.x, a.y, b.x, b.y))
            for level, lines in enumerate(groups):
                if lines:
                    c = QColor(self._a)
                    c.setAlpha(int(150 * (level + 1) / self.LEVELS))
                    p.setPen(QPen(c, 1))
                    p.drawLines(lines)
            dot = QColor(self._b)
            dot.setAlpha(210)
            p.setPen(Qt.NoPen)
            p.setBrush(dot)
            for n in nodes:
                p.drawEllipse(QPointF(n.x, n.y), n.r, n.r)
        p.end()
