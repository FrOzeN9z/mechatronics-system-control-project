"""
运动编排占位：目标是把「切片/G-code」与「机械臂 auto」接成一条流水线。

当前仓库的 ``print_host`` 仍把 G-code 整流发给 Marlin；要实现「臂执行 XYZ」，
需要在本模块（或主窗口）中实现：

1. 解析 G0/G1（或仅打印相关子集）得到末端 (X,Y,Z) 与增量 E
2. 可选：打印机坐标 → 机械臂基座坐标（标定/齐次变换）
3. 按段调用 ``RobotClient.auto_move`` 或与 ``print_host.device_link.RobotArmSerialLink`` 等价逻辑
4. 与同一段的 ``e_mm`` 同步发往挤出板（Marlin 等）

以下接口刻意保持最小，便于后续填充实现。
"""

from __future__ import annotations

from collections.abc import Iterable

from arm_motion.planning.segment import PrintSegment


def segments_from_gcode_lines(lines: Iterable[str]) -> list[PrintSegment]:
    """
    将 G-code 文本行解析为 ``PrintSegment`` 列表。

    **未实现**：解析 G0/G1 的 X/Y/Z/E、单位与坐标系约定需与切片配置一致。
    """
    raise NotImplementedError(
        "G-code → PrintSegment 待实现：接入 marlin 子集解析后在此返回段序列"
    )
