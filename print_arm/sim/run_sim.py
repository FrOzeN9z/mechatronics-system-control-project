"""
六轴机械臂仿真系统 — vedo 独立窗口
用法: python3 run_sim.py
"""
import numpy as np
from vedo import Text2D
from robot_3d_view import Robot3DView
from kinematics import inverse_kinematics, end_effector_xyz, interpolate_linear


class SimulationApp:
    """仿真主控制器"""

    def __init__(self):
        self._active = False       # __init__ 期间拦截所有回调
        self._callback_count = 0   # 跳过 show() 初始化风暴
        self.view = Robot3DView()
        self.plt = self.view.plotter
        self._joint_sliders = []
        self._xyz_sliders = []
        self._add_controls()
        self._active = True

    def _add_controls(self):
        """添加 vedo slider / button / text"""

        # ---- 关节滑块 ----
        labels = ['J1 Base', 'J2 Shoulder', 'J3 Elbow',
                  'J4 Wrist1', 'J5 Wrist2', 'J6 Wrist3']
        for i, label in enumerate(labels):
            s = self.plt.add_slider(
                self._on_joint,
                xmin=-180, xmax=180, value=0,
                title=label,
                pos=[(0.02, 0.90 - i * 0.12), (0.22, 0.90 - i * 0.12)],
                title_size=0.75, c='#3498db', show_value=True,
            )
            s.idx = i
            self._joint_sliders.append(s)

        # ---- 复位 ----
        self.plt.add_button(
            self._reset,
            pos=(0.02, 0.10),
            states=["Reset Zero"],
            c=['#2c3e50'], bc=['#3498db'], size=20,
        )

        # ---- 笛卡尔控制 ----
        self.plt.add(Text2D("Cartesian Target", pos='top-right',
                            s=0.8, c='#3498db'))

        xyz_cfg = [('X mm', -300, 400, 200), ('Y mm', -300, 300, 0),
                   ('Z mm', -300, 400, 200)]
        for i, (label, lo, hi, val) in enumerate(xyz_cfg):
            s = self.plt.add_slider(
                lambda w, e, idx=i: None,
                xmin=lo, xmax=hi, value=val,
                title=label,
                pos=[(0.75, 0.84 - i * 0.12), (0.95, 0.84 - i * 0.12)],
                title_size=0.75, c='#2ecc71', show_value=True,
            )
            self._xyz_sliders.append(s)

        self.plt.add_button(
            self._move_to,
            pos=(0.75, 0.42),
            states=["Move to XYZ"],
            c=['#2ecc71'], bc=['#27ae60'], size=20,
        )

        # ---- 状态栏 ----
        self._status = Text2D("", pos='bottom-left', s=0.65, c='#aaaaaa',
                              font='Courier', bg='#0d1117', alpha=0.85)
        self.plt.add(self._status)

    # ── 回调 (vedo 签名: fn(widget, event_name)) ──────────

    def _on_joint(self, widget, event):
        """关节滑块回调 — widget.value 是当前数值"""
        if not self._active:
            return
        idx = widget.idx
        val = float(widget.value)
        self.view.current_angles[idx] = np.radians(val)
        self._callback_count += 1
        # 跳过 show() 初始化风暴（~30 次回调），避免过早 render 冻住 macOS VTK
        if self._callback_count <= 50:
            if self._callback_count == 50:
                self.view.update_joints(self.view.current_angles)
                self._update_status()
                self.plt.render()
            return
        self.view.update_joints(self.view.current_angles)
        self._update_status()
        self.plt.render()

    def _reset(self, btn):
        self.view.current_angles = np.zeros(6)
        for s in self._joint_sliders:
            s.value = 0.0
        self.view.update_joints(np.zeros(6))
        self.view.clear_trail()
        self._update_status()
        self.plt.render()

    def _move_to(self, btn):
        target = np.array([float(s.value) for s in self._xyz_sliders])
        r = inverse_kinematics(target, seed=self.view.current_angles)
        if r is None:
            self._status.text = "IK FAILED — target unreachable"
            self.plt.render()
            return
        start = end_effector_xyz(self.view.current_angles)
        for pt in interpolate_linear(start, target, step=3.0):
            r = inverse_kinematics(pt, seed=self.view.current_angles)
            if r is not None:
                self.view.current_angles = r
                self.view.update_joints(r)
                self.view.add_trail_point(pt)
                for i in range(6):
                    self._joint_sliders[i].value = np.degrees(r[i])
                self.plt.render()
        self._update_status()
        self.plt.render()

    def _update_status(self):
        xyz = end_effector_xyz(self.view.current_angles)
        deg = np.degrees(self.view.current_angles)
        self._status.text = (
            f"End: ({xyz[0]:6.1f}, {xyz[1]:6.1f}, {xyz[2]:6.1f}) mm  |  "
            f"J: [{deg[0]:5.1f} {deg[1]:5.1f} {deg[2]:5.1f} "
            f"{deg[3]:5.1f} {deg[4]:5.1f} {deg[5]:5.1f}] deg")

    def run(self):
        self.plt.show(interactive=True)


if __name__ == "__main__":
    SimulationApp().run()
