#!/usr/bin/env python3
"""
Launch RViz2 with robot_state_publisher (no Gazebo).
Useful for quick IK testing and visualisation without physics simulation.
"""

import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    # ── Paths ──────────────────────────────────────────────────────────
    pkg_share = FindPackageShare('print_arm_gazebo')

    default_model_path = PathJoinSubstitution([
        pkg_share, 'urdf', 'print_arm.urdf.xacro'
    ])
    default_rviz_config_path = PathJoinSubstitution([
        pkg_share, 'config', 'rviz_config.rviz'
    ])

    # ── Arguments ──────────────────────────────────────────────────────
    declare_model_arg = DeclareLaunchArgument(
        name='model',
        default_value=str(default_model_path),
        description='Absolute path to robot URDF xacro file'
    )
    declare_rviz_arg = DeclareLaunchArgument(
        name='rvizconfig',
        default_value=str(default_rviz_config_path),
        description='Absolute path to RViz config file'
    )

    # ── Robot State Publisher ──────────────────────────────────────────
    robot_description_content = Command([
        FindExecutable(name='xacro'), ' ', LaunchConfiguration('model')
    ])

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
            'robot_description': robot_description_content,
            'publish_frequency': 30.0,
        }],
    )

    # ── Joint State Publisher (GUI) ────────────────────────────────────
    joint_state_publisher_gui = Node(
        package='joint_state_publisher_gui',
        executable='joint_state_publisher_gui',
        arguments=[LaunchConfiguration('model')],
    )

    # ── RViz2 ──────────────────────────────────────────────────────────
    rviz2 = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', LaunchConfiguration('rvizconfig')],
    )

    # ── Assemble ───────────────────────────────────────────────────────
    return LaunchDescription([
        declare_model_arg,
        declare_rviz_arg,
        robot_state_publisher,
        joint_state_publisher_gui,
        rviz2,
    ])
