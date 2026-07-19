cmake_minimum_required(VERSION 3.5)
project(turtlebot3_line_follower)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

# Install Python scripts
ament_python_install_package(${PROJECT_NAME})

install(PROGRAMS
  scripts/line_follower_node.py
  scripts/ir_sensor_reader.py
  scripts/ir_sensor_reader_gpio.py
  scripts/single_sensor_follower.py
  scripts/ir_sensor_debug.py
  scripts/ir_sensor_debug_node.py
  scripts/path_recorder.py
  scripts/path_follower.py
  DESTINATION lib/${PROJECT_NAME}
)

# Install launch files
install(DIRECTORY
  launch
  config
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
