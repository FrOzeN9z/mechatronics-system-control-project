"""
六轴机械臂运动学核心
纯 numpy 实现，无 GUI 依赖

DH 参数建模 + 正运动学 + 数值逆运动学 (Jacobian 伪逆)
+ 直线/圆弧插补
"""
import numpy as np

# DH 参数: [a(mm), alpha(rad), d(mm), theta_offset(rad)]
DH = np.array([
    [  0,    np.pi/2,  155,  0],   # J1 — 底座旋转
    [200,    0,          0,  0],   # J2 — 大臂
    [ 40,    np.pi/2,   40,  0],   # J3 — 肘部
    [  0,   -np.pi/2,  180,  0],   # J4 — 小臂旋转
    [  0,    np.pi/2,    0,  0],   # J5 — 腕部俯仰
    [  0,    0,         110,  0],   # J6 — 末端旋转
])

# 关节限位 [min, max] (rad)
JOINT_LIMITS = np.array([
    [-np.pi,     np.pi   ],   # J1 ±180°
    [-np.pi/2,   np.pi/2 ],   # J2 -90°~+90°
    [-np.pi/2,   np.pi/4 ],   # J3 -90°~+45°
    [-np.pi,     np.pi   ],   # J4 ±180°
    [-2*np.pi/3, 2*np.pi/3],  # J5 ±120°
    [-np.pi,     np.pi   ],   # J6 ±180°
])


def dh_transform(a, alpha, d, theta):
    """单个 DH 变换矩阵 (4×4)"""
    ct, st = np.cos(theta), np.sin(theta)
    ca, sa = np.cos(alpha), np.sin(alpha)
    return np.array([
        [ct, -st * ca,  st * sa, a * ct],
        [st,  ct * ca, -ct * sa, a * st],
        [ 0,       sa,       ca,      d],
        [ 0,        0,        0,      1],
    ])


def forward_kinematics(joint_angles):
    """
    正运动学：6 个关节角度 → 末端 4×4 位姿矩阵

    参数:
        joint_angles: [θ1..θ6] in radians
    返回:
        T_0_6: 末端 4×4 齐次变换矩阵 (基座 → 末端)
        transforms: 7 个累积变换列表 [T_0_0=I, T_0_1, ..., T_0_6]
    """
    T = np.eye(4)
    transforms = [np.eye(4)]  # base 不动
    for i in range(6):
        a, alpha, d, offset = DH[i]
        T = T @ dh_transform(a, alpha, d, joint_angles[i] + offset)
        transforms.append(T.copy())
    return T, transforms


def end_effector_xyz(joint_angles):
    """末端坐标 (x, y, z) mm"""
    T, _ = forward_kinematics(joint_angles)
    return T[:3, 3].copy()


def compute_jacobian(q, delta=1e-5):
    """
    数值雅可比矩阵 (前向差分)

    参数:
        q: 6 个关节角度 (rad)
        delta: 微小扰动
    返回:
        J: 3×6 矩阵，列 i 为 ∂p/∂θi
    """
    p0 = end_effector_xyz(q)
    J = np.zeros((3, 6))
    for i in range(6):
        dq = q.copy()
        dq[i] += delta
        p1 = end_effector_xyz(dq)
        J[:, i] = (p1 - p0) / delta
    return J


def inverse_kinematics(target_xyz, seed=None, max_iter=200, tol=1e-3):
    """
    逆运动学：末端坐标 → 6 个关节角度

    使用阻尼最小二乘法 (Damped Least Squares) 迭代求解。
    Δq = J^T (J J^T + λI)^(-1) Δp

    注意：仅控制末端位置 (x, y, z)，不控制姿态。不同 seed 可能
    得到不同的关节构型，末端朝向不固定。

    参数:
        target_xyz: [x, y, z] mm，目标坐标
        seed: 初始猜测角度 (6,)，默认零点
        max_iter: 最大迭代次数
        tol: 收敛容差 (mm)
    返回:
        joint_angles (6,) 或 None (不可达)
    """
    if seed is None:
        seed = np.zeros(6)
    q = np.array(seed, dtype=float)
    target = np.array(target_xyz, dtype=float)
    damping = 0.5

    for _ in range(max_iter):
        T, _ = forward_kinematics(q)
        current = T[:3, 3]
        error = target - current

        if np.linalg.norm(error) < tol:
            # 最终检查关节限位
            if np.any(q < JOINT_LIMITS[:, 0]) or np.any(q > JOINT_LIMITS[:, 1]):
                return None
            return q

        J = compute_jacobian(q)
        # 阻尼最小二乘: Δq = J^T (J J^T + λI)^(-1) Δp
        JJT = J @ J.T + damping * np.eye(3)
        try:
            delta_q = J.T @ np.linalg.solve(JJT, error)
        except np.linalg.LinAlgError:
            return None

        q += delta_q * 0.3  # 步长衰减，避免震荡
        # 每次迭代后钳位到关节限位内
        q = np.clip(q, JOINT_LIMITS[:, 0], JOINT_LIMITS[:, 1])

    return None


