from setuptools import setup

package_name = 'print_arm_gazebo'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', [
            'launch/gazebo.launch.py',
            'launch/full.launch.py',
            'launch/display.launch.py',
        ]),
        ('share/' + package_name + '/urdf', [
            'urdf/print_arm.urdf.xacro',
            'urdf/materials.xacro',
        ]),
        ('share/' + package_name + '/config', [
            'config/ros2_control.yaml',
            'config/rviz_config.rviz',
        ]),
        ('share/' + package_name + '/meshes', []),
        ('lib/' + package_name, [
            'scripts/test_move.py',
        ]),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Lin Ziyang',
    maintainer_email='frozen9z@bit.edu.cn',
    description='6-DOF robot arm FDM 3D printing system - Gazebo simulation',
    license='MIT',
    entry_points={
        'console_scripts': [
            'arm_controller = print_arm_gazebo.arm_controller:main',
            'arm_cli = print_arm_gazebo.arm_cli:main',
        ],
    },
)
