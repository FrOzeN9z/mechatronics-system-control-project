#!/usr/bin/env python3
"""
Launch Gazebo + RViz2 + arm_controller node for the 6-DOF robot arm.

This is the main "full simulation" entry point.
"""

import os
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    IncludeLaunchDescription,
    TimerAction,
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
from launch_ros.parameter_descriptions import ParameterValue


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
        default_value=default_model_path,
        description='Absolute path to robot URDF xacro file'
    )
    declare_rviz_arg = DeclareLaunchArgument(
        name='rvizconfig',
        default_value=default_rviz_config_path,
        description='Absolute path to RViz config file'
    )

    # ── Robot State Publisher ──────────────────────────────────────────
    robot_description_content = ParameterValue(
        Command([FindExecutable(name='xacro'), ' ', LaunchConfiguration('model')]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
            'robot_description': robot_description_content,
            'publish_frequency': 50.0,
            'use_sim_time': True,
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

    # Spawn the robot after Gazebo is ready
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

    # ── Load controllers (controller_manager is provided by libgazebo_ros2_control.so) ──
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

    # ── RViz2 ──────────────────────────────────────────────────────────
    rviz2 = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', LaunchConfiguration('rvizconfig')],
        parameters=[{'use_sim_time': True}],
    )

    # ── Arm controller node (IK-based cartesian control) ───────────────
    arm_controller = Node(
        package='print_arm_gazebo',
        executable='arm_controller',
        output='screen',
        parameters=[{'use_sim_time': True}],
    )

    # ── Assemble ───────────────────────────────────────────────────────
    # Use TimerAction to give Gazebo time to initialise before spawning
    return LaunchDescription([
        declare_model_arg,
        declare_rviz_arg,
        gazebo_launch,
        robot_state_publisher,
        TimerAction(
            period=20.0,
            actions=[spawn_entity],
        ),
        TimerAction(
            period=25.0,
            actions=[
                spawn_joint_state_broadcaster,
                spawn_joint_trajectory_controller,
            ],
        ),
        TimerAction(
            period=27.0,
            actions=[rviz2, arm_controller],
        ),
    ])
