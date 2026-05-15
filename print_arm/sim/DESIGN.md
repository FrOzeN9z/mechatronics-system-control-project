# 机械臂仿真系统 — 设计说明书

## 概述

六轴机械臂运动学仿真 + 3D 可视化 + 交互操控。Python + numpy + vedo + PySide6。

## 文件结构

```
print_arm/sim/
├── kinematics.py          # 运动学核心（正解 / 逆解 / 插补）
├── robot_3d_view.py       # vedo 3D 渲染，嵌入 PySide6
├── control_panel.py       # 操控面板（滑块 / xyz输入 / 路径播放）
└── run_sim.py             # 启动入口
```

## 依赖

```
numpy
vedo
PySide6
pySerial (已有)
```

## 模块设计

### kinematics.py — 运动学核心

无 GUI 依赖，纯 numpy 计算。

- `forward_kinematics(joints)` — DH 正解，关节角(rad) → 末端 4×4 矩阵
- `inverse_kinematics(x, y, z)` — 逆解，末端坐标 → 6×关节角，翻译自 `robot_kinematics.c`
- `interpolate_linear(p1, p2, step=1.0)` — 两点间直线插补

### robot_3d_view.py — 3D 渲染

- 加载 `pra_2/stl/` 下 7 个 STL：base + link1~6
- 用 DH 正解计算每帧变换矩阵，`vedo.Mesh.apply_transform()` 更新位姿
- 嵌入 PySide6 的 QWidget（vedo 原生支持 `qt_widget=True`）
- 轨迹线实时绘制

### control_panel.py — 操控面板

三个 Tab：
1. **关节空间** — 6 个 QSlider + 角度标签 + 复位按钮
2. **笛卡尔空间** — x/y/z 输入框 + 逆解按钮 + 插补动画
3. **路径播放** — 加载文件 + 路径列表 + 播放/暂停

底部状态栏：当前末端坐标 + 6 关节角实时数值。

### run_sim.py — 启动入口

创建 QApplication，组装 3D 视图 + 操控面板进 QSplitter，启动事件循环。

## 数据流

```
滑块拖动 → 6个角度 → forward_kinematics → 更新 3D 视图
输入xyz  → inverse   → interpolate       → 逐帧动画
文件加载 → 解析路径  → 逐点逆解+插补     → 播放
```

## STL 导出（需手动在 SolidWorks 中完成一次）

在 `pra_2/stl/` 下产生：
base.stl, link1.stl ~ link6.stl
每个零件一个独立 STL，相对于各自关节坐标系导出。
