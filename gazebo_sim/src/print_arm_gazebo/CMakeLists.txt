cmake_minimum_required(VERSION 3.8)
project(print_arm_gazebo)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclpy REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(trajectory_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

ament_python_install_package(${PROJECT_NAME})

install(DIRECTORY launch urdf config meshes
  DESTINATION share/${PROJECT_NAME}
)

install(PROGRAMS scripts/test_move.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
