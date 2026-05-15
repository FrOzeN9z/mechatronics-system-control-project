from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class PrintJobPanel(QGroupBox):
    open_file = Signal(str)
    request_external_slice = Signal()
    start_print = Signal()
    pause_print = Signal()
    resume_print = Signal()
    cancel_print = Signal()
    emergency_stop = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("打印任务", parent)
        self._path = QLabel("未选择文件")
        self._path.setWordWrap(True)
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._btn_open = QPushButton("打开 G-code…")
        self._btn_slice = QPushButton("STL→G-code（外部切片）")
        self._btn_start = QPushButton("开始")
        self._btn_pause = QPushButton("暂停")
        self._btn_resume = QPushButton("继续")
        self._btn_cancel = QPushButton("停止")
        self._btn_estop = QPushButton("急停 M112")
        self._btn_estop.setStyleSheet("color: #b00020; font-weight: bold;")

        self._btn_open.clicked.connect(self._pick_file)
        self._btn_slice.clicked.connect(self.request_external_slice.emit)
        self._btn_start.clicked.connect(self.start_print.emit)
        self._btn_pause.clicked.connect(self.pause_print.emit)
        self._btn_resume.clicked.connect(self.resume_print.emit)
        self._btn_cancel.clicked.connect(self.cancel_print.emit)
        self._btn_estop.clicked.connect(self.emergency_stop.emit)

        row1 = QHBoxLayout()
        row1.addWidget(self._btn_open)
        row1.addWidget(self._btn_slice)
        row1.addWidget(self._btn_start)
        row1.addWidget(self._btn_pause)
        row1.addWidget(self._btn_resume)
        row1.addWidget(self._btn_cancel)
        row2 = QHBoxLayout()
        row2.addWidget(self._btn_estop)

        lay = QVBoxLayout(self)
        lay.addWidget(self._path)
        lay.addWidget(self._bar)
        lay.addLayout(row1)
        lay.addLayout(row2)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 G-code",
            str(Path.home()),
            "G-code (*.gcode *.gco *.nc *.txt);;所有文件 (*.*)",
        )
        if path:
            self._path.setText(path)
            self.open_file.emit(path)

    def set_progress(self, pct: int) -> None:
        self._bar.setValue(max(0, min(100, pct)))

    def set_slice_busy(self, busy: bool) -> None:
        self._btn_slice.setEnabled(not busy)

    def current_file(self) -> str | None:
        t = self._path.text()
        if not t or t == "未选择文件":
            return None
        return t

    def set_gcode_path(self, path: str) -> None:
        self._path.setText(path)