def interpolate_linear(p1, p2, step=1.0):
    """
    三维直线插补

    参数:
        p1, p2: (x, y, z) mm，起点和终点
        step: 采样步长 (mm)
    返回:
        路径点列表 [(x, y, z), ...]
    """
    p1 = np.array(p1, dtype=float)
    p2 = np.array(p2, dtype=float)
    dist = np.linalg.norm(p2 - p1)
    if dist < 1e-6:
        return [tuple(p1), tuple(p2)]
    n = max(2, int(np.ceil(dist / step)) + 1)
    t = np.linspace(0, 1, n)
    return [(p1[0] + ti * (p2[0] - p1[0]),
             p1[1] + ti * (p2[1] - p1[1]),
             p1[2] + ti * (p2[2] - p1[2])) for ti in t]


def rotation_matrix(axis, angle):
    """Rodrigues 旋转公式"""
    axis = np.array(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    K = np.array([
        [0, -axis[2], axis[1]],
        [axis[2], 0, -axis[0]],
        [-axis[1], axis[0], 0]
    ])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * (K @ K)


def interpolate_arc(p1, p2, center, normal, step=1.0):
    """
    三维圆弧插补

    参数:
        p1: 起点 (x, y, z) mm
        p2: 终点 (x, y, z) mm
        center: 圆心 (x, y, z) mm
        normal: 圆弧平面法向量 (右手定则，normal 指向为逆时针)
        step: 采样步长 (mm)
    返回:
        路径点列表 [(x, y, z), ...]
    """
    p1 = np.array(p1, dtype=float)
    p2 = np.array(p2, dtype=float)
    center = np.array(center, dtype=float)
    n = np.array(normal, dtype=float)
    n = n / np.linalg.norm(n)

    r1 = p1 - center
    r2 = p2 - center
    radius = np.linalg.norm(r1)

    # 计算弧角
    cos_angle = np.dot(r1, r2) / radius**2
    cos_angle = np.clip(cos_angle, -1, 1)
    angle = np.arccos(cos_angle)

    # 确定旋转方向
    cross = np.cross(r1, r2)
    if np.dot(cross, n) < 0:
        angle = 2 * np.pi - angle

    arc_len = radius * angle
    n_pts = max(2, int(np.ceil(arc_len / step)) + 1)
    angles = np.linspace(0, angle, n_pts)

    points = []
    for a in angles:
        rot = rotation_matrix(n, a)
        pt = center + rot @ r1
        points.append(tuple(pt))
    return points


# ── 自测（直接运行此文件时执行）────────────────────────────
if __name__ == "__main__":
    print("=== 运动学自测 ===\n")

    # 1. 零位测试
    xyz0 = end_effector_xyz([0, 0, 0, 0, 0, 0])
    print(f"零位末端坐标: ({xyz0[0]:.1f}, {xyz0[1]:.1f}, {xyz0[2]:.1f}) mm")

    # 2. 正运动学随机测试
    print("\n正运动学随机采样:")
    rng = np.random.default_rng(0)
    for i in range(5):
        angles = rng.uniform(-0.5, 0.5, 6)
        xyz = end_effector_xyz(angles)
        print(f"  angles={np.round(angles, 2)} → xyz=({xyz[0]:.1f}, {xyz[1]:.1f}, {xyz[2]:.1f})")

    # 3. 逆运动学往返测试
    print("\n逆运动学往返测试:")
    for i in range(5):
        angles_in = rng.uniform(-0.3, 0.3, 6)
        xyz = end_effector_xyz(angles_in)
        angles_out = inverse_kinematics(xyz, seed=angles_in)
        if angles_out is not None:
            xyz2 = end_effector_xyz(angles_out)
            err = np.linalg.norm(xyz2 - xyz)
            status = "✓" if err < 1.0 else "✗"
            print(f"  {status} 逆解误差: {err:.4f} mm  (目标: {np.round(xyz, 1)})")
        else:
            print(f"  ✗ 逆解失败")

    # 4. 插补测试
    print("\n插补测试:")
    pts = interpolate_linear((0, 0, 0), (100, 0, 0), step=20)
    print(f"  直线插补 (0,0,0) → (100,0,0), step=20: {len(pts)} 个点")
    print(f"  首点: {pts[0]}, 末点: {pts[-1]}")

    # 5. 圆弧插补测试
    pts_arc = interpolate_arc((100, 0, 0), (0, 100, 0), (0, 0, 0), (0, 0, 1), step=20)
    print(f"  圆弧插补 (100,0,0) → (0,100,0), 圆心原点: {len(pts_arc)} 个点")
    print(f"  首点: {pts_arc[0]}, 末点: {pts_arc[-1]}")

    print("\n=== 自测完成 ===")
