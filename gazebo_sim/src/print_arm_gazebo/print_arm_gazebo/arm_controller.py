"""
arm_controller — ROS2 核心控制节点

功能：
  - TCP Server (port 9000)，文本协议命令
  - 逆运动学解算 → JointTrajectory → Gazebo
  - Marker 可视化（路径轨迹 + 末端位姿）
  - 状态机：IDLE / MOVING / ERROR

文本协议：
  auto X Y Z          —  笛卡尔移动 (米)
  zero                —  复位零位
  shape square CX CY Z SIZE [STEP]   — 方形轨迹
  shape circle CX CY Z R [STEP]      — 圆形轨迹
  shape polygon CX CY Z R SIDES [STEP]  — 正多边形
  shape rect CX CY Z W H [STEP]      — 矩形
  move_j J1 J2 J3 J4 J5 J6  — 关节空间 (弧度)
  stop                —  急停
  pos                 —  查询末端坐标 + 6 关节角
  status              —  查询系统状态
"""

import socketserver
import threading
import time
from queue import Queue

import numpy as np
import rclpy
from rclpy.node import Node
from builtin_interfaces.msg import Duration
from geometry_msgs.msg import Point
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
from visualization_msgs.msg import Marker, MarkerArray

from .kinematics import (
    INIT_ANGLES,
    JOINT_LIMITS,
    DH,
    forward_kinematics,
    inverse_kinematics,
    make_pose,
)
from .path_planner import (
    plan_square_xy,
    plan_circle_xy,
    plan_polygon_xy,
    plan_rectangle_xy,
)

TCP_PORT = 9000
STATE_IDLE = 'idle'
STATE_MOVING = 'moving'
STATE_ERROR = 'error'

JOINT_NAMES = ['joint1', 'joint2', 'joint3', 'joint4', 'joint5', 'joint6']

# DH θ_offsets: convert between DH angles and URDF joint positions.
# URDF uses rpy=[α, 0, 0] convention at θ=0, so:
#   q_urdf = q_dh - off
#   q_dh   = q_urdf + off
_DH_OFFSETS = DH[:, 3].copy()


def _dh_to_urdf(q_dh: np.ndarray) -> np.ndarray:
    return q_dh - _DH_OFFSETS


def _urdf_to_dh(q_urdf: np.ndarray) -> np.ndarray:
    return q_urdf + _DH_OFFSETS


class _TCPHandler(socketserver.StreamRequestHandler):

    def handle(self):
        self.server.node._register(self)
        try:
            for raw in self.rfile:
                try:
                    line = raw.decode('ascii', errors='replace').strip()
                except Exception:
                    line = ''
                if line:
                    self.server.node._command_queue.put((self, line))
        except Exception:
            pass
        finally:
            self.server.node._unregister(self)


class _TCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, node, port):
        self.node = node
        super().__init__(('0.0.0.0', port), _TCPHandler)


