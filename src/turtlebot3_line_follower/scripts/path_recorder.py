#!/usr/bin/env python3
"""
Path Recorder for TurtleBot3.

Suscribe a /odom y guarda waypoints (x, y, theta) periodicamente.
Al detener el nodo, exporta a un archivo YAML.

Uso:
  ros2 run turtlebot3_line_follower path_recorder.py
  # Ctrl+C para guardar y salir
"""

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
import yaml
import math
import os


class PathRecorder(Node):
    def __init__(self):
        super().__init__('path_recorder')

        self.declare_parameter('record_interval', 0.1)
        self.declare_parameter('output_file', '')
        self.declare_parameter('output_dir', '')

        self.record_interval = self.get_parameter('record_interval').value

        output_file = self.get_parameter('output_file').value
        output_dir = self.get_parameter('output_dir').value

        if not output_dir:
            output_dir = os.path.expanduser('~')

        if not output_file:
            output_file = 'recorded_path.yaml'

        self.output_path = os.path.join(output_dir, output_file)

        self.waypoints = []
        self.current_x = 0.0
        self.current_y = 0.0
        self.current_theta = 0.0

        self.pose_sub = self.create_subscription(
            Odometry,
            '/odom',
            self.odom_callback,
            10
        )

        self.record_timer = self.create_timer(self.record_interval, self.record_waypoint)

        self.get_logger().info(f'Path Recorder started — recording to {self.output_path}')

    def odom_callback(self, msg):
        self.current_x = msg.pose.pose.position.x
        self.current_y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
        cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        self.current_theta = math.atan2(siny_cosp, cosy_cosp)

    def record_waypoint(self):
        self.waypoints.append([self.current_x, self.current_y, self.current_theta])

    def save_to_yaml(self):
        data = {'waypoints': self.waypoints}
        os.makedirs(os.path.dirname(self.output_path) or '.', exist_ok=True)
        with open(self.output_path, 'w') as f:
            yaml.dump(data, f, default_flow_style=None)
        self.get_logger().info(f'Saved {len(self.waypoints)} waypoints to {self.output_path}')

    def destroy_node(self):
        self.save_to_yaml()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = PathRecorder()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
