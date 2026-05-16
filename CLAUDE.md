# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目背景

**机电系统控制**课程项目。团队：6 名机械工程专业本科生。

六轴机械臂 FDM 3D 打印系统 — 机械臂搭载挤出头，通过空间路径运动实现非平面层打印。

**核心目标**：呈现效果惊艳、技术概念正确，代码清晰易懂，不追求工业级复杂度。

## 用户配置与偏好

- **上位机**：MATLAB，运行在另一台 Windows 电脑上
- **Gazebo 仿真目标**：完整的交互式仿真 — 能跑、能演示打印轨迹、可通过上位机控制
- **控制方式**：交互式 — 仿真启动后，上位机通过 TCP Socket 下发文本协议命令控制机械臂走预设形状或自定义路径
- **通信机制**：仿真和真机用同一套文本协议，上位机只需切换传输层（真机：串口，仿真：TCP Socket）
- **语言**：中文

## 项目结构

```
control of mechnisim/
├── pra_2/                # SolidWorks 3D 模型（零件 + 装配体）
│   └── stl/              #   导出 STL 准备区（见 README.md）
├── print_arm/            # 代码主体
│   ├── sim/              #   ★ 仿真系统（Python + vedo）
│   │   ├── kinematics.py #      运动学核心
│   │   ├── robot_3d_view.py #   3D 渲染
│   │   ├── control_panel.py #   操控面板
│   │   └── run_sim.py    #      启动入口
│   ├── robot/            #   STM32F407 固件 (FreeRTOS + 运动学 + CAN)
│   ├── print_host/       #   PySide6 图形上位机（备用）
│   ├── arm_motion/       #   运动执行库 + 串口客户端
│   ├── fdm_host/         #   串口通信教学示例
│   ├── slicer_profiles/  #   切片工艺配置
│   ├── gzkj.py           #   工作空间蒙特卡洛可视化
│   └── 静态力矩.py        #   关节力矩估算
├── gazebo_sim/           #   ★ Gazebo ROS2 仿真（新增，当前主力）
│   └── src/print_arm_gazebo/
│       ├── print_arm_gazebo/
│       │   ├── kinematics.py    #   DH 运动学库 (FK/IK/插补)
│       │   ├── path_planner.py  #   路径生成器 (方形/圆形/多边形)
│       │   └── arm_controller.py #  主控节点 (待实现)
│       ├── urdf/
│       │   └── print_arm.urdf.xacro  # 6-DOF 机器人模型
│       ├── launch/              #   ROS2 launch 文件
│       ├── config/              #   ros2_control + RViz 配置
│       └── scripts/             #   测试 / 交互控制脚本
├── firmware/             # 其他固件
│   └── 51_examples/      #   51 单片机入门例程
├── matlab/               # MATLAB 文件（上位机）
├── 开题/                 # 开题文档（原理/计算/方案/参考资料）
├── CLAUDE.md
└── TODO.md
```

## 关键技术概念

- **运动学**: DH 参数建模，正运动学（关节角→末端位姿），逆运动学（末端坐标→关节角）
- **传动**: J1/2/3/5 行星减速+同步带，J4/6 谐波减速
- **控制**: 位置外环 PID (STM32) + 速度内环 (驱动器闭环步进)
- **通信**: 上位机 ←USART 文本协议→ STM32 ←CAN 总线→ 6× 驱动器

## 常用命令

```bash
# 仿真系统（★ 当前主力）
cd print_arm/sim

# macOS
pip3 install --break-system-packages vedo PySide6 numpy
python3 run_sim.py

# Windows
pip install vedo PySide6 numpy
python run_sim.py

# 工作空间可视化
cd print_arm
python3 gzkj.py           # 蒙特卡洛采样 + 3D 散点图
python3 静态力矩.py        # 关节力矩估算

# 上位机
cd print_arm/print_host
pip install -r requirements.txt
python -m print_host

# 固件开发: STM32CubeIDE 打开 print_arm/robot/，robot.ioc 为配置入口
```

