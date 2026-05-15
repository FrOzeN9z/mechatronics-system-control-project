"""兼容：请改用 ``from arm_motion.planning.segment import PrintSegment``。"""
from __future__ import annotations

import sys
from pathlib import Path

_repo = Path(__file__).resolve().parents[2]
_arm_pkg = _repo / "arm_motion"
if str(_arm_pkg) not in sys.path:
    sys.path.insert(0, str(_arm_pkg))

from arm_motion.planning.segment import PrintSegment  # noqa: E402

__all__ = ["PrintSegment"]
