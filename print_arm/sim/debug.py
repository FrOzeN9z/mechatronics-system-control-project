"""诊断脚本 — 如果仿真有问题，依次运行"""
import sys

print("=" * 60)
print("机械臂仿真诊断")
print("=" * 60)

# 1. 环境检查
print("\n1. Python 版本:")
print(f"   {sys.version}")

try:
    import numpy; print(f"2. numpy: {numpy.__version__} ✓")
except: print("2. numpy: MISSING ✗")

try:
    import vedo; print(f"3. vedo: {vedo.__version__} ✓")
except: print("3. vedo: MISSING ✗")

# 2. 运动学
print("\n4. 运动学自测:")
try:
    from kinematics import end_effector_xyz, inverse_kinematics
    import numpy as np
    xyz = end_effector_xyz(np.zeros(6))
    print(f"   零位末端: {xyz} — 应为 [240, -40, -135]")
    r = inverse_kinematics([300, 0, 200])
    if r is not None:
        print(f"   逆解: ✓")
    else:
        print(f"   逆解: ✗ 返回 None")
except Exception as e:
    print(f"   ✗ {e}")

# 3. vedo 基础交互
print("\n5. vedo 交互测试 (应弹出窗口，鼠标可旋转):")
print("   正在打开...")
try:
    from vedo import Cone, Plotter
    p = Plotter(bg='#1a1a2e', title='Test — can you rotate this cone?', axes=1)
    p += Cone()
    p.show()
    print("   窗口已关闭 — 如果能旋转锥体，交互正常")
except Exception as e:
    print(f"   ✗ {e}")

# 4. 完整 3D 视图
print("\n6. 机械臂渲染测试:")
try:
    from robot_3d_view import Robot3DView
    v = Robot3DView()
    v.update_joints([0.2, -0.1, 0.15, 0, 0, 0])
    print(f"   Actors: {len(v._actor_ids)} (应为 14)")
    print("   正在打开 3D 机械臂...")
    v.plotter.show()
    print("   窗口已关闭")
except Exception as e:
    print(f"   ✗ {e}")

print("\n" + "=" * 60)
print("诊断完成")
print("=" * 60)
