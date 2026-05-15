"""
第 1 课：找到串口、连上板子、发一条安全命令

运行（在仓库任意位置均可，需能解析包 ``arm_motion``）::

  cd D:\\GUNDAM\\print_arm\\arm_motion
  python examples/lesson_01_connect.py COM5

或把 ``print_arm/arm_motion`` 加入 PYTHONPATH 后：

  python path/to/lesson_01_connect.py COM5
"""

from __future__ import annotations

import sys
from pathlib import Path

_am_root = Path(__file__).resolve().parents[1]
if str(_am_root) not in sys.path:
    sys.path.insert(0, str(_am_root))

from arm_motion.io.robot_client import RobotClient, SerialConfig, list_serial_ports


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python lesson_01_connect.py <COM口>")
        print("本机当前串口列表:", list_serial_ports() or "(未发现)")
        sys.exit(1)

    port = sys.argv[1]
    cfg = SerialConfig(port=port)

    print(f"连接 {cfg.port} @ {cfg.baudrate} …")
    with RobotClient(cfg) as bot:
        print("发送: soft_reset")
        bot.soft_reset()
        log = bot.drain_logs(0.5)
        if log:
            print("--- 下位机打印（若有）---")
            print(log.rstrip())

    print("完成。若没有任何打印也正常：日志走 UART1，取决于固件是否在发。")


if __name__ == "__main__":
    main()