## 当前工作重点

**正在做**：Gazebo ROS2 仿真（`gazebo_sim/`）— 完整的交互式机械臂仿真环境
- 上位机：MATLAB（另一台 Windows 电脑），通过 TCP Socket + 文本协议控制
- 仿真端：ros2_bridge 节点 — 文本协议解析 → IK 解算 → JointTrajectory → Gazebo
- 通信协议：仿真与真机 STM32 统一文本协议，上位机只需切换传输层

**已完成的项目里程碑**：详见 `TODO.md`。
- ✅ Python + vedo 3D 仿真系统（`print_arm/sim/`），可运行 `python3 run_sim.py` 启动
- ✅ PySide6 上位机（`print_arm/print_host/`），G-code 加载、2D 预览、串口通信
- 待做：SolidWorks 导出 STL → `pra_2/stl/`，替换占位几何体（手动）
- 下一阶段：上位机（MATLAB）制作（TODO 第 2 项）、软硬件通讯架构（TODO 第 3 项）

## 仿真系统实现总结

### 已完成

4 个 Python 模块（`print_arm/sim/`），总约 28 KB：

| 文件 | 核心内容 |
|------|---------|
| `kinematics.py` | DH 正解（6 关节 → 4×4 末端位姿）、数值逆解（Jacobian 伪逆 + 阻尼最小二乘，仅控位置）、直线插补（等距采样）、圆弧插补（Rodrigues 旋转）、关节限位钳位 |
| `robot_3d_view.py` | vedo Plotter（深空渐变背景 + 坐标轴）、7 关节坐标 → 6 根圆柱连杆 + 7 个关节球、每段不同鲜艳颜色 + glossy 材质、原地更新 actor 位姿（`pos/height/axis`）、轨迹线实时绘制（青色 `#00ffcc`）、STL 缺失时自动降级为占位几何体。**不调用 `render()`，由 `run_sim.py` 的 SimulationApp 统一控制渲染** |
| `control_panel.py` | PySide6 QWidget、Tab1「关节空间」：6 个 QSlider（0.1° 精度）+ "复位到零点"、Tab2「笛卡尔空间」：X/Y/Z QDoubleSpinBox + "移动到目标"（逆解 → 插补 → QTimer 逐帧动画）、Tab3「路径播放」：加载 .txt/.gcode 文件 + QListWidget + 播放/暂停 + 速度滑块、底部状态栏实时显示末端坐标 + 6 个关节角 |
| `run_sim.py` | `SimulationApp` 主控制器：创建 Robot3DView → 添加 vedo 内置 6 关节滑块 + 3 笛卡尔坐标滑块 + Reset / Move 按钮 + 状态栏 → `show(interactive=True)`。**渲染原则：`render()` 只在各回调末尾调用一次，禁止在 `__init__` 期间调用；`update_joints` 不调用 render** |

### 开发中的坑

1. **vedo `apply_transform()` 是累积的** — 每次对同一个 mesh 调用会叠加变换，导致机械臂多次更新后飞走。解决方案：每帧先把 mesh 顶点还原到原始值，再应用新变换

2. **DH 参数表不唯一** — Python `gzkj.py` 和 C `robot_kinematics.c` 的 DH 表不同（一个用 Standard DH，一个用 Modified DH），数值无法混用。仿真采用 `gzkj.py` 的参数，正解结果与工作空间可视化一致

3. **逆运动学 3 输入 6 输出** — 只用位置 (x,y,z) 控 6 个关节是欠定问题，不同 seed 会得到不同构型。Jacobian 是 3×6 矩阵，不是方阵，求逆需用伪逆（`solve(J@J.T)`）。代码注释已写明"不控姿态"

4. **关节限位要在迭代中钳位** — 初版只在逆解收敛后检查限位，导致迭代中可能漂出可行域。修复：每次迭代后用 `np.clip(q, limits)` 钳位

