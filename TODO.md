# TODO

剩余工作方向：

## 1. 机械臂仿真动画制作 ✅

- [x] Python + vedo 3D 渲染方案（`print_arm/sim/`）
- [x] 运动学核心 `kinematics.py` — DH正解 + 数值逆解(Jacobian伪逆) + 直线/圆弧插补
- [x] 3D 渲染 `robot_3d_view.py` — 深空主题 + 7段彩色机械臂 + 轨迹线
- [x] 操控面板 `control_panel.py` — 三模式（关节空间/笛卡尔空间/路径播放）
- [x] 启动入口 `run_sim.py` — PySide6深色主题 + vedo Qt嵌入
- [ ] SolidWorks 导出 STL 模型到 `pra_2/stl/`（手动，见该目录下 README.md）

## 2. 上位机制作

- [ ] 输入 G 代码，解析并生成对应空间运动轨迹（笛卡尔路径）
- [ ] 实现插补算法（直线插补 / 圆弧插补），在上位机界面上画出对应图形预览
- [ ] 轨迹点经逆运动学解算后通过串口下发至 STM32

### 2.1 Gazebo 仿真中的上位机通信 ✅

- [x] 文本协议设计（与 STM32 固件统一）：`auto` / `zero` / `shape` / `move_j` / `stop` / `pos` / `status`
- [x] arm_controller 节点 — TCP Server (port 9000) + 协议解析 + IK 解算 + JointTrajectory 发布
- [x] arm_cli — Python 交互式 CLI 控制脚本
- [x] arm_host.m — MATLAB 上位机 TCP 通信脚本
- [x] DH ↔ URDF 关节角偏移转换（`_dh_to_urdf` / `_urdf_to_dh`）
- [x] RViz Marker 路径可视化（LINE_STRIP + SPHERE_LIST + 末端 SPHERE）
- [ ] 在 ROS2/Gazebo 环境中实物测试（需要 ROS2 安装）

## 3. 软硬件通讯及连接方式

- [ ] 重新绘制系统架构图（开题阶段架构图的升级版）
- [ ] 说明完整数据链路：
  - 上位机 (Python GUI) → USART 文本协议 → STM32F407
  - STM32F407 → CAN 总线 (Emm V5 协议) → 6× 闭环步进驱动器
  - 驱动器内环 + MCU 外环 PID → 关节电机执行
  - 编码器数据回传路径
- [ ] 明确各层协议格式、命令集、错误处理机制
