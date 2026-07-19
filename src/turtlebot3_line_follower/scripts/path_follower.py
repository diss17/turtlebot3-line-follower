#!/usr/bin/env python3
"""
Path Follower for TurtleBot3.

Carga un archivo YAML con waypoints [x, y, theta] grabados por path_recorder.py
y navega punto a punto con control proporcional.

Uso:
  ros2 run turtlebot3_line_follower path_follower.py --ros-args -p input_file:=/home/tb8/mi_ruta.yaml
"""

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
import yaml
import math


def normalize_angle(angle):
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle < -math.pi:
        angle += 2.0 * math.pi
    return angle


class PathFollower(Node):
    def __init__(self):
        super().__init__('path_follower')

        self.declare_parameter('input_file', '')
        self.declare_parameter('linear_speed', 0.15)
        self.declare_parameter('angular_gain', 1.5)
        self.declare_parameter('waypoint_tolerance', 0.05)
        self.declare_parameter('control_rate', 20.0)

        self.linear_speed = self.get_parameter('linear_speed').value
        self.angular_gain = self.get_parameter('angular_gain').value
        self.waypoint_tolerance = self.get_parameter('waypoint_tolerance').value
        self.control_rate = self.get_parameter('control_rate').value

        input_file = self.get_parameter('input_file').value
        if not input_file:
            self.get_logger().error('input_file parameter is required')
            raise RuntimeError('Missing input_file parameter')

        try:
            with open(input_file) as f:
                data = yaml.safe_load(f)
            self.waypoints = data['waypoints']
            self.get_logger().info(f'Loaded {len(self.waypoints)} waypoints from {input_file}')
        except Exception as e:
            self.get_logger().error(f'Failed to load waypoints: {e}')
            raise

        self.waypoint_index = 0
        self.current_x = 0.0
        self.current_y = 0.0
        self.current_theta = 0.0
        self.is_done = False

        self.pose_sub = self.create_subscription(
            Odometry,
            '/odom',
            self.odom_callback,
            10
        )

        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        self.control_timer = self.create_timer(1.0 / self.control_rate, self.control_loop)

        self.get_logger().info(
            f'Path Follower started — {len(self.waypoints)} waypoints, '
            f'speed={self.linear_speed}, gain={self.angular_gain}, tol={self.waypoint_tolerance}'
        )

    def odom_callback(self, msg):
        self.current_x = msg.pose.pose.position.x
        self.current_y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
        cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        self.current_theta = math.atan2(siny_cosp, cosy_cosp)

    def control_loop(self):
        if self.is_done or self.waypoint_index >= len(self.waypoints):
            twist = Twist()
            self.cmd_pub.publish(twist)
            if not self.is_done:
                self.is_done = True
                self.get_logger().info('All waypoints reached — stopped')
            return

        target = self.waypoints[self.waypoint_index]
        target_x, target_y = target[0], target[1]

        dx = target_x - self.current_x
        dy = target_y - self.current_y
        distance = math.sqrt(dx * dx + dy * dy)

        if distance < self.waypoint_tolerance:
            self.waypoint_index += 1
            self.get_logger().info(f'Reached waypoint {self.waypoint_index}/{len(self.waypoints)}')
            return

        target_angle = math.atan2(dy, dx)
        angle_error = normalize_angle(target_angle - self.current_theta)

        twist = Twist()
        twist.angular.z = self.angular_gain * angle_error

        if abs(angle_error) < math.radians(30):
            twist.linear.x = min(self.linear_speed, distance * 2.0)
        else:
            twist.linear.x = 0.0

        self.cmd_pub.publish(twist)

    def destroy_node(self):
        twist = Twist()
        self.cmd_pub.publish(twist)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = PathFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
