#!/usr/bin/env python3
"""
Simple test script for the 6-DOF robot arm.

Publishes a Cartesian target pose to /arm/target_pose so the arm_controller
node can attempt to reach it via IK.
"""

import sys
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


class TestMove(Node):
    """Publishes a single target pose for the arm controller."""

    def __init__(self):
        super().__init__('test_move')
        self.pub_pose = self.create_publisher(Pose, '/arm/target_pose', 10)
        self.pub_traj = self.create_publisher(
            JointTrajectory, '/joint_trajectory_controller/joint_trajectory', 10
        )

    def send_pose(self, x: float, y: float, z: float):
        """Send a Cartesian target pose."""
        self.get_logger().info(f'Waiting for subscribers on /arm/target_pose ...')
        while self.pub_pose.get_subscription_count() == 0:
            rclpy.spin_once(self, timeout_sec=0.1)

        pose = Pose()
        pose.position.x = x
        pose.position.y = y
        pose.position.z = z
        pose.orientation.w = 1.0

        self.get_logger().info(
            f'Sending target pose: ({x:.3f}, {y:.3f}, {z:.3f})'
        )
        self.pub_pose.publish(pose)

    def send_joint_trajectory(self, joint_positions: list[float]):
        """Send a raw joint-space trajectory (fallback if no IK node)."""
        self.get_logger().info(
            f'Waiting for subscribers on /joint_trajectory_controller/'
            f'joint_trajectory ...'
        )
        while self.pub_traj.get_subscription_count() == 0:
            rclpy.spin_once(self, timeout_sec=0.1)

        msg = JointTrajectory()
        msg.joint_names = [
            'joint1', 'joint2', 'joint3',
            'joint4', 'joint5', 'joint6',
        ]
        point = JointTrajectoryPoint()
        point.positions = joint_positions
        point.time_from_start.sec = 2
        msg.points.append(point)

        self.get_logger().info(
            f'Sending joint trajectory: {[f"{p:.2f}" for p in joint_positions]}'
        )
        self.pub_traj.publish(msg)


def main():
    rclpy.init(args=sys.argv)
    node = TestMove()

    # ── Default test: reach forward at mid height ──────────────────────
    node.send_pose(x=0.25, y=0.0, z=0.15)

    # Wait briefly for the message to be sent
    rclpy.spin_once(node, timeout_sec=1.0)

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
