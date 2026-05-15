"""
PrintSegment — 单段 FDM 路径的最小抽象

- x, y, z：末端目标（发给下位机 ``auto``）
- e_mm：从上一段到本段应挤出的丝长（毫米丝），常见切片里记作 E 轴增量

当前固件若未解析 E，上位机可先「算出来 + 记录」，经第二路挤出控制再下发。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PrintSegment:
    x: float
    y: float
    z: float
    e_mm: float = 0.0