5. **PySide6 安装** — macOS + 国内网络直接 `pip install pyside6` 几乎必失败（SSL EOF）。用清华镜像 `-i https://pypi.tuna.tsinghua.edu.cn/simple` 可装；系统 Python 需 `--break-system-packages` 标志

6. **vedo Qt 嵌入** — `Plotter` 需显式传 `qt_widget` 参数给外部 QWidget，不能事后绑定。构造函数签名：`Robot3DView(qt_parent=None)`

7. **macOS 上 `python` vs `python3`** — 此环境的 Python 命令是 `python3`，`python` 不存在。所有文档和脚本用 `python3`

8. **STL 坐标系对齐** — SolidWorks 导出的 STL 原点如果不在关节旋转中心，渲染时各段会错位。需在导出前确认坐标系位置

9. **vedo Qt 嵌入在 macOS 上不可靠** — QVTKRenderWindowInteractor 嵌入 PySide6 窗口显示空白。最终方案：纯 vedo 独立窗口 + vedo 内置 slider/button 做交互，完全避开 Qt-VTK 集成。`Plotter.show(interactive=True)` 打开交互窗口，`add_slider()` / `add_button()` 添加控件

10. **vedo 2026 API 变化** — `add_text()` 已移除 → `Text2D(...)` + `plotter.add()`。颜色必需 6 位 hex。`Cylinder` 有 `axis` 参数直接指定方向，别手写 Rodrigues 旋转

11. **占位模型必须画连接关系的** — 每段圆柱的起点是 pts[i]、终点 pts[i+1]、方向用 `axis=v/|v|`。把部件放在关节原点再 transform 无法表达连接。正确做法：每帧根据 FK 计算 7 个关节世界坐标，在相邻关节之间画圆柱，`_clear()` → 重绘 → `render()`

12. **`render()` 调太早会冻住鼠标交互（macOS 关键 bug）** — `show(interactive=True)` 之前调用 `render()` 会导致 vedo 窗口显示后无法拖动画面、无法拖动滑块。原因：VTK Cocoa 后端在窗口映射前 `Render()` 会产生一个不处理事件的 stale render window。
    **规则**：
    - `__init__` 期间绝对不调 `render()`，包括间接调用（如 `_update_status()` 里调了 `render()`）
    - `update_joints()` 不调 `render()`，由调用者（SimulationApp 回调）末尾统一调一次
    - `_update_status()` 只改 text 属性，不调 `render()`
    - 每个回调末尾调一次 `self.plt.render()`，避免重复渲染
    - 用 `self._active` 标志防止 `add_slider` 初始化时误触回调 → render

13. **`_active` 初始化守卫** — `SimulationApp.__init__` 中 `_active=False` → 添加控件 → `_active=True`。`_on_joint` 回调开头检查 `if not self._active: return`，防止 vedo 在 `add_slider(value=0)` 时触发回调导致 `__init__` 期间调 `render()`

14. **PySide6 QTimer 在 vedo macOS Cocoa 后端无效** — vedo 在 macOS 使用 VTK Cocoa 原生窗口（非 Qt），PySide6 的 `QTimer/QApplication` 与 vedo 事件循环不在同一上下文，timer 永远不会触发。
    **解决方案**：回调计数器 `_callback_count` — 跳过前 50 次 `_on_joint` 回调（show 初始化风暴），第 50 次时做一次初始渲染，之后正常处理。计数器方案不依赖任何 GUI 框架，**同时兼容 macOS (Cocoa) 和 Windows (Qt)**。

## 跨平台兼容性

- **macOS**: vedo → VTK Cocoa 后端。Python 命令 `python3`。安装需 `--break-system-packages`
- **Windows**: vedo → Qt 后端（PySide6）。Python 命令 `python`。安装 `pip install vedo PySide6 numpy`
- 代码中不直接使用 Qt（run_sim.py 已移除 PySide6 依赖），统一走 vedo 抽象层
- Windows 仍需安装 PySide6（vedo Qt 后端依赖），但代码不 import 它
- `os.path.join` 处理路径分隔符，STL 加载兼容两者
