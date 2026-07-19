from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    tb3_bringup_dir = get_package_share_directory('turtlebot3_bringup')
    pkg_dir = get_package_share_directory('turtlebot3_line_follower')
    config_file = os.path.join(pkg_dir, 'config', 'line_follower_params.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'output_file',
            default_value='',
            description='Output YAML file path for recorded waypoints'
        ),
        DeclareLaunchArgument(
            'output_dir',
            default_value='',
            description='Directory to save recorded path'
        ),

        # TurtleBot3 Robot bringup (motors, OpenCR, etc.)
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(tb3_bringup_dir, 'launch', 'robot.launch.py')
            ),
        ),

        Node(
            package='turtlebot3_line_follower',
            executable='ir_sensor_reader_gpio.py',
            name='ir_sensor_reader',
            output='screen',
            parameters=[config_file],
        ),

        Node(
            package='turtlebot3_line_follower',
            executable='line_follower_node.py',
            name='line_follower',
            output='screen',
            parameters=[config_file],
        ),

        Node(
            package='turtlebot3_line_follower',
            executable='path_recorder.py',
            name='path_recorder',
            output='screen',
            parameters=[{
                'output_file': LaunchConfiguration('output_file'),
                'output_dir': LaunchConfiguration('output_dir'),
            }],
        ),
    ])