class ArmController(Node):

    def __init__(self):
        super().__init__('arm_controller')

        self._state = STATE_IDLE
        self._current_q = INIT_ANGLES.copy()
        self._current_xyz = np.zeros(3)

        self._command_queue: Queue = Queue()
        self._clients: list[_TCPHandler] = []

        # path tracking
        self._waypoints: list[np.ndarray] = []
        self._traj_start_time: float | None = None
        self._traj_duration = 0.0
        self._done_broadcasted = False

        # ROS2 pubs / subs
        self._traj_pub = self.create_publisher(
            JointTrajectory,
            '/joint_trajectory_controller/joint_trajectory',
            10,
        )
        self._marker_pub = self.create_publisher(
            MarkerArray, '/arm/visualization', 10,
        )
        self._joint_sub = self.create_subscription(
            JointState, '/joint_states', self._on_joint_state, 10,
        )

        # timers
        self.create_timer(0.02, self._process_queue)   # 50 Hz command dispatch
        self.create_timer(0.10, self._publish_markers)  # 10 Hz viz
        self.create_timer(0.05, self._track_trajectory) # 20 Hz done detection

        # TCP server (background thread)
        self._tcp = _TCPServer(self, TCP_PORT)
        self._tcp_thread = threading.Thread(
            target=self._tcp.serve_forever, daemon=True,
        )
        self._tcp_thread.start()
        self.get_logger().info(f'TCP server :{TCP_PORT}  |  arm_controller ready')

    def destroy_node(self):
        self._tcp.shutdown()
        super().destroy_node()

    # ── client tracking ─────────────────────────────────────────────────

    def _register(self, handler: _TCPHandler):
        self._clients.append(handler)
        self.get_logger().info(f'client connected  [{len(self._clients)}]')

    def _unregister(self, handler: _TCPHandler):
        if handler in self._clients:
            self._clients.remove(handler)
        self.get_logger().info(f'client disconnected  [{len(self._clients)}]')

    def _reply(self, handler: _TCPHandler, msg: str):
        try:
            handler.wfile.write((msg.strip() + '\n').encode('ascii'))
            handler.wfile.flush()
        except Exception:
            self._unregister(handler)

    def _broadcast(self, msg: str):
        data = (msg.strip() + '\n').encode('ascii')
        for h in list(self._clients):
            try:
                h.wfile.write(data)
                h.wfile.flush()
            except Exception:
                self._unregister(h)

    # ── joint state feedback ────────────────────────────────────────────

    def _on_joint_state(self, msg: JointState):
        if len(msg.position) >= 6:
            q_urdf = np.array(msg.position[:6], dtype=float)
            self._current_q = _urdf_to_dh(q_urdf)
            T, _ = forward_kinematics(self._current_q)
            self._current_xyz = T[:3, 3].copy()

    # ── trajectory completion detection ──────────────────────────────────

    def _track_trajectory(self):
        if self._state != STATE_MOVING:
            return
        if self._traj_start_time is None:
            return
        if time.time() - self._traj_start_time >= self._traj_duration:
            self._state = STATE_IDLE
            self._traj_start_time = None
            T, _ = forward_kinematics(self._current_q)
            x, y, z = T[0, 3], T[1, 3], T[2, 3]
            self._broadcast(f'done 到达: ({x:.3f}, {y:.3f}, {z:.3f})')

    # ── command dispatch ────────────────────────────────────────────────

    def _process_queue(self):
        while not self._command_queue.empty():
            handler, cmd = self._command_queue.get_nowait()
            self._dispatch(handler, cmd)

    def _dispatch(self, handler: _TCPHandler, line: str):
        parts = line.strip().split()
        if not parts:
            return
        cmd = parts[0].lower()
        try:
            if cmd == 'auto':
                self._cmd_auto(handler, parts)
            elif cmd == 'zero':
                self._cmd_zero(handler)
            elif cmd == 'shape':
                # IK planning is CPU-heavy; run off the ROS timer thread
                threading.Thread(
                    target=self._cmd_shape, args=(handler, parts), daemon=True,
                ).start()
                return
            elif cmd == 'move_j':
                self._cmd_move_j(handler, parts)
            elif cmd == 'stop':
                self._cmd_stop(handler)
            elif cmd == 'pos':
                self._cmd_pos(handler)
            elif cmd == 'status':
                self._cmd_status(handler)
            else:
                self._reply(handler, f'error 未知命令: {cmd}')
        except Exception as e:
            self._reply(handler, f'error {e}')

    # ── auto X Y Z ──────────────────────────────────────────────────────

    def _cmd_auto(self, handler, parts):
        if len(parts) < 4:
            self._reply(handler, 'error 用法: auto X Y Z')
            return
        if self._state == STATE_MOVING:
            self._reply(handler, 'error 机械臂正在运动中，请先 stop')
            return
        x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
        target = np.array([x, y, z])
        pose = make_pose(target)
        q = inverse_kinematics(pose, seed=self._current_q)
        if q is None:
            self._reply(handler, f'error IK 无解: ({x:.3f}, {y:.3f}, {z:.3f})')
            return
        self._execute_traj(np.array([self._current_q, q]), times=[0.0, 2.0])
        self._set_waypoints_single(target)
        self._reply(handler, f'ok 移动到 ({x:.3f}, {y:.3f}, {z:.3f})')

    # ── zero ────────────────────────────────────────────────────────────

    def _cmd_zero(self, handler):
        if self._state == STATE_MOVING:
            self._reply(handler, 'error 机械臂正在运动中，请先 stop')
            return
        self._execute_traj(np.array([self._current_q, INIT_ANGLES]), times=[0.0, 2.0])
        T, _ = forward_kinematics(INIT_ANGLES)
        self._set_waypoints_single(T[:3, 3])
        self._reply(handler, 'ok 复位到零位')

    # ── shape <type> [key=val ...] ──────────────────────────────────────

    def _cmd_shape(self, handler, parts):
        try:
            self._cmd_shape_impl(handler, parts)
        except Exception as e:
            self.get_logger().error(f'shape 异常: {e}')
            self._reply(handler, f'error {e}')

    def _cmd_shape_impl(self, handler, parts):
        if len(parts) < 2:
            self._reply(handler, 'error 用法: shape square|circle|polygon|rect <参数>')
            return
        if self._state == STATE_MOVING:
            self._reply(handler, 'error 机械臂正在运动中，请先 stop')
            return

        shape_type = parts[1].lower()
        kwargs: dict = {}
        i = 2
        while i < len(parts):
            key = parts[i]
            i += 1
            if i >= len(parts):
                break
            try:
                kwargs[key] = float(parts[i])
            except ValueError:
                kwargs[key] = parts[i]
            i += 1

        try:
            if shape_type == 'square':
                path = plan_square_xy(
                    center_xy=(kwargs.get('cx', 0.0), kwargs.get('cy', 0.0)),
                    z=kwargs.get('z', 0.2),
                    size=kwargs.get('size', 0.05),
                    step=kwargs.get('step', 0.002),
                )
            elif shape_type == 'circle':
                path = plan_circle_xy(
                    center_xy=(kwargs.get('cx', 0.0), kwargs.get('cy', 0.0)),
                    z=kwargs.get('z', 0.2),
                    radius=kwargs.get('r', 0.03),
                    step=kwargs.get('step', 0.002),
                )
            elif shape_type == 'polygon':
                path = plan_polygon_xy(
                    center_xy=(kwargs.get('cx', 0.0), kwargs.get('cy', 0.0)),
                    z=kwargs.get('z', 0.2),
                    radius=kwargs.get('r', 0.03),
                    sides=int(kwargs.get('sides', 6)),
                    step=kwargs.get('step', 0.002),
                )
            elif shape_type == 'rect':
                path = plan_rectangle_xy(
                    center_xy=(kwargs.get('cx', 0.0), kwargs.get('cy', 0.0)),
                    z=kwargs.get('z', 0.2),
                    width=kwargs.get('w', 0.08),
                    height=kwargs.get('h', 0.04),
                    step=kwargs.get('step', 0.002),
                )
            else:
                self._reply(handler, f'error 未知形状: {shape_type}')
                return
        except Exception as e:
            self._reply(handler, f'error 路径生成失败: {e}')
            return

        if len(path) < 2:
            self._reply(handler, 'error 路径点不足')
            return

        self._plan_and_execute(handler, path)

    # ── move_j j1..j6 ───────────────────────────────────────────────────

    def _cmd_move_j(self, handler, parts):
        if len(parts) < 7:
            self._reply(handler, 'error 用法: move_j j1 j2 j3 j4 j5 j6')
            return
        if self._state == STATE_MOVING:
            self._reply(handler, 'error 机械臂正在运动中，请先 stop')
            return
        target = np.array([float(p) for p in parts[1:7]])
        target = np.clip(target, JOINT_LIMITS[:, 0], JOINT_LIMITS[:, 1])
        self._execute_traj(np.array([self._current_q, target]), times=[0.0, 2.0])
        T, _ = forward_kinematics(target)
        self._set_waypoints_single(T[:3, 3])
        self._reply(handler,
                    f'ok 关节移动 {np.round(np.degrees(target), 1)}°')

    # ── stop ────────────────────────────────────────────────────────────

    def _cmd_stop(self, handler):
        traj = JointTrajectory()
        traj.joint_names = JOINT_NAMES
        pt = JointTrajectoryPoint()
        pt.positions = _dh_to_urdf(self._current_q).tolist()
        pt.time_from_start = Duration(sec=0, nanosec=0)
        traj.points.append(pt)
        self._traj_pub.publish(traj)
        self._state = STATE_IDLE
        self._traj_start_time = None
        self._waypoints = []
        self._reply(handler, 'ok 已停止')

    # ── pos / status ────────────────────────────────────────────────────

    def _cmd_pos(self, handler):
        x, y, z = self._current_xyz
        qs = ' '.join(f'{v:.4f}' for v in self._current_q)
        self._reply(handler, f'pos {x:.4f} {y:.4f} {z:.4f} {qs}')

    def _cmd_status(self, handler):
        self._reply(handler, f'status {self._state}')

    # ── trajectory helpers ──────────────────────────────────────────────

    def _execute_traj(self, q_array_dh: np.ndarray, times: list[float]):
        msg = JointTrajectory()
        msg.joint_names = JOINT_NAMES
        for i, q_dh in enumerate(q_array_dh):
            pt = JointTrajectoryPoint()
            pt.positions = _dh_to_urdf(q_dh).tolist()
            t = times[i] if i < len(times) else times[-1] + (i - len(times) + 1) * 0.5
            pt.time_from_start = Duration(
                sec=int(t), nanosec=int((t - int(t)) * 1e9),
            )
            msg.points.append(pt)
        self._traj_pub.publish(msg)
        self._state = STATE_MOVING
        self._traj_start_time = time.time()
        self._traj_duration = times[-1] + 0.3

    def _plan_and_execute(self, handler, path: np.ndarray):
        self.get_logger().info(f'IK planning {len(path)} waypoints ...')
        q_waypoints = []
        failures = 0
        seed = self._current_q.copy()

        for pt in path:
            pose = make_pose(np.array(pt))
            q = inverse_kinematics(pose, seed=seed)
            if q is None:
                failures += 1
                continue
            q_waypoints.append(q)
            seed = q.copy()

        if not q_waypoints:
            self._reply(handler, 'error 所有路径点 IK 无解')
            return
        if failures:
            self.get_logger().warn(
                f'IK failures: {failures}/{len(path)}')

        # compute total time (scaled by joint-space distance)
        total_dist = sum(
            np.linalg.norm(q_waypoints[i] - q_waypoints[i-1])
            for i in range(1, len(q_waypoints))
        )
        total_time = max(total_dist * 20.0, 2.0)  # ~20s per radian joint travel

        msg = JointTrajectory()
        msg.joint_names = JOINT_NAMES
        n = len(q_waypoints)
        for i, q_dh in enumerate(q_waypoints):
            pt = JointTrajectoryPoint()
            pt.positions = _dh_to_urdf(q_dh).tolist()
            t = (i / max(n - 1, 1)) * total_time
            pt.time_from_start = Duration(
                sec=int(t), nanosec=int((t - int(t)) * 1e9),
            )
            msg.points.append(pt)

        self._traj_pub.publish(msg)
        self._state = STATE_MOVING
        self._traj_start_time = time.time()
        self._traj_duration = total_time + 0.3
        self._waypoints = [np.array(p) for p in path]

        self._reply(handler,
                    f'ok 执行轨迹, {len(q_waypoints)}/{len(path)} 点, {total_time:.1f}s')

    def _set_waypoints_single(self, xyz: np.ndarray):
        """Show a simple line from current to target for viz."""
        self._waypoints = [self._current_xyz.copy(), xyz.copy()]

    # ── RViz markers ────────────────────────────────────────────────────

    def _publish_markers(self):
        markers = MarkerArray()

        # path LINE_STRIP
        if len(self._waypoints) >= 2:
            m = Marker()
            m.header.frame_id = 'base_link'
            m.header.stamp = self.get_clock().now().to_msg()
            m.ns = 'path'
            m.id = 0
            m.type = Marker.LINE_STRIP
            m.action = Marker.ADD
            m.scale.x = 0.002
            m.color.r, m.color.g, m.color.b, m.color.a = (
                (0.0, 1.0, 0.8, 1.0) if self._state == STATE_MOVING
                else (0.3, 0.6, 0.5, 0.6)
            )
            for pt in self._waypoints:
                m.points.append(Point(x=float(pt[0]), y=float(pt[1]), z=float(pt[2])))
            markers.markers.append(m)

        # waypoint SPHERE_LIST (decimated)
        if len(self._waypoints) > 2:
            m = Marker()
            m.header.frame_id = 'base_link'
            m.header.stamp = self.get_clock().now().to_msg()
            m.ns = 'waypoints'
            m.id = 0
            m.type = Marker.SPHERE_LIST
            m.action = Marker.ADD
            m.scale.x = m.scale.y = m.scale.z = 0.004
            m.color.r, m.color.g, m.color.b, m.color.a = (1.0, 0.8, 0.2, 0.7)
            step = max(1, len(self._waypoints) // 60)
            for i, pt in enumerate(self._waypoints):
                if i % step == 0:
                    m.points.append(Point(x=float(pt[0]), y=float(pt[1]), z=float(pt[2])))
            markers.markers.append(m)

        # end-effector SPHERE
        m = Marker()
        m.header.frame_id = 'base_link'
        m.header.stamp = self.get_clock().now().to_msg()
        m.ns = 'end_effector'
        m.id = 0
        m.type = Marker.SPHERE
        m.action = Marker.ADD
        m.scale.x = m.scale.y = m.scale.z = 0.012
        m.color.r, m.color.g, m.color.b, m.color.a = (1.0, 0.15, 0.15, 1.0)
        m.pose.position.x = float(self._current_xyz[0])
        m.pose.position.y = float(self._current_xyz[1])
        m.pose.position.z = float(self._current_xyz[2])
        markers.markers.append(m)

        self._marker_pub.publish(markers)


def main():
    rclpy.init()
    node = ArmController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
