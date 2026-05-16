#!/usr/bin/env python3
"""
Launch Gazebo with the 6-DOF robot arm, robot_state_publisher,
controller manager, joint_state_broadcaster, and joint_trajectory_controller.
"""

import os
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    IncludeLaunchDescription,
)
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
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
    default_ros2_control_config_path = PathJoinSubstitution([
        pkg_share, 'config', 'ros2_control.yaml'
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
            'publish_frequency': 50.0,
        }],
    )

    # ── Gazebo ─────────────────────────────────────────────────────────
    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            PathJoinSubstitution([
                FindPackageShare('gazebo_ros'), 'launch', 'gazebo.launch.py'
            ])
        ]),
        launch_arguments={
            'verbose': 'true',
            'paused': 'false',
            'use_sim_time': 'true',
            'gui': 'true',
            'record': 'false',
            'debug': 'false',
        }.items(),
    )

    # Spawn the robot
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-topic', 'robot_description',
            '-entity', 'print_arm',
            '-x', '0',
            '-y', '0',
            '-z', '0',
        ],
        output='screen',
    )

    # ── ros2_control: controller manager + controllers ─────────────────
    controller_manager = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[
            robot_description_content,
            default_ros2_control_config_path,
        ],
        output='screen',
    )

    spawn_joint_state_broadcaster = ExecuteProcess(
        cmd=[
            'ros2', 'control', 'load_controller', '--set-state', 'active',
            'joint_state_broadcaster',
        ],
        output='screen',
    )

    spawn_joint_trajectory_controller = ExecuteProcess(
        cmd=[
            'ros2', 'control', 'load_controller', '--set-state', 'active',
            'joint_trajectory_controller',
        ],
        output='screen',
    )

    # ── Assemble ───────────────────────────────────────────────────────
    return LaunchDescription([
        declare_model_arg,
        declare_rviz_arg,
        gazebo_launch,
        robot_state_publisher,
        spawn_entity,
        controller_manager,
        spawn_joint_state_broadcaster,
        spawn_joint_trajectory_controller,
    ])
