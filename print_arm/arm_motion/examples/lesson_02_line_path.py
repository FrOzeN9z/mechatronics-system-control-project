"""
第 2 课：把「一条折线路径」变成多条 auto 命令

用法::

  cd D:\\GUNDAM\\print_arm\\arm_motion
  python examples/lesson_02_line_path.py COM5
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

_am_root = Path(__file__).resolve().parents[1]
if str(_am_root) not in sys.path:
    sys.path.insert(0, str(_am_root))

from arm_motion.io.robot_client import RobotClient, SerialConfig


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python lesson_02_line_path.py <COM口>")
        sys.exit(1)

    waypoints = [
        (100.0, 0.0, 200.0),
        (150.0, 50.0, 200.0),
        (100.0, 0.0, 250.0),
    ]

    pause_s = 2.0

    with RobotClient(SerialConfig(port=sys.argv[1])) as bot:
        bot.soft_reset()
        time.sleep(1.0)

        for i, (x, y, z) in enumerate(waypoints):
            print(f"点 {i + 1}/{len(waypoints)}: auto {x} {y} {z}")
            bot.auto_move(x, y, z)
            time.sleep(pause_s)

        print("结束。日志:")
        print(bot.drain_logs(0.3).rstrip())


if __name__ == "__main__":
    main()
