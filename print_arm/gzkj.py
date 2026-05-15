"""
6-DOF Robot Arm — Reachable Workspace Simulation
基于D-H参数的蒙特卡洛工作空间采样
用法: pip install numpy matplotlib  然后 python workspace_sim.py
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# ── D-H 参数 ──────────────────────────────────────────────
# 每行: [a(mm), alpha(rad), d(mm), theta_offset(rad)]
# J3同时有轴向偏移d3和径向偏移a3
DH = np.array([
    [  0,    np.pi/2,  155,  0],   # J1
    [200,    0,          0,  0],   # J2
    [ 40,    np.pi/2,   40,  0],   # J3  ← non-ideal elbow
    [  0,   -np.pi/2,  180,  0],   # J4
    [  0,    np.pi/2,    0,  0],   # J5
    [  0,    0,         110,  0],   # J6
])

# 关节范围 [min, max] 单位: 弧度
JOINT_LIMITS = np.array([
    [-np.pi,     np.pi   ],   # J1 ±180°
    [-np.pi/2,   np.pi/2 ],   # J2 -90°~+90°
    [-np.pi/2,   np.pi/4 ],   # J3 -90°~+45°
    [-np.pi,     np.pi   ],   # J4 ±180° (整圈, 采样用±180)
    [-2*np.pi/3, 2*np.pi/3],  # J5 ±120°
    [-np.pi,     np.pi   ],   # J6 ±180° (整圈, 采样用±180)
])

# ── 正运动学 ──────────────────────────────────────────────
def dh_matrix(a, alpha, d, theta):
    """单个D-H变换矩阵"""
    ct, st = np.cos(theta), np.sin(theta)
    ca, sa = np.cos(alpha), np.sin(alpha)
    return np.array([
        [ct,  -st*ca,  st*sa,  a*ct],
        [st,   ct*ca, -ct*sa,  a*st],
        [ 0,      sa,     ca,     d],
        [ 0,       0,      0,     1],
    ])

def forward_kinematics(thetas):
    """输入6个关节角度(rad), 返回末端位置(x,y,z) mm"""
    T = np.eye(4)
    for i in range(6):
        a, alpha, d, offset = DH[i]
        T = T @ dh_matrix(a, alpha, d, thetas[i] + offset)
    return T[:3, 3]

# ── 蒙特卡洛采样 ──────────────────────────────────────────
N_SAMPLES = 80_000   # 采样点数, 可调大提升密度

rng = np.random.default_rng(42)
points = np.zeros((N_SAMPLES, 3))

for i in range(N_SAMPLES):
    thetas = rng.uniform(JOINT_LIMITS[:, 0], JOINT_LIMITS[:, 1])
    points[i] = forward_kinematics(thetas)

x, y, z = points[:, 0], points[:, 1], points[:, 2]

# ── 统计 ─────────────────────────────────────────────────
r_xy = np.sqrt(x**2 + y**2)
print("=== 工作空间统计 ===")
print(f"最大水平臂展 (R_xy): {r_xy.max():.1f} mm")
print(f"X 范围: [{x.min():.1f}, {x.max():.1f}] mm")
print(f"Y 范围: [{y.min():.1f}, {y.max():.1f}] mm")
print(f"Z 范围: [{z.min():.1f}, {z.max():.1f}] mm")
print(f"采样点数: {N_SAMPLES:,}")

# ── 绘图 ─────────────────────────────────────────────────
fig = plt.figure(figsize=(14, 5))
fig.suptitle("6-DOF Robot Arm — Reachable Workspace", fontsize=13, fontweight='bold')

# --- 3D散点图 ---
ax1 = fig.add_subplot(131, projection='3d')
sc = ax1.scatter(x[::4], y[::4], z[::4],
                 c=z[::4], cmap='plasma', s=0.3, alpha=0.4)
ax1.set_xlabel('X (mm)', fontsize=9)
ax1.set_ylabel('Y (mm)', fontsize=9)
ax1.set_zlabel('Z (mm)', fontsize=9)
ax1.set_title('3D workspace', fontsize=10)
plt.colorbar(sc, ax=ax1, shrink=0.6, label='Z (mm)')

# --- 俯视图 (X-Y平面) ---
ax2 = fig.add_subplot(132)
ax2.scatter(x[::4], y[::4], c='steelblue', s=0.2, alpha=0.3)
ax2.set_xlabel('X (mm)')
ax2.set_ylabel('Y (mm)')
ax2.set_title('Top view (X-Y)', fontsize=10)
ax2.set_aspect('equal')
ax2.axhline(0, color='k', lw=0.5, ls='--')
ax2.axvline(0, color='k', lw=0.5, ls='--')
# 标注最大臂展圆
circle = plt.Circle((0, 0), r_xy.max(), fill=False,
                     color='red', lw=1, ls='--', label=f'Max R={r_xy.max():.0f}mm')
ax2.add_patch(circle)
ax2.legend(fontsize=8)

# --- 侧视图 (X-Z平面) ---
ax3 = fig.add_subplot(133)
ax3.scatter(x[::4], z[::4], c='darkorange', s=0.2, alpha=0.3)
ax3.set_xlabel('X (mm)')
ax3.set_ylabel('Z (mm)')
ax3.set_title('Side view (X-Z)', fontsize=10)
ax3.set_aspect('equal')
ax3.axhline(0, color='k', lw=0.5, ls='--')
ax3.axvline(0, color='k', lw=0.5, ls='--')

plt.tight_layout()
plt.savefig('workspace.png', dpi=150, bbox_inches='tight')
print("\n图像已保存为 workspace.png")
plt.show()