from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .device_link import PrintDeviceHub
from .marlin_parse import parse_temperature_line
from .slicer_config import SlicerHostConfig
from .slicer_runner import build_slice_command, validate_console_exe
from .widgets import (
    ConnectionPanel,
    ExtruderPanel,
    GcodeConsole,
    GcodeXyPreview,
    JogPanel,
    PrintJobPanel,
    TemperaturePanel,
)
from .widgets.slicer_settings_dialog import SlicerSettingsDialog


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Print Host — FDM 上位机")
        self.resize(1100, 720)

        self._devices = PrintDeviceHub(self)
        m = self._devices.marlin
        m.line_received.connect(self._on_marlin_line)
        m.error.connect(self._on_marlin_error)
        m.connected_changed.connect(self._on_marlin_connected)
        r = self._devices.robot
        r.line_received.connect(self._on_robot_line)
        r.error.connect(self._on_robot_error)
        r.connected_changed.connect(self._on_robot_connected)

        self._conn_marlin = ConnectionPanel(title="Marlin（挤出/加热）")
        self._conn_marlin.refresh_clicked.connect(self._conn_marlin.refresh_ports)
        self._conn_marlin.connect_clicked.connect(self._do_connect_marlin)
        self._conn_marlin.disconnect_clicked.connect(m.disconnect_port)

        self._conn_robot = ConnectionPanel(title="机械臂")
        self._conn_robot.refresh_clicked.connect(self._conn_robot.refresh_ports)
        self._conn_robot.connect_clicked.connect(self._do_connect_robot)
        self._conn_robot.disconnect_clicked.connect(r.disconnect_port)

        self._temp = TemperaturePanel()
        self._temp.set_hotend.connect(self._cmd_hotend)
        self._temp.set_bed.connect(self._cmd_bed)
        self._temp.fan_on.connect(self._cmd_fan_on)
        self._temp.fan_off.connect(lambda: self._send_raw("M107"))

        self._jog = JogPanel()
        self._jog.jog.connect(self._cmd_jog)
        self._jog.home.connect(self._cmd_home)
        self._jog.motors_off.connect(lambda: self._send_raw("M84"))

        self._extr = ExtruderPanel()
        self._extr.extrude.connect(self._cmd_extrude)
        self._extr.retract.connect(self._cmd_retract)

        self._job = PrintJobPanel()
        self._job.open_file.connect(self._load_gcode_path)
        self._job.request_external_slice.connect(self._pick_stl_and_slice)
        self._job.start_print.connect(self._print_start)
        self._job.pause_print.connect(self._print_pause)
        self._job.resume_print.connect(self._print_resume)
        self._job.cancel_print.connect(self._print_cancel)
        self._job.emergency_stop.connect(lambda: self._send_raw("M112"))

        self._console = GcodeConsole()
        self._console.send_line.connect(self._send_raw)

        self._preview = GcodeXyPreview()

        tabs = QTabWidget()
        ctrl = QWidget()
        c_lay = QVBoxLayout(ctrl)
        c_lay.addWidget(self._job)
        split_prev = QSplitter(Qt.Orientation.Vertical)
        split_prev.addWidget(self._preview)
        split_prev.addWidget(self._console)
        split_prev.setStretchFactor(0, 0)
        split_prev.setStretchFactor(1, 1)
        c_lay.addWidget(split_prev, stretch=1)

        manual = QWidget()
        m_lay = QVBoxLayout(manual)
        m_lay.addWidget(self._jog)
        m_lay.addWidget(self._extr)
        m_lay.addStretch(1)

        tabs.addTab(ctrl, "打印 / 终端")
        tabs.addTab(manual, "手动 / 挤出")

        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.addWidget(self._conn_marlin)
        r_lay.addWidget(self._conn_robot)
        r_lay.addWidget(self._temp)
        r_lay.addStretch(1)

        root = QWidget()
        h = QHBoxLayout(root)
        h.addWidget(tabs, stretch=3)
        h.addWidget(right, stretch=1)
        self.setCentralWidget(root)

        self._poll = QTimer(self)
        self._poll.setInterval(2000)
        self._poll.timeout.connect(lambda: self._send_raw("M105"))

        self._print_timer = QTimer(self)
        self._print_timer.setInterval(80)
        self._print_timer.timeout.connect(self._print_tick)

        self._gcode_lines: list[str] = []
        self._gcode_index = 0
        self._printing = False
        self._paused = False

        self._slice_output_path: Path | None = None
        self._slice_proc = QProcess(self)
        self._slice_proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._slice_proc.readyReadStandardOutput.connect(self._on_slice_process_output)
        self._slice_proc.finished.connect(self._on_slice_process_finished)

        self._build_menu()
        self.statusBar().showMessage("就绪")

    def _build_menu(self) -> None:
        m_file = self.menuBar().addMenu("文件")
        a_quit = QAction("退出", self)
        a_quit.triggered.connect(self.close)
        m_file.addAction(a_quit)

        m_mach = self.menuBar().addMenu("机器")
        for text, cmd in [
            ("固件信息 M115", "M115"),
            ("当前位置 M114", "M114"),
            ("保存 EEPROM M500", "M500"),
        ]:
            a = QAction(text, self)
            a.triggered.connect(lambda _, c=cmd: self._send_raw(c))
            m_mach.addAction(a)

        m_slice = self.menuBar().addMenu("切片器")
        a_cfg = QAction("设置路径…", self)
        a_cfg.triggered.connect(self._open_slicer_settings)
        m_slice.addAction(a_cfg)

    def _do_connect_marlin(self) -> None:
        port = self._conn_marlin.selected_port()
        if not port:
            QMessageBox.warning(self, "连接", "请选择 Marlin 串口")
            return
        ok = self._devices.marlin.connect_port(port, self._conn_marlin.baudrate())
        if ok:
            self.statusBar().showMessage(f"Marlin 已连接 {port}")
            self._poll.start()
        else:
            self.statusBar().showMessage("Marlin 连接失败")

    def _do_connect_robot(self) -> None:
        port = self._conn_robot.selected_port()
        if not port:
            QMessageBox.warning(self, "连接", "请选择机械臂串口")
            return
        ok = self._devices.robot.connect_port(port, self._conn_robot.baudrate())
        if ok:
            self.statusBar().showMessage(f"机械臂已连接 {port}")
        else:
            self.statusBar().showMessage("机械臂连接失败")

    def _on_marlin_connected(self, ok: bool) -> None:
        self._conn_marlin.set_connected(ok)
        if not ok:
            self._poll.stop()

    def _on_robot_connected(self, ok: bool) -> None:
        self._conn_robot.set_connected(ok)

    def _on_marlin_error(self, msg: str) -> None:
        self._console.append_line(f"[Marlin][错误] {msg}")
        self.statusBar().showMessage(msg, 5000)

    def _on_robot_error(self, msg: str) -> None:
        self._console.append_line(f"[臂][错误] {msg}")
        self.statusBar().showMessage(msg, 5000)

    def _on_marlin_line(self, line: str) -> None:
        self._console.append_line(line)
        hc, ht, bc, bt = parse_temperature_line(line)
        if hc is not None or bc is not None:
            self._temp.update_display(hc, ht, bc, bt)

    def _on_robot_line(self, line: str) -> None:
        self._console.append_line(f"[臂] {line}")

    def _send_raw(self, cmd: str) -> None:
        if not self._devices.marlin.is_open:
            self._console.append_line("[Marlin 未连接] 命令未发送")
            return
        self._devices.marlin.write_line(cmd)

    def _cmd_hotend(self, t: int) -> None:
        self._send_raw(f"M104 S{t}")

    def _cmd_bed(self, t: int) -> None:
        self._send_raw(f"M140 S{t}")

    def _cmd_fan_on(self, pwm: int) -> None:
        self._send_raw(f"M106 S{pwm}")

    def _cmd_jog(self, axis: str, delta_mm: float) -> None:
        self._send_raw("G91")
        self._send_raw(f"G0 {axis}{delta_mm:+.3f} F3000")
        self._send_raw("G90")

    def _cmd_home(self, axes: str) -> None:
        self._send_raw(f"G28 {axes}")

    def _cmd_extrude(self, mm: float, f: int) -> None:
        self._send_raw("M83")
        self._send_raw(f"G1 E{mm:.3f} F{f}")

    def _cmd_retract(self, mm: float, f: int) -> None:
        self._send_raw("M83")
        self._send_raw(f"G1 E{-mm:.3f} F{f}")

    def _open_slicer_settings(self) -> None:
        cfg = SlicerHostConfig.load()
        dlg = SlicerSettingsDialog(cfg, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            dlg.result_config().save()
            self.statusBar().showMessage("切片器配置已保存", 3000)

    def _pick_stl_and_slice(self) -> None:
        if self._slice_proc.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(self, "切片", "已有切片任务在运行，请稍候。")
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择模型（交给外部切片器）",
            str(Path.home()),
            "模型 (*.stl *.STL *.3mf *.STEP *.step *.stp);;所有文件 (*.*)",
        )
        if path:
            self._run_external_slice(Path(path))

    def _run_external_slice(self, model_path: Path) -> None:
        cfg = SlicerHostConfig.load()
        if not validate_console_exe(cfg.console_exe):
            QMessageBox.warning(
                self,
                "切片器",
                "请先在菜单「切片器」→「设置路径…」中指定 prusa-slicer-console.exe\n"
                "或 orca-slicer-console.exe 等控制台程序。",
            )
            return
        out_gcode = model_path.with_suffix(".gcode")
        self._slice_output_path = out_gcode
        cmd = build_slice_command(cfg, model_path, out_gcode)
        self._console.append_line("[切片] 命令: " + " ".join(cmd))
        self._job.set_slice_busy(True)
        self.statusBar().showMessage("正在外部切片…")
        self._slice_proc.setWorkingDirectory(str(model_path.resolve().parent))
        self._slice_proc.setProgram(cmd[0])
        self._slice_proc.setArguments(cmd[1:])
        self._slice_proc.start()

    def _on_slice_process_output(self) -> None:
        data = bytes(self._slice_proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        for line in data.splitlines():
            if line.strip():
                self._console.append_line(f"[切片] {line}")

    def _on_slice_process_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._job.set_slice_busy(False)
        out = self._slice_output_path
        self._slice_output_path = None
        if exit_code != 0:
            QMessageBox.warning(
                self,
                "切片失败",
                f"外部进程退出码 {exit_code}。请查看终端中 [切片] 开头的日志。",
            )
            self.statusBar().showMessage("切片失败")
            return
        if out is not None and out.is_file():
            self._job.set_gcode_path(str(out))
            self._load_gcode_path(str(out))
            self.statusBar().showMessage(f"已生成并载入 {out.name}")
        else:
            QMessageBox.warning(
                self,
                "切片",
                f"未找到输出文件：\n{out}\n"
                "若切片器把 G-code 写到其它路径，请手动「打开 G-code」。",
            )
            self.statusBar().showMessage("切片输出文件未找到")

    def _load_gcode_path(self, path: str) -> None:
        self._gcode_lines = []
        self._gcode_index = 0
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            QMessageBox.warning(self, "文件", str(e))
            return
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith(";"):
                continue
            if ";" in s:
                s = s.split(";", 1)[0].strip()
            if s:
                self._gcode_lines.append(s)
        self._job.set_progress(0)
        if self._gcode_lines:
            self._preview.load_gcode_lines(self._gcode_lines)
        else:
            self._preview.clear()
        self.statusBar().showMessage(f"已载入 {len(self._gcode_lines)} 行")

    def _print_start(self) -> None:
        if not self._devices.marlin.is_open:
            QMessageBox.warning(self, "打印", "请先连接 Marlin 串口")
            return
        if not self._gcode_lines:
            QMessageBox.warning(self, "打印", "请先打开 G-code 文件")
            return
        self._paused = False
        self._printing = True
        self._print_timer.start()
        self.statusBar().showMessage("打印中…")

    def _print_pause(self) -> None:
        self._paused = True
        self._print_timer.stop()
        self._send_raw("M25")
        self.statusBar().showMessage("已暂停")

    def _print_resume(self) -> None:
        if not self._printing:
            return
        self._paused = False
        self._print_timer.start()
        self._send_raw("M24")
        self.statusBar().showMessage("继续打印")

    def _print_cancel(self) -> None:
        self._printing = False
        self._paused = False
        self._print_timer.stop()
        self._preview.set_exec_line_index(None)
        self._send_raw("M410")
        self.statusBar().showMessage("已请求停止")

    def _print_tick(self) -> None:
        if not self._printing or self._paused or not self._devices.marlin.is_open:
            return
        n = len(self._gcode_lines)
        if n == 0:
            self._print_timer.stop()
            return
        if self._gcode_index >= n:
            self._printing = False
            self._print_timer.stop()
            self._job.set_progress(100)
            self._preview.set_exec_line_index(None)
            self.statusBar().showMessage("打印完成")
            return
        line = self._gcode_lines[self._gcode_index]
        self._gcode_index += 1
        self._devices.marlin.write_line(line)
        self._job.set_progress(int(100 * self._gcode_index / n))
        self._preview.set_exec_line_index(self._gcode_index - 1)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._print_timer.stop()
        self._poll.stop()
        if self._slice_proc.state() != QProcess.ProcessState.NotRunning:
            self._slice_proc.kill()
            self._slice_proc.waitForFinished(5000)
        self._devices.disconnect_all()
        super().closeEvent(event)
