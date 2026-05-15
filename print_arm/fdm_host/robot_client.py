"""兼容：请改用 ``from arm_motion.io.robot_client import ...``。"""
from __future__ import annotations

import sys
from pathlib import Path

_repo = Path(__file__).resolve().parents[1]
_arm_pkg = _repo / "arm_motion"
if str(_arm_pkg) not in sys.path:
    sys.path.insert(0, str(_arm_pkg))

from arm_motion.io.robot_client import (  # noqa: E402
    DEFAULT_BAUDRATE,
    DEFAULT_TIMEOUT_S,
    RobotClient,
    SerialConfig,
    list_serial_ports,
)

__all__ = [
    "DEFAULT_BAUDRATE",
    "DEFAULT_TIMEOUT_S",
    "RobotClient",
    "SerialConfig",
    "list_serial_ports",
]
