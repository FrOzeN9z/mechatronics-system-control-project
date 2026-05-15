from __future__ import annotations

import re
from dataclasses import dataclass

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

_TOKEN = re.compile(r"([A-Za-z])(-?[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)")


@dataclass
class _PreviewState:
    points: list[QPointF]
    line_index_for_point: list[int]
    pos_after_line: list[QPointF]


def _parse_gcode_preview(lines: list[str]) -> _PreviewState:
    """Extract XY polyline and tool position after each line (Marlin-style, G0/G1)."""
    abs_mode = True
    cur_x = 0.0
    cur_y = 0.0
    has_xy = False
    points: list[QPointF] = []
    line_index_for_point: list[int] = []
    pos_after_line: list[QPointF] = []

    def apply_axis(letter: str, val: float) -> None:
        nonlocal cur_x, cur_y, has_xy
        if letter == "X":
            cur_x = val if abs_mode else cur_x + val
            has_xy = True
        elif letter == "Y":
            cur_y = val if abs_mode else cur_y + val
            has_xy = True

    for line_i, raw in enumerate(lines):
        s = raw.strip()
        if not s:
            pos_after_line.append(QPointF(cur_x, cur_y) if has_xy else QPointF())
            continue
        head = s.split(None, 1)[0].upper()
        if head in ("G90", "G91"):
            abs_mode = head == "G90"
            pos_after_line.append(QPointF(cur_x, cur_y) if has_xy else QPointF())
            continue
        if head.startswith("G0") or head.startswith("G1") or head == "G00" or head == "G01":
            toks = {m.group(1).upper(): float(m.group(2)) for m in _TOKEN.finditer(s)}
            for ax in sorted(toks.keys()):
                if ax in "XY":
                    apply_axis(ax, toks[ax])
            if has_xy:
                points.append(QPointF(cur_x, cur_y))
                line_index_for_point.append(line_i)
        pos_after_line.append(QPointF(cur_x, cur_y) if has_xy else QPointF())

    return _PreviewState(
        points=points,
        line_index_for_point=line_index_for_point,
        pos_after_line=pos_after_line,
    )


class GcodeXyPreview(QWidget):
    """2D top-down preview of G-code XY moves (demo / presentation)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(180)
        self._points: list[QPointF] = []
        self._line_index_for_point: list[int] = []
        self._pos_after_line: list[QPointF] = []
        self._exec_index: int | None = None
        self._title = "G-code XY 预览（顶层）"

    def clear(self) -> None:
        self._points = []
        self._line_index_for_point = []
        self._pos_after_line = []
        self._exec_index = None
        self.update()

    def load_gcode_lines(self, lines: list[str]) -> None:
        st = _parse_gcode_preview(lines)
        self._points = st.points
        self._line_index_for_point = st.line_index_for_point
        self._pos_after_line = st.pos_after_line
        self._exec_index = None
        self.update()

    def set_exec_line_index(self, idx: int | None) -> None:
        self._exec_index = idx
        self.update()

    def _last_done_vertex(self, exec_line: int) -> int:
        """Largest vertex index whose originating G-code line index <= exec_line."""
        last = -1
        for vi, li in enumerate(self._line_index_for_point):
            if li <= exec_line:
                last = vi
            else:
                break
        return last

    def paintEvent(self, event) -> None:  # noqa: ANN001
        del event
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.fillRect(0, 0, w, h, QColor(30, 30, 30))
        p.setPen(QPen(QColor(100, 100, 100)))
        p.drawText(12, 22, self._title)
        if len(self._points) < 2:
            p.setPen(QColor(160, 160, 160))
            p.drawText(12, h // 2, "载入 G-code 后将显示 XY 轨迹")
            p.end()
            return

        xs = [pt.x() for pt in self._points]
        ys = [pt.y() for pt in self._points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max_x - min_x or 1.0
        span_y = max_y - min_y or 1.0
        margin = 24
        inner_w = max(1, w - 2 * margin)
        inner_h = max(1, h - 2 * margin)
        sx = inner_w / span_x
        sy = inner_h / span_y
        scale = min(sx, sy)
        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0
        ox = w / 2.0 - scale * cx
        oy = h / 2.0 + scale * cy

        def to_screen(pt: QPointF) -> QPointF:
            return QPointF(scale * pt.x() + ox, -scale * pt.y() + oy)

        path_pts = [to_screen(pt) for pt in self._points]
        pen_travel = QPen(QColor(90, 160, 220), 1.2, Qt.PenStyle.SolidLine)
        pen_done = QPen(QColor(80, 200, 120), 2.0, Qt.PenStyle.SolidLine)
        pen_head = QPen(QColor(255, 200, 80), 8.0, Qt.PenStyle.SolidLine)

        if self._exec_index is not None and 0 <= self._exec_index < len(self._pos_after_line):
            done_v = self._last_done_vertex(self._exec_index)
            p.setPen(pen_done)
            for i in range(max(0, done_v)):
                p.drawLine(path_pts[i], path_pts[i + 1])
            p.setPen(pen_travel)
            for i in range(max(0, done_v), len(path_pts) - 1):
                p.drawLine(path_pts[i], path_pts[i + 1])
            head = to_screen(self._pos_after_line[self._exec_index])
            p.setPen(pen_head)
            p.drawPoint(head)
        else:
            p.setPen(pen_travel)
            for i in range(len(path_pts) - 1):
                p.drawLine(path_pts[i], path_pts[i + 1])

        p.end()
