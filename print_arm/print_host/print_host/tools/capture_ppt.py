"""
无硬件导出 PPT 用 PNG：上位机界面截图 + 软件总览 + 机械臂电机控制配图。

在项目根目录 print_host/ 下执行：
  .venv312\\Scripts\\python -m print_host.tools.capture_ppt

输出：
  · print_host/demo_assets/ppt_export/ — 上位机截图与总览图
  · ../robot/demo_assets/ppt_export/ — robot_01…04 电机/任务/UART/手柄流
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QTabWidget


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _render_software_overview_png(path: Path) -> None:
    w_px, h_px = 1000, 560
    pm = QPixmap(w_px, h_px)
    pm.fill(QColor(252, 252, 252))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont()
    font.setPointSize(10)
    p.setFont(font)
    pen = QPen(QColor(40, 40, 40))
    pen.setWidth(2)
    p.setPen(pen)

    def box(x: int, y: int, bw: int, bh: int, title: str, lines: list[str]) -> None:
        p.drawRoundedRect(x, y, bw, bh, 8, 8)
        p.drawText(x + 12, y + 26, title)
        ly = y + 48
        for line in lines:
            p.drawText(x + 12, ly, line)
            ly += 22

    box(40, 40, 300, 200, "print_host（PySide6 上位机）", [
        "· 串口连接 / G-code 终端",
        "· 温度、点动、挤出控制",
        "· 任务：打开 G-code、外部切片",
        "· XY 轨迹预览（离线可截图）",
    ])
    box(380, 40, 280, 160, "FDM 打印机（Marlin 等）", [
        "· 接收 G-code 行流",
        "· M105 温度回传解析",
    ])
    box(700, 40, 260, 160, "外部切片器", [
        "· PrusaSlicer / OrcaSlicer",
        "· 控制台导出 .gcode",
    ])
    box(380, 260, 580, 240, "robot/（STM32F407 固件，仓库内）", [
        "· 逆运动学、关节指令框架",
        "· UART 文本命令、MQTT（ESP8266）",
        "· robot_joystick.py：手柄经串口 remote_event",
    ])

    p.drawLine(340, 140, 380, 120)
    p.drawLine(660, 120, 700, 120)
    p.drawLine(520, 200, 520, 260)
    p.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    pm.save(str(path))


def main() -> int:
    root = _project_root()
    demo = root / "demo_assets"
    gcode_path = demo / "sample_demo.gcode"
    out_dir = demo / "ppt_export"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not gcode_path.is_file():
        print(f"缺少示例文件: {gcode_path}", file=sys.stderr)
        return 1

    app = QApplication(sys.argv)
    from print_host.main_window import MainWindow

    w = MainWindow()
    w.resize(1100, 720)
    w.show()
    QApplication.processEvents()

    w._load_gcode_path(str(gcode_path))
    w._job.set_gcode_path(str(gcode_path))
    w._conn.set_connected(True)
    w._console.append_line("ok")
    w._on_serial_line("T:210.3 / 220.0 B:59.9 / 60.0")
    w._console.append_line("echo:busy processing")
    QApplication.processEvents()

    w.grab().save(str(out_dir / "01_上位机_打印与终端_演示数据.png"))

    tabs = w.findChild(QTabWidget)
    if tabs is not None:
        tabs.setCurrentIndex(1)
        QApplication.processEvents()
        w.grab().save(str(out_dir / "02_上位机_手动与挤出.png"))
        tabs.setCurrentIndex(0)

    n = len(w._gcode_lines)
    if n > 0:
        w._preview.set_exec_line_index(max(0, n // 2))
        QApplication.processEvents()
        w.grab().save(str(out_dir / "03_上位机_XY预览_模拟打印进度.png"))
        w._preview.set_exec_line_index(None)

    _render_software_overview_png(out_dir / "04_软件模块关系_示意图.png")

    from print_host.tools import robot_diagrams

    robot_diagrams.main()

    w.close()
    QApplication.processEvents()

    print(f"已写入（上位机）: {out_dir}")
    for f in sorted(out_dir.glob("*.png")):
        print(f"  - {f.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
