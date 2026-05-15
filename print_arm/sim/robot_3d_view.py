"""
机械臂 3D 可视化 — vedo 实现
"""
import os
import numpy as np
from vedo import Plotter, Plane, Cylinder, Sphere, Line
from kinematics import forward_kinematics

STL_DIR = os.path.join(os.path.dirname(__file__), "../../pra_2/stl")

_COLORS = ['#e74c3c', '#e67e22', '#f1c40f', '#2ecc71', '#3498db', '#9b59b6']

# 关节球半径
_JR = [10, 8, 7, 6, 5, 4, 3]


def _add_arm_actors(plotter, angles):
    """根据关节角度创建机械臂几何体并添加到 plotter"""
    _, T = forward_kinematics(np.array(angles))
    pts = np.array([T[i][:3, 3] for i in range(7)])

    radii = [18, 16, 13, 11, 9, 7]
    actors = []

    # 底座
    actors.append(plotter.add(
        Cylinder(pos=[0, 0, 5], r=45, height=10,
                 c='#666666', res=64).lighting('glossy')
    ))

    # 连杆
    for i in range(6):
        mid = (pts[i] + pts[i+1]) / 2
        v = pts[i+1] - pts[i]
        L = float(np.linalg.norm(v))
        ax = list(v / L) if L > 1e-4 else [0., 0., 1.]
        actors.append(plotter.add(
            Cylinder(pos=list(mid), r=radii[i], height=L,
                     axis=ax, c=_COLORS[i], res=32).lighting('glossy')
        ))

    # 关节球
    for i in range(7):
        actors.append(plotter.add(
            Sphere(list(pts[i]), r=_JR[i],
                   c='#cccccc', res=20).lighting('glossy')
        ))

    return actors


class Robot3DView:
    """六轴机械臂 3D 仿真"""

    def __init__(self):
        self.current_angles = np.zeros(6)
        self.trail_points = []
        self.trail_line = None

        self._has_stl = all(
            os.path.exists(os.path.join(STL_DIR, f"{n}.stl"))
            for n in ['base', 'link1', 'link2', 'link3', 'link4', 'link5', 'link6']
        )

        self.plotter = Plotter(
            bg='#1a1a2e', bg2='#16213e',
            title='6-Axis Robot Arm | drag=rotate  right-drag=zoom  scroll=zoom',
            axes=1, size=(1400, 850),
        )

        # 地面
        self.plotter.add(
            Plane(pos=[0, 0, 0], normal=[0, 0, 1],
                  s=[700, 700]).c('#2c3e50').alpha(0.12))

        # 预创建 arm actors（一次性）
        self._actor_ids = _add_arm_actors(self.plotter, np.zeros(6))

        if not self._has_stl:
            print("[INFO] STL not found — using placeholder geometry.\n"
                  "       Export 7 STL files to pra_2/stl/ for real models.")

    def update_joints(self, angles):
        """更新关节角度 — remove old + rebuild，不调用 render（由调用者控制）"""
        self.current_angles = np.array(angles)
        self.plotter.remove(self._actor_ids)
        self._actor_ids = _add_arm_actors(self.plotter, self.current_angles)

    def add_trail_point(self, xyz):
        self.trail_points.append(xyz)
        if len(self.trail_points) >= 2:
            if self.trail_line:
                self.plotter.remove(self.trail_line)
            self.trail_line = Line(np.array(self.trail_points),
                                   c='#00ffcc', lw=2)
            self.plotter.add(self.trail_line)

    def clear_trail(self):
        if self.trail_line:
            self.plotter.remove(self.trail_line)
        self.trail_points = []
        self.trail_line = None
