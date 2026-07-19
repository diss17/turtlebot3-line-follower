from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    """Launch completo: TurtleBot3 bringup + Line Follower."""

    tb3_bringup_dir = get_package_share_directory('turtlebot3_bringup')
    pkg_dir = get_package_share_directory('turtlebot3_line_follower')
    config_file = os.path.join(pkg_dir, 'config', 'line_follower_params.yaml')

    return LaunchDescription([
        # TurtleBot3 Robot bringup (motors, OpenCR, etc.)
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(tb3_bringup_dir, 'launch', 'robot.launch.py')
            ),
        ),

        # IR Sensor Reader
        Node(
            package='turtlebot3_line_follower',
            executable='ir_sensor_reader_gpio.py',
            name='ir_sensor_reader',
            output='screen',
            parameters=[config_file],
        ),

        # Line Follower
        Node(
            package='turtlebot3_line_follower',
            executable='line_follower_node.py',
            name='line_follower',
            output='screen',
            parameters=[config_file],
        ),
    ])
