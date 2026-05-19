"""
6-DOF robot arm kinematics for Gazebo simulation.

Standard DH convention: T_i = Rz(theta + offset) * Tz(d) * Tx(a) * Rx(alpha)
All units: meters, radians.

Numerical IK (damped least squares) is the primary solver — robust for any
configuration.  Analytical IK is preserved as a fast-path / seed generator.
"""

import numpy as np
from typing import Tuple, List, Optional

# ── DH Parameters (meters, radians) ── from firmware robot.c ────────────────
# [a, alpha, d, theta_offset]
DH = np.array([
    [0.0,     0.0,        0.0,       np.pi / 2],    # J1
    [0.0,     np.pi / 2,  0.0,       np.pi / 2],    # J2
    [0.2,     np.pi,      0.0,      -np.pi / 2],    # J3  a2 = 200mm
    [0.04763, -np.pi / 2, -0.1845,   0.0],          # J4  a3=47.63mm, d4=-184.5mm
    [0.0,     np.pi / 2,  0.0,       np.pi / 2],    # J5
    [0.0,     np.pi / 2,  0.0,       0.0],          # J6
])

# Named aliases (meters), matching firmware #defines
_a2 = DH[2, 0]   # 0.2
_a3 = DH[3, 0]   # 0.04763
_d4 = DH[3, 2]   # -0.1845

# Joint limits (radians) — from firmware g_joints_init
JOINT_LIMITS = np.array([
    [-np.pi,    np.pi],           # J1: [-180, 180]°
    [np.pi/2,   np.pi],          # J2: [ 90, 180]°
    [-np.pi/2,  np.pi/2],        # J3: [-90,  90]°
    [-np.pi/2,  np.pi/2],        # J4: [-90,  90]°
    [0.0,       np.pi/2],        # J5: [  0,  90]°
    [0.0,       2.0 * np.pi],    # J6: [  0, 360]°
])

REDUCTION_RATIOS = [50.0, 50.89, 50.89, 51.0, 26.85, 51.0]
JOINT_WEIGHTS = np.array([5.0, 3.0, 3.0, 1.0, 1.0, 1.0])

# Initial / home joint angles (radians)
INIT_ANGLES = np.array([np.pi/2, np.pi/2, -np.pi/2, 0.0, np.pi/2, 0.0])

_EPS = 1e-4


# ── Forward Kinematics ───────────────────────────────────────────────────────

def dh_matrix(a: float, alpha: float, d: float, theta: float) -> np.ndarray:
    """Standard DH 4x4: Rz(θ) · Tz(d) · Tx(a) · Rx(α)."""
    ct, st = np.cos(theta), np.sin(theta)
    ca, sa = np.cos(alpha), np.sin(alpha)
    return np.array([
        [ct, -st * ca,  st * sa, a * ct],
        [st,  ct * ca, -ct * sa, a * st],
        [0.0,      sa,      ca,      d],
        [0.0,     0.0,     0.0,    1.0],
    ])


def forward_kinematics(q: np.ndarray) -> Tuple[np.ndarray, List[np.ndarray]]:
    """FK chain.  Returns (T_0_6, [T_0_0=I, T_0_1, ..., T_0_6])."""
    T = np.eye(4)
    transforms = [T.copy()]
    for i in range(6):
        a, alpha, d, off = DH[i]
        T = T @ dh_matrix(a, alpha, d, q[i] + off)
        transforms.append(T.copy())
    return T, transforms


def end_effector_xyz(q: np.ndarray) -> np.ndarray:
    T, _ = forward_kinematics(q)
    return T[:3, 3].copy()


def end_effector_pose(q: np.ndarray) -> np.ndarray:
    """Return (x, y, z, roll, pitch, yaw) — metres, radians."""
    T, _ = forward_kinematics(q)
    R = T[:3, :3]
    sy = np.sqrt(R[0, 0]**2 + R[1, 0]**2)
    if sy < 1e-10:
        roll, pitch, yaw = 0.0, np.arctan2(-R[2, 0], sy), np.arctan2(-R[1, 2], R[1, 1])
    else:
        roll  = np.arctan2(R[2, 1], R[2, 2])
        pitch = np.arctan2(-R[2, 0], sy)
        yaw   = np.arctan2(R[1, 0], R[0, 0])
    return np.array([T[0, 3], T[1, 3], T[2, 3], roll, pitch, yaw])


# ── Geometric Jacobian ───────────────────────────────────────────────────────

def compute_jacobian(q: np.ndarray) -> np.ndarray:
    """6x6 geometric Jacobian. Jv = zi × (pe − pi), Jω = zi."""
    _, transforms = forward_kinematics(q)
    p_end = transforms[-1][:3, 3]
    J = np.zeros((6, 6))
    for i in range(6):
        zi = transforms[i][:3, 2]
        pi = transforms[i][:3, 3]
        J[:3, i] = np.cross(zi, p_end - pi)
        J[3:, i] = zi
    return J


