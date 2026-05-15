from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)


class JogPanel(QGroupBox):
    jog = Signal(str, float)
    home = Signal(str)
    motors_off = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("手动移动 (Jog)", parent)
        self._step_group = QButtonGroup(self)
        steps = [0.1, 1.0, 10.0]
        step_row = QHBoxLayout()
        step_row.addWidget(QLabel("步长 mm:"))
        for s in steps:
            rb = QRadioButton(str(s))
            rb.setProperty("step_mm", s)
            self._step_group.addButton(rb)
            step_row.addWidget(rb)
        self._step_group.buttons()[1].setChecked(True)

        grid = QGridLayout()
        # Layout: Y+ top, X left/right, Z on side — typical printer UI
        grid.addWidget(self._mk_jog("Y+", "Y", +1), 0, 1)
        grid.addWidget(self._mk_jog("X-", "X", -1), 1, 0)
        grid.addWidget(self._mk_home_xy(), 1, 1)
        grid.addWidget(self._mk_jog("X+", "X", +1), 1, 2)
        grid.addWidget(self._mk_jog("Y-", "Y", -1), 2, 1)
        z_col = QVBoxLayout()
        z_col.addWidget(self._mk_jog("Z+", "Z", +1))
        z_col.addWidget(self._mk_jog("Z-", "Z", -1))
        zw = QWidget()
        zw.setLayout(z_col)
        grid.addWidget(zw, 0, 3, 3, 1)

        home_row = QHBoxLayout()
        for label, axes in [("回零 XYZ", "XYZ"), ("回零 Z", "Z")]:
            b = QPushButton(label)
            b.clicked.connect(lambda _, a=axes: self.home.emit(a))
            home_row.addWidget(b)
        mot_off = QPushButton("电机释放 M84")
        mot_off.clicked.connect(self.motors_off.emit)
        home_row.addWidget(mot_off)

        lay = QVBoxLayout(self)
        lay.addLayout(step_row)
        lay.addLayout(grid)
        lay.addLayout(home_row)

    def _step_mm(self) -> float:
        for b in self._step_group.buttons():
            if b.isChecked():
                return float(b.property("step_mm"))
        return 1.0

    def _mk_jog(self, title: str, axis: str, direction: int) -> QPushButton:
        b = QPushButton(title)
        b.clicked.connect(lambda: self.jog.emit(axis, direction * self._step_mm()))
        return b

    def _mk_home_xy(self) -> QPushButton:
        b = QPushButton("回零 XY")
        b.clicked.connect(lambda: self.home.emit("XY"))
        return b
