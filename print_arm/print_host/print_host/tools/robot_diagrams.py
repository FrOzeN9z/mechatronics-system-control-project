"""
机械臂（robot/）电机控制方案 PPT 配图 — 纯 Qt 绘制 PNG，无需硬件。

在仓库的 print_host 目录下执行：
  .venv312\\Scripts\\python -m print_host.tools.robot_diagrams

输出：print_arm/robot/demo_assets/ppt_export/
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap


def _print_arm_root() -> Path:
    # print_host/print_host/tools/this_file.py -> parents[3] = print_arm
    return Path(__file__).resolve().parents[3]


def _out_dir() -> Path:
    d = _print_arm_root() / "robot" / "demo_assets" / "ppt_export"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _font_title() -> QFont:
    f = QFont("Microsoft YaHei UI", 14)
    f.setBold(True)
    return f


def _font_body() -> QFont:
    return QFont("Microsoft YaHei UI", 10)


def render_01_motor_topology(path: Path) -> None:
    """CAN 总线 + Emm V5 闭环步进 + UART / 限位"""
    w, h = 1180, 640
    pm = QPixmap(w, h)
    pm.fill(QColor(252, 252, 252))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(45, 45, 45), 2)
    p.setPen(pen)
    p.setFont(_font_title())
    p.drawText(24, 36, "机械臂电机控制 — 硬件拓扑（与 robot/ 固件对应）")

    p.setFont(_font_body())
    # MCU
    p.drawRoundedRect(40, 80, 260, 200, 10, 10)
    p.drawText(56, 118, "STM32F407")
    p.drawText(56, 142, "· FreeRTOS 多任务")
    p.drawText(56, 166, "· CAN1：驱动 6 路关节")
    p.drawText(56, 190, "· USART1：文本指令")
    p.drawText(56, 214, "· GPIO：各关节限位（EXTI）")
    p.drawText(56, 238, "· 可选：ESP8266 MQTT")

    # CAN trunk
    p.setPen(QPen(QColor(0, 100, 180), 4))
    p.drawLine(300, 180, 380, 180)
    p.setPen(pen)
    p.drawText(310, 172, "CAN 总线")

    # 6 drivers
    bx, by, bw, bh, gap = 400, 70, 118, 88, 14
    for i in range(6):
        x = bx + (i % 3) * (bw + gap)
        y = by + (i // 3) * (bh + gap + 36)
        p.drawRoundedRect(x, y, bw, bh, 6, 6)
        p.drawText(x + 10, y + 28, f"关节{i + 1}")
        p.drawText(x + 10, y + 50, f"Emm V5")
        p.drawText(x + 10, y + 72, f"CAN 地址 {i + 1}")

    p.setPen(QPen(QColor(120, 120, 120), 1, Qt.PenStyle.DashLine))
    p.drawLine(380, 180, 400, 125)
    p.drawLine(380, 180, 400, 227)

    p.setPen(pen)
    p.setFont(_font_body())
    y0 = 360
    p.drawText(40, y0, "驱动层 API（Emm_V5.c / Emm_V5.h，张大头闭环步进协议）")
    bullets = [
        "· Emm_V5_Pos_Control：位置模式（脉冲步数 ← 关节角 × 减速比 × 3200/360，见 robot_joint_rotate_to）",
        "· Emm_V5_Vel_Control：速度模式（rpm，用于 PID 输出与远程周期控制）",
        "· Emm_V5_En_Control / Stop / 回零 / 读状态 等",
        "· can.rxFrameFlag：发送后等待应答，超时 ROBOT_CAN_TIMEOUT（10ms）",
    ]
    ly = y0 + 26
    for b in bullets:
        p.drawText(48, ly, b)
        ly += 24

    p.drawText(40, 520, "上位交互：PC 运行 robot_joystick.py → UART「remote_event …」；或 MQTT 文本（robot_cmd.c，宏可关）。")
    p.end()
    pm.save(str(path))


def render_02_software_flow(path: Path) -> None:
    """任务与队列"""
    w, h = 1100, 720
    pm = QPixmap(w, h)
    pm.fill(QColor(252, 252, 252))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(45, 45, 45), 2)
    p.setPen(pen)
    p.setFont(_font_title())
    p.drawText(24, 36, "固件软件架构 — 事件驱动控制任务")

    p.setFont(_font_body())

    def box(x: int, y: int, bw: int, bh: int, lines: list[str]) -> None:
        p.drawRoundedRect(x, y, bw, bh, 8, 8)
        ly = y + 26
        for line in lines:
            p.drawText(x + 12, ly, line)
            ly += 22

    box(40, 70, 280, 120, [
        "USART1 中断 / 接收",
        "→ robot_cmd_send_from_isr",
        "→ cmd_queue",
    ])
    box(360, 70, 300, 120, [
        "robot_cmd_service 任务",
        "robot_uart1_handle",
        "解析文本 → 调用处理函数",
    ])
    box(700, 70, 340, 120, [
        "robot_mqtt_handle（可选）",
        "ROBOT_MQTT_ENABLE=0 时未接入",
        "解析 MQTT 载荷 → 同逻辑",
    ])

    p.setPen(QPen(QColor(0, 120, 60), 3))
    p.drawLine(320, 130, 360, 130)
    p.drawLine(660, 130, 700, 130)
    p.setPen(pen)

    box(200, 240, 420, 140, [
        "处理函数入队 robot_event",
        "例：robot_send_abs_rotate_event",
        "     robot_send_auto_event",
        "     robot_send_remote_event",
        "→ event_queue（长度 ROBOT_MAX_EVENT_NUM）",
    ])

    p.setPen(QPen(QColor(180, 80, 0), 3))
    p.drawLine(410, 190, 410, 240)
    p.setPen(pen)

    box(200, 420, 680, 260, [
        "robot_control_task（高优先级 Realtime3）",
        "xQueueReceive(event_queue) → switch(event.type)",
        "",
        "ROBOT_JOINT_REL_ROTATE / ABS_ROTATE → robot_joint_rotate_to → Emm_V5_Pos_Control",
        "ROBOT_AUTO_EVENT → 逆解 + 路径插值 + PID（robot_auto_move_interpolation / robot_pid_run）",
        "ROBOT_REMOTE_CONTROL_EVENT → robot_pid_remote：末端速度积分 → IK → 关节 PID → Emm_V5_Vel_Control",
        "ROBOT_HARD/SOFT_RESET_EVENT → 硬/软复位流程",
        "ROBOT_LIMIT_SWITCH_EVENT → 限位触发后处理（中断里 stop + 入队）",
        "ROBOT_JOINTS_SYNC_EVENT → 多关节角度同步到位",
    ])

    p.setPen(QPen(QColor(180, 80, 0), 3))
    p.drawLine(410, 380, 410, 420)
    p.setPen(pen)

    p.drawText(40, 690, "运动学：robot_kinematics.c — DH 参数 D_H[]、逆解 robot_kinematics_inverse，与 g_robot.joints[] 角度状态同步。")
    p.end()
    pm.save(str(path))


def render_03_uart_command_table(path: Path) -> None:
    """UART 文本指令（robot_cmd.c 中 robot_uart1_cmd_table）"""
    w, h = 1000, 560
    pm = QPixmap(w, h)
    pm.fill(QColor(252, 252, 252))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(45, 45, 45), 2))
    p.setFont(_font_title())
    p.drawText(24, 36, "已实现：USART1 文本指令（节选）")

    p.setFont(QFont("Microsoft YaHei UI", 9))
    rows = [
        ("指令关键字", "参数含义（ sscanf 解析 ）", "作用"),
        ("remote_enable", "后续 param 走软复位", "使能远程模式并发 REMOTE 事件"),
        ("remote_disable", "-", "关闭远程 + 软复位"),
        ("remote_event", "6 个 float（手柄轴）", "写入 g_remote_control 速度，供末端跟踪"),
        ("rel_rotate", "joint_id, 角度, …", "关节相对旋转事件"),
        ("auto", "x y z … 位置", "末端目标 → 自动运动（逆解+插值）"),
        ("hard_reset", "-", "硬复位（限位相关流程）"),
        ("soft_reset", "-", "软复位到初始姿态"),
        ("zero", "-", "各关节 Emm_V5_Reset_CurPos_To_Zero"),
    ]
    y = 70
    colw = [140, 320, 480]
    x0 = 32
    for ri, row in enumerate(rows):
        x = x0
        for ci, cell in enumerate(row):
            if ri == 0:
                p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold))
            else:
                p.setFont(QFont("Consolas", 9) if ci == 0 else QFont("Microsoft YaHei UI", 9))
            p.drawText(x + 6, y + 22, cell)
            p.drawRect(x, y, colw[ci], 36)
            x += colw[ci]
        y += 36

    p.setFont(_font_body())
    p.drawText(32, y + 40, "手柄演示：robot/robot_joystick.py 发送 remote_enable 与周期 remote_event。")
    p.end()
    pm.save(str(path))


def render_04_remote_joystick_flow(path: Path) -> None:
    """远程手柄数据流"""
    w, h = 1040, 520
    pm = QPixmap(w, h)
    pm.fill(QColor(252, 252, 252))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(45, 45, 45), 2)
    p.setPen(pen)
    p.setFont(_font_title())
    p.drawText(24, 36, "远程手柄控制数据流（已实现框架）")

    p.setFont(_font_body())

    def box(x: int, y: int, bw: int, bh: int, title: str, sub: list[str]) -> None:
        p.drawRoundedRect(x, y, bw, bh, 8, 8)
        p.drawText(x + 12, y + 26, title)
        ly = y + 48
        for s in sub:
            p.drawText(x + 12, ly, s)
            ly += 20

    box(40, 70, 200, 140, "PC：pygame", ["读取手柄轴", "组包 remote_event"])
    box(280, 70, 120, 100, "USB", ["串口"])
    box(430, 70, 220, 140, "STM32 USART1", ["robot_uart1_handle", "robot_remote_event_handle"])
    box(690, 70, 280, 160, "g_remote_control", [
        "vx, vy, vz（末端 mm/s）",
        "rx, ry（腕部角速度）",
        "ROBOT_REMOTE_MAX_* 限幅",
    ])

    p.setPen(QPen(QColor(0, 100, 180), 3))
    p.drawLine(240, 140, 280, 140)
    p.drawLine(400, 140, 430, 140)
    p.setPen(pen)

    box(200, 260, 720, 220, "robot_pid_remote（remote 模式）", [
        "周期 ROBOT_REMOTE_TIME_RESOLUTION（50ms）：末端位置 += 速度 × Δt",
        "robot_kinematics_cal_T + robot_kinematics_inverse → 目标关节角",
        "robot_pid_one_period：PI 控制角误差 → robot_joint_veloccity_to → Emm_V5_Vel_Control",
        "关节 4/5 另直接速度映射 rx, ry；逆解失败时停电机保护",
    ])

    p.setPen(QPen(QColor(180, 80, 0), 3))
    p.drawLine(830, 210, 560, 260)
    p.setPen(pen)

    p.drawText(40, 500, "与 FDM 上位机 print_host 无关；机械臂走独立 UART 协议。")
    p.end()
    pm.save(str(path))


def main() -> int:
    from PySide6.QtWidgets import QApplication

    if QApplication.instance() is None:
        QApplication(sys.argv)
    out = _out_dir()
    render_01_motor_topology(out / "robot_01_电机与CAN拓扑.png")
    render_02_software_flow(out / "robot_02_固件任务与事件队列.png")
    render_03_uart_command_table(out / "robot_03_UART文本指令表.png")
    render_04_remote_joystick_flow(out / "robot_04_手柄远程控制数据流.png")
    print(f"已写入: {out}")
    for f in sorted(out.glob("robot_*.png")):
        print(f"  - {f.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
