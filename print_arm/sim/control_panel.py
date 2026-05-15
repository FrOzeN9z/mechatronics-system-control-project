"""
机械臂操控面板 — PySide6 Widget

提供三个 Tab 页：
  1. 关节空间 — 六个滑块手动控制每个关节角度
  2. 笛卡尔空间 — 输入 XYZ 目标坐标，自动逆解并动画运动
  3. 路径播放 — 从文件加载路径点，逐点播放

底部状态栏实时显示末端位置和各关节角度。
"""

import numpy as np
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QSlider, QLabel, QDoubleSpinBox, QPushButton,
    QGroupBox, QFileDialog, QListWidget,
)
from PySide6.QtCore import Qt, QTimer
from kinematics import (
    forward_kinematics, inverse_kinematics,
    interpolate_linear, JOINT_LIMITS, end_effector_xyz,
)


class ControlPanel(QWidget):
    """仿真操控面板 —— 主控件，需传入 Robot3DView 实例"""

    def __init__(self, robot_view):
        super().__init__()
        self.robot = robot_view
        self.current_angles = np.zeros(6)
        self.path_points = []
        self.play_index = 0
        self._path_mode = 'cartesian'

        # 路径播放定时器
        self.play_timer = QTimer()
        self.play_timer.timeout.connect(self._play_step)
        self.play_speed = 100  # 每步间隔（ms）

        self._build_ui()
        self._update_status()

    # ──────────────── UI 构建 ────────────────

    def _build_ui(self):
        """组装整体界面：三个 Tab + 底部状态栏"""
        layout = QVBoxLayout(self)

        tabs = QTabWidget()
        tabs.addTab(self._joint_tab(), "关节空间")
        tabs.addTab(self._cartesian_tab(), "笛卡尔空间")
        tabs.addTab(self._path_tab(), "路径播放")
        layout.addWidget(tabs)

        # 底部状态栏
        self.status_label = QLabel()
        self.status_label.setStyleSheet(
            "padding: 6px; background: #16213e; color: #aaa; font-size: 13px;"
        )
        layout.addWidget(self.status_label)

    # ── Tab 1: 关节空间 ────────────────────────────────

    def _joint_tab(self):
        """
        关节空间操控 Tab

        六个水平滑块（范围 ±1800，精度 0.1°），
        每个滑块右侧显示当前角度值（°），
        底部"复位到零点"按钮一键归零。
        """
        w = QWidget()
        layout = QVBoxLayout(w)

        self.sliders = []
        # 六个关节的名称
        labels = [
            'J1 底座旋转', 'J2 大臂', 'J3 肘部',
            'J4 小臂', 'J5 腕部', 'J6 末端',
        ]

        for i in range(6):
            gb = QGroupBox(labels[i])
            hl = QHBoxLayout(gb)

            s = QSlider(Qt.Horizontal)
            s.setRange(-1800, 1800)   # 0.1° 精度
            s.setValue(0)
            s.valueChanged.connect(lambda v, idx=i: self._on_slider(idx, v))
            self.sliders.append(s)

            val = QLabel("0.0°")
            val.setFixedWidth(55)
            val.setStyleSheet("color: #ccc;")
            # 实时更新数值显示
            s.valueChanged.connect(
                lambda v, lbl=val: lbl.setText(f"{v / 10:.1f}°")
            )

            hl.addWidget(s)
            hl.addWidget(val)
            layout.addWidget(gb)

        btn = QPushButton("复位到零点")
        btn.clicked.connect(self._reset_all)
        layout.addWidget(btn)
        layout.addStretch()
        return w

    def _on_slider(self, idx, value):
        """滑块拖动 → 更新关节角 → 刷新 3D 视图与状态栏"""
        self.current_angles[idx] = np.radians(value / 10.0)
        self.robot.update_joints(self.current_angles)
        self._update_status()

    def _reset_all(self):
        """所有关节归零，清除轨迹"""
        self.current_angles = np.zeros(6)
        for s in self.sliders:
            s.blockSignals(True)
            s.setValue(0)
            s.blockSignals(False)
        self.robot.update_joints(self.current_angles)
        self.robot.clear_trail()
        self._update_status()

    # ── Tab 2: 笛卡尔空间 ──────────────────────────────

    def _cartesian_tab(self):
        """
        笛卡尔空间操控 Tab

        X / Y / Z 三个 QDoubleSpinBox（范围 ±500 mm），
        点击"▶ 移动到目标"执行逆运动学求解 + 直线插补动画。
        """
        w = QWidget()
        layout = QVBoxLayout(w)

        gb = QGroupBox("末端目标坐标 (mm)")
        fl = QVBoxLayout(gb)

        self.xyz_inputs = []
        for axis in ['X', 'Y', 'Z']:
            hl = QHBoxLayout()
            hl.addWidget(QLabel(f"{axis}:"))
            sb = QDoubleSpinBox()
            sb.setRange(-500, 500)
            sb.setDecimals(1)
            sb.setValue(0.0)
            sb.setSuffix(" mm")
            hl.addWidget(sb)
            fl.addLayout(hl)
            self.xyz_inputs.append(sb)
        layout.addWidget(gb)

        btn = QPushButton("▶ 移动到目标")
        btn.setStyleSheet(
            "background: #2ecc71; color: white; padding: 10px; "
            "font-size: 14px; border-radius: 5px;"
        )
        btn.clicked.connect(self._move_to_target)
        layout.addWidget(btn)

        self.inv_status = QLabel("")
        self.inv_status.setStyleSheet("padding: 4px;")
        layout.addWidget(self.inv_status)
        layout.addStretch()
        return w

    def _move_to_target(self):
        """
        逆运动学求解 + 直线插补动画

        从三个 QDoubleSpinBox 读取目标坐标，调用 inverse_kinematics，
        成功后生成插补路径并用定时器逐帧驱动。
        """
        target = np.array([sb.value() for sb in self.xyz_inputs])
        result = inverse_kinematics(target, seed=self.current_angles)

        if result is None:
            self.inv_status.setText("✗ 逆解失败 — 目标不可达或超出关节限位")
            self.inv_status.setStyleSheet("color: #e74c3c; padding: 4px;")
            return

        self.inv_status.setText(
            f"✓ 逆解成功: {np.round(np.degrees(result), 1)}°"
        )
        self.inv_status.setStyleSheet("color: #2ecc71; padding: 4px;")

        # 生成直线插补路径，step=2.0mm 间距
        current_xyz = end_effector_xyz(self.current_angles)
        path = interpolate_linear(current_xyz, target, step=2.0)
        self.path_points = path
        self.play_index = 0
        self._path_mode = 'cartesian'
        self.play_timer.start(self.play_speed)

    # ── Tab 3: 路径播放 ────────────────────────────────

    def _path_tab(self):
        """
        路径播放 Tab

        - "加载路径文件" 支持 .txt / .gcode 格式（每行 x y z）
        - QListWidget 展示加载的点
        - 播放 / 暂停按钮控制逐点驱动
        - 速度滑块调节每步间隔（10–500 ms）
        """
        w = QWidget()
        layout = QVBoxLayout(w)

        btn_load = QPushButton("📂 加载路径文件")
        btn_load.clicked.connect(self._load_path)
        layout.addWidget(btn_load)

        self.path_list = QListWidget()
        self.path_list.setStyleSheet(
            "background: #16213e; color: #ccc; border: 1px solid #444;"
        )
        layout.addWidget(self.path_list)

        pb = QHBoxLayout()
        self.btn_play = QPushButton("▶ 播放")
        self.btn_play.clicked.connect(self._start_playback)
        pb.addWidget(self.btn_play)

        self.btn_pause = QPushButton("⏸ 暂停")
        self.btn_pause.clicked.connect(self._pause_playback)
        pb.addWidget(self.btn_pause)
        layout.addLayout(pb)

        pb2 = QHBoxLayout()
        pb2.addWidget(QLabel("速度:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(10, 500)
        self.speed_slider.setValue(100)
        self.speed_slider.valueChanged.connect(
            lambda v: setattr(self, 'play_speed', v)
        )
        pb2.addWidget(self.speed_slider)
        layout.addLayout(pb2)
        layout.addStretch()
        return w

    def _load_path(self):
        """
        打开文件对话框加载路径点

        支持 .txt / .gcode / .nc 格式，忽略空行和注释行。
        每行前三个数值作为 (x, y, z) 坐标。
        """
        path, _ = QFileDialog.getOpenFileName(
            self, "加载路径文件", "",
            "路径文件 (*.txt *.gcode *.nc);;所有文件 (*)",
        )
        if not path:
            return

        xyz_list = []
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith(';') or line.startswith('%'):
                    continue
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        xyz_list.append(tuple(map(float, parts[:3])))
                    except ValueError:
                        continue

        self.path_points = xyz_list
        self.path_list.clear()
        for i, pt in enumerate(xyz_list):
            self.path_list.addItem(
                f"{i}: ({pt[0]:.1f}, {pt[1]:.1f}, {pt[2]:.1f})"
            )

    def _start_playback(self):
        """从路径起点开始播放"""
        if not self.path_points:
            return
        self.play_index = 0
        self._path_mode = 'cartesian'
        self.play_timer.start(self.play_speed)

    def _pause_playback(self):
        """暂停播放"""
        self.play_timer.stop()

    def _play_step(self):
        """
        定时器驱动的单步播放

        对当前路径点执行逆运动学求解 → 更新关节角 → 刷新 3D 视图与滑块。
        播放完毕自动停止定时器。
        """
        if self.play_index >= len(self.path_points):
            self.play_timer.stop()
            return

        pt = self.path_points[self.play_index]
        result = inverse_kinematics(pt, seed=self.current_angles)
        if result is not None:
            self.current_angles = result
            self.robot.update_joints(result)
            # 同步六个滑块位置
            for i in range(6):
                deg = int(np.degrees(result[i]) * 10)
                self.sliders[i].blockSignals(True)
                self.sliders[i].setValue(np.clip(deg, -1800, 1800))
                self.sliders[i].blockSignals(False)
            self.robot.add_trail_point(pt)

        self.play_index += 1
        self._update_status()

    # ──────────────── 状态更新 ────────────────

    def _update_status(self):
        """更新底部状态栏：末端坐标 + 六个关节角度"""
        xyz = end_effector_xyz(self.current_angles)
        angles_deg = np.degrees(self.current_angles)
        self.status_label.setText(
            f"末端: ({xyz[0]:.1f}, {xyz[1]:.1f}, {xyz[2]:.1f}) mm  |  "
            f"关节: [{angles_deg[0]:.1f}°, {angles_deg[1]:.1f}°, "
            f"{angles_deg[2]:.1f}°, {angles_deg[3]:.1f}°, "
            f"{angles_deg[4]:.1f}°, {angles_deg[5]:.1f}°]"
        )
