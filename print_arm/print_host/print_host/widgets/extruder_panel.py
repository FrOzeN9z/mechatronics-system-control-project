from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)


class ExtruderPanel(QGroupBox):
    extrude = Signal(float, int)
    retract = Signal(float, int)

    def __init__(self, parent=None) -> None:
        super().__init__("挤出机", parent)
        self._len = QSpinBox()
        self._len.setRange(1, 500)
        self._len.setValue(5)
        self._speed = QSpinBox()
        self._speed.setRange(60, 12000)
        self._speed.setValue(300)
        self._speed.setSingleStep(60)

        ex = QPushButton("挤出")
        re = QPushButton("回抽")
        ex.clicked.connect(lambda: self.extrude.emit(float(self._len.value()), int(self._speed.value())))
        re.clicked.connect(lambda: self.retract.emit(float(self._len.value()), int(self._speed.value())))

        form = QFormLayout()
        form.addRow("长度 mm", self._len)
        form.addRow("速度 mm/min", self._speed)
        row = QHBoxLayout()
        row.addWidget(ex)
        row.addWidget(re)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addLayout(row)
