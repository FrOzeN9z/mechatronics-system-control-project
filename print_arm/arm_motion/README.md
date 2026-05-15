# arm_motion — 机械臂作为 FDM 运动执行端

本目录是 **Python 侧运动与协议核心库**：与 `../robot` 固件的 USART 文本命令对齐，并为「切片/G-code → 末端轨迹 → `auto x y z`」预留流水线接口。

## 在整体工程中的位置

| 部分 | 职责 |
|------|------|
| `robot/` | STM32：逆解、插补、`auto` 等命令执行 |
| **`arm_motion/`（本库）** | 上位机：路径段抽象、串口客户端、`pipeline` 里接 G-code（待实现） |
| `print_host/` | Qt 宿主：切片器、Marlin 挤出/加热、预览；**运动执行应逐步改为调用本库 + 机械臂串口** |
| `fdm_host/` | 兼容入口：旧路径下的脚本会转发到 `examples/` |

挤出与热端若仍由 **Marlin** 承担，属于第二路串口，由 `print_host` 与机械臂运动在同一打印任务里编排（尚未接好）。

## 布局

```text
arm_motion/
  arm_motion/           # 可导入的包
    planning/           # PrintSegment 等
    io/                 # RobotClient，对齐 robot_cmd.c
    pipeline/           # G-code → 段序列（占位）
  examples/             # 原 fdm_host 课程脚本
  requirements.txt
```

## 环境

```powershell
cd D:\GUNDAM\print_arm\arm_motion
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## 运行示例

```powershell
cd D:\GUNDAM\print_arm\arm_motion
python examples\lesson_01_connect.py COM5
```

## 与 print_host 联用

将目录 `print_arm/arm_motion` 加入 `PYTHONPATH`（`print_host/run_print_host.ps1` 已设置），即可在 GUI 代码中：

`from arm_motion.pipeline import segments_from_gcode_lines`（实现后）或 `from arm_motion.io.robot_client import RobotClient`。
