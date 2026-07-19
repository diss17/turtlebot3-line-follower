from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    tb3_bringup_dir = get_package_share_directory('turtlebot3_bringup')

    return LaunchDescription([
        DeclareLaunchArgument(
            'input_file',
            default_value='/home/tb8/recorded_path.yaml',
            description='Input YAML file with waypoints'
        ),
        DeclareLaunchArgument(
            'linear_speed',
            default_value='0.15',
            description='Forward speed (m/s)'
        ),
        DeclareLaunchArgument(
            'angular_gain',
            default_value='1.5',
            description='Angular proportional gain'
        ),
        DeclareLaunchArgument(
            'waypoint_tolerance',
            default_value='0.05',
            description='Distance tolerance to reach waypoint (m)'
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(tb3_bringup_dir, 'launch', 'robot.launch.py')
            ),
        ),

        Node(
            package='turtlebot3_line_follower',
            executable='path_follower.py',
            name='path_follower',
            output='screen',
            parameters=[{
                'input_file': LaunchConfiguration('input_file'),
                'linear_speed': LaunchConfiguration('linear_speed'),
                'angular_gain': LaunchConfiguration('angular_gain'),
                'waypoint_tolerance': LaunchConfiguration('waypoint_tolerance'),
            }],
        ),
    ])
