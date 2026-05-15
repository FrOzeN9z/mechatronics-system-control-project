"""
机械臂串口客户端（对齐下位机 USART1）

固件侧常见约定：
  - 波特率 115200
  - 收到换行符 ``\\n`` 认为一行命令结束
  - 解析入口与 ``robot_cmd.c`` 中命令表一致

上位机每条命令必须以 ``\\n`` 结尾；不要依赖 ``\\r\\n``。

常用命令：
  ``soft_reset`` — 软件复位
  ``auto x y z`` — 末端目标位置（单位与下位机运动学一致，一般为 mm）
  ``zero`` — 把各关节当前位置记为零（谨慎使用）
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import serial
import serial.tools.list_ports

DEFAULT_BAUDRATE = 115200
DEFAULT_TIMEOUT_S = 2.0


def list_serial_ports() -> list[str]:
    """列出本机可用串口名，例如 ``COM3``（Windows）。"""
    return [p.device for p in serial.tools.list_ports.comports()]


@dataclass
class SerialConfig:
    port: str
    baudrate: int = DEFAULT_BAUDRATE
    timeout_s: float = DEFAULT_TIMEOUT_S


class RobotClient:
    """
    阻塞式串口发送。下位机主要通过 UART printf 回日志，不保证每条命令有单行应答，
    以「发送成功」为主；调试时可 ``read_all_pending`` / ``drain_logs``。
    """

    def __init__(self, cfg: SerialConfig):
        self._ser = serial.Serial(
            port=cfg.port,
            baudrate=cfg.baudrate,
            timeout=cfg.timeout_s,
        )

    def close(self) -> None:
        self._ser.close()

    def __enter__(self) -> RobotClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def send_line(self, line: str) -> None:
        """发送一行文本命令：去空白、去 ``\\r``，强制 ``\\n`` 结尾。"""
        s = line.strip().replace("\r", "")
        if not s.endswith("\n"):
            s = s + "\n"
        self._ser.write(s.encode("ascii", errors="replace"))

    def read_all_pending(self) -> str:
        """读出缓冲区里目前已到达的文本（用于看 log）。"""
        n = self._ser.in_waiting
        if n <= 0:
            return ""
        return self._ser.read(n).decode("utf-8", errors="replace")

    def soft_reset(self) -> None:
        self.send_line("soft_reset")

    def hard_reset(self) -> None:
        self.send_line("hard_reset")

    def zero(self) -> None:
        self.send_line("zero")

    def auto_move(self, x: float, y: float, z: float) -> None:
        """末端移动到 (x,y,z)，对应命令 ``auto``。"""
        self.send_line(f"auto {x} {y} {z}")

    def rel_rotate(self, joint_id: int, degrees: float) -> None:
        self.send_line(f"rel_rotate {joint_id} {degrees}")

    def drain_logs(self, duration_s: float = 0.2) -> str:
        """短暂等待并收集下位机打印（调试）。"""
        time.sleep(duration_s)
        return self.read_all_pending()