# ── Orientation Utilities ────────────────────────────────────────────────────

def _rot_x(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

def _rot_y(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])

def _rot_z(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def _orientation_error(R_cur: np.ndarray, R_des: np.ndarray) -> np.ndarray:
    """Orientation error as 3-vector (so(3) representation)."""
    R_err = R_des @ R_cur.T
    # Skew-symmetric extraction, proportional to axis * sin(angle)
    return 0.5 * np.array([
        R_err[2, 1] - R_err[1, 2],
        R_err[0, 2] - R_err[2, 0],
        R_err[1, 0] - R_err[0, 1],
    ])


def make_pose(position: np.ndarray,
              plane_normal: np.ndarray = np.array([0, 0, 1])) -> np.ndarray:
    """
    Build a 4x4 pose matrix with Z axis pointing opposite to plane normal
    (tool points toward the plane).  Default: tool points down (-Z world).
    """
    z_tool = -np.array(plane_normal, dtype=float)
    z_tool /= np.linalg.norm(z_tool)
    ref = np.array([1.0, 0.0, 0.0])
    if abs(np.dot(ref, z_tool)) > 0.9:
        ref = np.array([0.0, 1.0, 0.0])
    x_tool = np.cross(ref, z_tool)
    x_tool /= np.linalg.norm(x_tool)
    y_tool = np.cross(z_tool, x_tool)
    T = np.eye(4)
    T[:3, 0] = x_tool
    T[:3, 1] = y_tool
    T[:3, 2] = z_tool
    T[:3, 3] = np.array(position)
    return T


# ── Numerical Inverse Kinematics (primary solver) ────────────────────────────

def ik_numerical(target_pose: np.ndarray,
                 seed: Optional[np.ndarray] = None,
                 max_iter: int = 200,
                 tol_pos: float = 1e-4,
                 tol_rot: float = 5e-3,
                 damping: float = 0.3) -> Optional[np.ndarray]:
    """
    Damped least-squares numerical IK — robust primary solver.

    Args:
        target_pose: 4x4 target pose (metres).
        seed: initial guess (radians). Defaults to INIT_ANGLES.
        max_iter, tol_pos, tol_rot, damping: solver parameters.

    Returns (6,) joint angles in radians, or None.
    """
    if seed is None:
        seed = INIT_ANGLES.copy()
    q = np.array(seed, dtype=float)

    p_des = target_pose[:3, 3]
    R_des = target_pose[:3, :3]

    for iteration in range(max_iter):
        T_cur, _ = forward_kinematics(q)
        p_cur = T_cur[:3, 3]
        R_cur = T_cur[:3, :3]

        e_pos = p_des - p_cur
        e_rot = _orientation_error(R_cur, R_des)

        err_pos = np.linalg.norm(e_pos)
        err_rot = np.linalg.norm(e_rot)

        if err_pos < tol_pos and err_rot < tol_rot:
            # Converged — clip to limits
            return np.clip(q, JOINT_LIMITS[:, 0], JOINT_LIMITS[:, 1])

        # Adaptive damping: increase when far, decrease when close
        lam = damping * (1.0 + 10.0 * max(err_pos, err_rot * 0.1))

        e = np.concatenate([e_pos, e_rot])
        J = compute_jacobian(q)
        JJT = J @ J.T + lam * np.eye(6)
        try:
            dq = J.T @ np.linalg.solve(JJT, e)
        except np.linalg.LinAlgError:
            # Singular — try smaller step with more damping
            lam = 1.0
            JJT = J @ J.T + lam * np.eye(6)
            try:
                dq = J.T @ np.linalg.solve(JJT, e)
            except np.linalg.LinAlgError:
                return None

        # Step clamping
        step = np.linalg.norm(dq)
        if step > 0.5:
            dq *= 0.5 / step

        q += dq
        # Soft clamp during iteration (allow slight overshoot)
        for j in range(6):
            lo, hi = JOINT_LIMITS[j]
            pad = 0.1
            q[j] = np.clip(q[j], lo - pad, hi + pad)

    return None


# ── Analytical IK skeleton (fast-path, experimental) ─────────────────────────

def _ik_theta3(px: float, py: float, pz: float) -> Tuple[float, float, bool]:
    """Solve theta3 from wrist position. Returns (t3_1, t3_2, ok)."""
    a2, a3, d4 = _a2, _a3, _d4
    a22, a32, d42 = a2**2, a3**2, d4**2

    const_eq1 = (-a22**2 + 2*a22*(a32 + d42) - a32**2 - 2*a32*d42 - d42**2)
    const_eq2 = -a22 + 2*a2*a3 - a32 - d42
    dist2 = px**2 + py**2 + pz**2

    eq1 = (const_eq1
           + 2*a22*dist2 + 2*a32*dist2 + 2*d42*dist2
           - px**4 - py**4 - pz**4
           - 2*px**2*(py**2 + pz**2) - 2*py**2*pz**2)

    if eq1 < -_EPS:
        return 0.0, 0.0, False
    sqrt_eq1 = np.sqrt(max(eq1, 0.0))
    denom = const_eq2 + dist2
    if abs(denom) < _EPS:
        return 0.0, 0.0, False

    u1 = -(2*a2*d4 + sqrt_eq1) / denom
    u2 = -(2*a2*d4 - sqrt_eq1) / denom
    return 2*np.arctan(u1), 2*np.arctan(u2), True


def _ik_theta2(pz: float, theta3: float) -> Tuple[float, float, bool]:
    """Solve theta2 given theta3."""
    a2, a3, d4 = _a2, _a3, _d4
    c3, s3 = np.cos(theta3), np.sin(theta3)

    inner = a2**2 + a3**2 + d4**2 + 2*a2*a3*c3 - 2*a2*d4*s3 - pz**2
    if inner < -_EPS:
        return 0.0, 0.0, False
    eq1 = np.sqrt(max(inner, 0.0))
    eq2 = a3*c3 - d4*s3
    eq3 = d4*c3 - pz + a3*s3
    if abs(eq3) < _EPS:
        return 0.0, 0.0, False

    u1 = -(a2 + eq1 + eq2) / eq3
    u2 = -(a2 - eq1 + eq2) / eq3
    return 2*np.arctan(u1), 2*np.arctan(u2), True


def _ik_theta1(px: float, py: float, theta2: float, theta3: float) -> Tuple[float, bool]:
    """Solve theta1."""
    a2, a3, d4 = _a2, _a3, _d4
    c2, s2 = np.cos(theta2), np.sin(theta2)
    c3, s3 = np.cos(theta3), np.sin(theta3)

    eq1_val = a2*c2 + a3*np.cos(theta2 - theta3) + d4*np.sin(theta2 - theta3)
    den = px + eq1_val
    if abs(den) < _EPS:
        if abs(py) < _EPS:
            return np.pi, True
        return 0.0, False

    ratio = (-px + eq1_val) / den
    if ratio < -_EPS:
        return 0.0, False
    u = np.sqrt(max(ratio, 0.0))

    eq2 = (2*u*(c2*(a2 + a3*c3 - d4*s3) + s2*(d4*c3 + a3*s3))) / (u**2 + 1)
    if abs(py - eq2) > _EPS:
        u = -u
    return 2*np.arctan(u), True


def _analytical_ik_solutions(px: float, py: float, pz: float) -> List[np.ndarray]:
    """Generate up to 4 candidate (theta1, theta2, theta3) triples."""
    t3_1, t3_2, ok = _ik_theta3(px, py, pz)
    if not ok:
        return []

    candidates = []
    for t3 in [t3_1, t3_2]:
        t2_1, t2_2, ok2 = _ik_theta2(pz, t3)
        if not ok2:
            continue
        for t2 in [t2_1, t2_2]:
            t1, ok1 = _ik_theta1(px, py, t2, t3)
            if ok1:
                candidates.append(np.array([t1, t2, t3]))
    return candidates


def inverse_kinematics_xyz(target_xyz: np.ndarray,
                           seed: Optional[np.ndarray] = None) -> Optional[np.ndarray]:
    """
    Convenience: IK from (x, y, z) in metres, with auto tool orientation.

    Tries analytical position candidates first, refines with numerical solve.
    """
    if seed is None:
        seed = INIT_ANGLES.copy()

    target_pose = make_pose(target_xyz)
    return inverse_kinematics(target_pose, seed)


def inverse_kinematics(target_pose: np.ndarray,
                       seed: Optional[np.ndarray] = None) -> Optional[np.ndarray]:
    """
    Primary IK: analytical seed + numerical refinement.

    Args:
        target_pose: 4x4 target pose (metres).
        seed: current joint angles for solution selection (radians).

    Returns (6,) joint angles in radians, or None.
    """
    if seed is None:
        seed = INIT_ANGLES.copy()

    px, py, pz = target_pose[0, 3], target_pose[1, 3], target_pose[2, 3]

    # 1. Try analytical position candidates as seeds for numerical solve
    candidates = _analytical_ik_solutions(px, py, pz)

    best_result = None
    best_diff = float('inf')

    for q123 in candidates:
        # Pad with zeros for wrist joints
        q_full = np.array([q123[0], q123[1], q123[2], 0.0, np.pi/4, 0.0])
        result = ik_numerical(target_pose, seed=q_full, max_iter=80)
        if result is not None:
            diff = np.sum(JOINT_WEIGHTS * np.abs(result - seed))
            if diff < best_diff:
                best_diff = diff
                best_result = result

    if best_result is not None:
        return best_result

    # 2. Fallback: numerical IK from seed
    return ik_numerical(target_pose, seed=seed, max_iter=200)


# ── Path Interpolation ───────────────────────────────────────────────────────

def interpolate_linear(p1: np.ndarray, p2: np.ndarray,
                       step: float = 0.002) -> np.ndarray:
    """Linear interpolation. step in metres. Returns (N,3) array."""
    v = np.array(p2) - np.array(p1)
    dist = np.linalg.norm(v)
    n = max(2, int(dist / step) + 1)
    t = np.linspace(0, 1, n)
    return np.array(p1) + np.outer(t, v)


def interpolate_arc(p1: np.ndarray, p2: np.ndarray,
                    center: np.ndarray, normal: np.ndarray,
                    step: float = 0.002) -> np.ndarray:
    """Arc interpolation in plane defined by normal."""
    p1, p2, center = map(np.asarray, [p1, p2, center])
    n = np.asarray(normal) / np.linalg.norm(normal)
    r1, r2 = p1 - center, p2 - center
    radius = np.linalg.norm(r1)
    cos_a = np.clip(np.dot(r1, r2) / radius**2, -1, 1)
    angle = np.arccos(cos_a)
    if np.dot(np.cross(r1, r2), n) < 0:
        angle = 2*np.pi - angle
    n_pts = max(2, int(radius * angle / step) + 1)
    theta = np.linspace(0, angle, n_pts)
    pts = np.zeros((n_pts, 3))
    for i, a in enumerate(theta):
        c, s = np.cos(a), np.sin(a)
        pts[i] = center + c*r1 + s*np.cross(n, r1) + n*np.dot(n, r1)*(1-c)
    return pts


# ── Self-Test ────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    np.set_printoptions(precision=4, suppress=True)

    print("=" * 60)
    print("Kinematics Self-Test")
    print("=" * 60)

    # 1. FK at init
    print("\n--- 1. FK at init angles ---")
    T_init, _ = forward_kinematics(INIT_ANGLES)
    p_init = T_init[:3, 3]
    print(f"Position: {p_init}")
    print(f"Rotation:\n{T_init[:3,:3]}")

    # 2. Numerical IK round-trip
    print("\n--- 2. Numerical IK round-trip ---")
    rng = np.random.RandomState(42)
    passed, total = 0, 20
    for i in range(total):
        q_in = np.array([
            rng.uniform(*JOINT_LIMITS[0]),
            rng.uniform(*JOINT_LIMITS[1]),
            rng.uniform(*JOINT_LIMITS[2]),
            rng.uniform(*JOINT_LIMITS[3]),
            rng.uniform(*JOINT_LIMITS[4]),
            rng.uniform(*JOINT_LIMITS[5]),
        ])
        T, _ = forward_kinematics(q_in)
        q_out = ik_numerical(T, seed=q_in)
        if q_out is not None:
            T_out, _ = forward_kinematics(q_out)
            err = np.linalg.norm(T_out[:3,3] - T[:3,3])
            ok = err < 0.005  # 5 mm
            if ok:
                passed += 1
            elif i < 5:
                print(f"  [{i}] pos_err={err*1000:.1f}mm")
        elif i < 5:
            print(f"  [{i}] IK returned None")
    print(f"  Numerical IK: {passed}/{total}")

    # 3. Cartesian target tests
    print("\n--- 3. Cartesian targets ---")
    targets = [
        ("Forward",    [0.20, 0.0,  0.20]),
        ("Near home",  [0.0, -0.05, 0.02]),
    ]
    for name, xyz in targets:
        q = inverse_kinematics_xyz(np.array(xyz), seed=INIT_ANGLES)
        if q is not None:
            T, _ = forward_kinematics(q)
            err = np.linalg.norm(T[:3,3] - np.array(xyz))
            print(f"  {name}: err={err*1000:.1f}mm  joints(deg)={np.round(np.degrees(q),1)}")
        else:
            print(f"  {name}: FAILED")

    # 4. Jacobian
    print("\n--- 4. Jacobian ---")
    J = compute_jacobian(INIT_ANGLES)
    print(f"  Shape: {J.shape},  rank: {np.linalg.matrix_rank(J)}")

    # 5. Interpolation
    print("\n--- 5. Interpolation ---")
    pts = interpolate_linear([0,0,0.2], [0.1,0,0.2], step=0.02)
    print(f"  Linear: {len(pts)} pts")
    pts_a = interpolate_arc([0.1,0,0], [0,0.1,0], [0,0,0], [0,0,1], step=0.02)
    print(f"  Arc:    {len(pts_a)} pts")

    print("\n" + "=" * 60)
    print("Done.")
