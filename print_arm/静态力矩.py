import numpy as np

g = 9.81

# 最坏姿态（臂水平伸展）下的质心坐标
# 重力沿-Y方向，力矩臂 = Z方向距离（水平距离）

segments = {
    'J1': {'m': 2.534, 'x': -0.080, 'y': 37.557,  'z': -7.193},  
    'J2': {'m': 1.693, 'x':  2.284, 'y': 158.142, 'z': 80.902},
    'J3': {'m': 0.201, 'x':-10.039, 'y': 203.155, 'z': 246.684},
    'J4': {'m': 0.464, 'x': -2.780, 'y': 208.695, 'z': 367.418},
    'J5': {'m': 0.259, 'x':  3.491, 'y': 209.130, 'z': 466.715},
    'J6': {'m': 0.214, 'x': -2.842, 'y': 207.588, 'z': 584.820},  
}

# 各关节轴的Z坐标（臂水平时，Z是主要伸展方向）
# J2轴: Z≈0 (底座顶部)
# J3轴: Z≈200 (大臂末端)
# J4轴: Z≈240 (肘部之后)
# J5轴: Z≈420 (前臂末端)
# J6轴: Z≈420
# 从质心数据反推：J2质心Z=80→J2轴约在Z=0; J3质心Z=247→J3轴约Z=200
joint_axis_z = {
    'J2':   0,
    'J3': 200,
    'J4': 240,
    'J5': 420,
    'J6': 420,
}

# 重力方向：-Y，力矩 = m*g*(Y_axis - Y_com) 当质心低于关节轴时产生下垂力矩
# 但这里Y质心都在150~210mm，而关节轴高度也差不多
# 实际上水平臂的弯矩 = m*g*水平距离(Z方向)
# 对J2绕其旋转轴(水平轴)的力矩 = sum(m_i * g * z_com_i)

print("=" * 65)
print("最坏姿态静态力矩分析（基于水平伸展姿态质心数据）")
print("重力方向: -Y    力矩臂: Z坐标（水平伸展距离）")
print("=" * 65)

joints = ['J2', 'J3', 'J4', 'J5', 'J6']
seg_order = ['J2', 'J3', 'J4', 'J5', 'J6']
reducer = {'J2':'行星+带轮', 'J3':'行星+带轮', 'J4':'谐波', 'J5':'行星+带轮', 'J6':'谐波'}

results = []
for j in joints:
    idx = seg_order.index(j)
    downstream = seg_order[idx:]
    axis_z = joint_axis_z[j]
    
    torque = 0.0
    rows = []
    for seg in downstream:
        s = segments[seg]
        arm = max(0, s['z'] - axis_z)   # Z方向力矩臂
        t = s['m'] * g * arm / 1000     # N·m
        torque += t
        rows.append((seg, s['m'], arm, t))
    
    results.append((j, torque, rows))

print()
for j, torque, rows in results:
    print(f"【{j}  轴位置Z={joint_axis_z[j]}mm】")
    print(f"  {'段':<8}{'质量(kg)':<12}{'力矩臂Z(mm)':<16}{'力矩(N·m)'}")
    for seg, m, arm, t in rows:
        print(f"  {seg:<8}{m:<12.3f}{arm:<16.1f}{t:.4f}")
    print(f"  {'合计':<36}{torque:.4f} N·m")
    print()

print("=" * 65)
print(f"{'关节':<5}{'减速器':<12}{'静态力矩':<12}{'×2安全':<12}{'建议额定(N·m)'}")
print("-" * 65)
for j, torque, _ in results:
    print(f"{j:<5}{reducer[j]:<12}{torque:<12.3f}{torque*2:<12.3f}≥ {torque*2*1.2:.2f}")

print()
# J1转动惯量分析
print("=" * 65)
print("J1 转动惯量分析（绕竖直Y轴）")
print("=" * 65)
# 从SW数据取各段绕Y轴的惯量，叠加平行轴定理
# J1固定不转，J2~J6+负载绕J1轴旋转
# J1轴在原点，使用输出坐标系惯量张量的Iyy分量
Iyy = {
    'J2': 21576.374,   # kg·mm²
    'J3': 12424.673,
    'J4': 63167.434,
    'J5': 56722.906,
    'J6': 73445.440,
}
total_I = sum(Iyy.values())
print(f"各段绕全局Y轴惯量之和: {total_I:.1f} kg*mm^2 = {total_I/1e6:.4f} kg*m^2")
# 假设目标加速度 alpha = 90°/s² = π/2 rad/s²
alpha = np.pi / 2
T_accel = total_I * alpha / 1e6  # N·m
print(f"目标角加速度: 90 deg/s^2 = {alpha:.3f} rad/s^2")
print(f"J1加速力矩: {T_accel:.3f} N·m")
print(f"建议J1减速器额定: ≥ {T_accel*2*1.2:.2f} N·m")