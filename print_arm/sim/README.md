# 六轴机械臂仿真系统

机电系统控制课程项目 — 六自由度机械臂 3D 运动学仿真与交互操控。

## 快速启动

```bash
pip3 install --break-system-packages numpy vedo
cd print_arm/sim
python3 run_sim.py
```

## 操作方式

所有控件都在 3D 窗口内（vedo 内置滑块和按钮）：

| 控件 | 位置 | 功能 |
|------|------|------|
| J1~J6 滑块 | 左侧 6 个 | 拖动控制关节角度（±180°） |
| Reset All | 左下按钮 | 复位到零点 |
| XYZ 滑块 | 右侧 3 个 | 设置目标坐标 |
| Move to XYZ | 右侧按钮 | 逆解 + 平滑动画到目标 |
| 底部状态栏 | 左下角 | 实时显示末端坐标 + 关节角 |

鼠标操作：左键旋转、右键缩放、中键平移。

## 文件结构

```
sim/
├── kinematics.py        # 运动学核心（DH 正解 + Jacobian 逆解 + 插补）
├── robot_3d_view.py     # 3D 渲染 + 交互控件
├── run_sim.py           # 启动入口
├── control_panel.py     # PySide6 操控面板（备用，当前未使用）
├── DESIGN.md            # 设计说明书
└── README.md            # 本文件
```

## 技术要点

- 正运动学：标准 DH 参数建模
- 逆运动学：阻尼最小二乘法（Jacobian 伪逆）
- 3D 渲染：vedo，深空主题 + 7 段彩色机械臂
- 交互：vedo 内置 slider/button，无 Qt 依赖
- STL 缺失时自动用圆柱体/平面占位
