"""
第 3 课：FDM 路径段 + 挤出量（占位）

用法::

  cd D:\\GUNDAM\\print_arm\\arm_motion
  python examples/lesson_03_fdm_segments.py COM5
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

_am_root = Path(__file__).resolve().parents[1]
if str(_am_root) not in sys.path:
    sys.path.insert(0, str(_am_root))

from arm_motion.io.robot_client import RobotClient, SerialConfig
from arm_motion.planning.segment import PrintSegment


def demo_path_with_e() -> list[PrintSegment]:
    p0 = (100.0, 0.0, 200.0)
    p1 = (130.0, 0.0, 200.0)
    p2 = (130.0, 40.0, 200.0)
    k = 0.02

    def dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
        return math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)

    e1 = dist(p0, p1) * k
    e2 = dist(p1, p2) * k
    return [
        PrintSegment(p1[0], p1[1], p1[2], e_mm=e1),
        PrintSegment(p2[0], p2[1], p2[2], e_mm=e2),
    ]


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python lesson_03_fdm_segments.py <COM口>")
        sys.exit(1)

    segments = demo_path_with_e()
    pause_s = 2.0

    with RobotClient(SerialConfig(port=sys.argv[1])) as bot:
        bot.soft_reset()
        time.sleep(1.0)

        for i, seg in enumerate(segments):
            print(
                f"段 {i + 1}: auto ({seg.x}, {seg.y}, {seg.z})  |  "
                f"本段挤出 e_mm={seg.e_mm:.4f} (未下发)"
            )
            bot.auto_move(seg.x, seg.y, seg.z)
            time.sleep(pause_s)

        print(bot.drain_logs(0.3).rstrip())


if __name__ == "__main__":
    main()
