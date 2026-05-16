#!/usr/bin/env python3
"""
arm_cli — 命令行交互控制工具

通过 TCP 连接到 arm_controller 节点，以交互式终端控制机械臂。
支持预设形状、笛卡尔移动、关节控制、状态查询。

用法:
  ros2 run print_arm_gazebo arm_cli          # 连接本机 :9000
  ros2 run print_arm_gazebo arm_cli 192.168.1.100 9000  # 连接远程
"""

import socket
import sys


class ArmCLI:
    def __init__(self, host='localhost', port=9000):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.settimeout(5)
        self._sock.connect((host, port))
        self._sock.settimeout(None)
        self._buf = b''

    def send(self, cmd):
        self._sock.sendall((cmd.strip() + '\n').encode('ascii'))

    def recv(self):
        """Read one response line (blocking)."""
        while b'\n' not in self._buf:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise ConnectionError('connection closed by server')
            self._buf += chunk
        line, self._buf = self._buf.split(b'\n', 1)
        return line.decode('ascii', errors='replace').strip()

    def close(self):
        self._sock.close()


HELP = """
══════════════════════════════════════════════════════
  六轴机械臂交互控制
══════════════════════════════════════════════════════
  auto X Y Z            — 笛卡尔直线移动 (单位: 米)
  zero                  — 复位到零位构型
  stop                  — 急停

  shape square   cx=0 cy=0 z=0.2 size=0.05
  shape circle   cx=0 cy=0 z=0.2 r=0.03
  shape polygon  cx=0 cy=0 z=0.2 r=0.03 sides=6
  shape rect     cx=0 cy=0 z=0.2 w=0.08 h=0.04

  move_j J1 J2 J3 J4 J5 J6  — 关节空间 (弧度)

  pos                   — 查询当前位姿
  status                — 查询系统状态
  help                  — 本帮助
  quit                  — 退出

  参数可省略，使用默认值。
  例: shape circle r=0.04 z=0.15
══════════════════════════════════════════════════════
"""


def parse_shape_args(args: list[str]) -> str:
    """Convert short keys to space-separated kwargs for the protocol."""
    mapping = {
        'cx': 'cx', 'cy': 'cy', 'z': 'z',
        'size': 'size', 'r': 'r', 'sides': 'sides',
        'w': 'w', 'h': 'h', 'step': 'step',
    }
    out = []
    for a in args:
        if '=' in a:
            k, v = a.split('=', 1)
            k = mapping.get(k, k)
            out.append(k)
            out.append(v)
        else:
            out.append(a)
    return ' '.join(out)


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else 'localhost'
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9000

    print(f'连接 arm_controller {host}:{port} ...')
    try:
        cli = ArmCLI(host, port)
    except Exception as e:
        print(f'连接失败: {e}')
        return 1

    print('已连接。输入 help 查看命令。')
    print()

    try:
        while True:
            raw = input('arm> ').strip()
            if not raw:
                continue

            parts = raw.split()
            cmd = parts[0].lower()

            if cmd == 'quit':
                break
            elif cmd == 'help':
                print(HELP)
                continue
            elif cmd == 'shape' and len(parts) > 1:
                # compact form: shape circle cx=0 z=0.2 r=0.03
                assembled = f'shape {parts[1]} {parse_shape_args(parts[2:])}'
                cli.send(assembled)
            else:
                cli.send(raw)

            # Read responses until next prompt
            try:
                while True:
                    resp = cli.recv()
                    print(f'  {resp}')
                    if resp.startswith('ok ') or resp.startswith('error ') or resp.startswith('pos ') or resp.startswith('status '):
                        break
                    # done messages come asynchronously
                    if resp.startswith('done '):
                        pass  # keep reading
            except KeyboardInterrupt:
                print()
                cli.send('stop')
                try:
                    print(f'  {cli.recv()}')
                except Exception:
                    pass

    except KeyboardInterrupt:
        print()
    except (ConnectionError, OSError) as e:
        print(f'连接断开: {e}')
    finally:
        cli.close()

    print('已退出。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
