#!/usr/bin/env python3
"""
Line Follower Node for TurtleBot3 Burger.

Uses 3 IR sensors to follow a line on the ground.
Subscribes to /ir_sensors (Int32MultiArray) with 3 values [left, center, right].
Publishes velocity commands to /cmd_vel.

Sensor states (1 = line detected, 0 = no line):
  [L, C, R] -> Action
  [0, 1, 0] -> Go straight (line is centered)
  [1, 1, 0] -> Turn left (line is drifting left)
  [1, 0, 0] -> Sharp turn left (line is far left)
  [0, 1, 1] -> Turn right (line is drifting right)
  [0, 0, 1] -> Sharp turn right (line is far right)
  [1, 1, 1] -> Go straight (intersection or wide line)
  [0, 0, 0] -> Lost line — enters commit turn towards last direction

State machine:
  FOLLOWING  — normal line tracking
  TURNING_L  — committed left turn (high angular, low linear)
  TURNING_R  — committed right turn (high angular, low linear)
  SEARCHING  — sweep left/right alternately when no direction known
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32MultiArray

from enum import Enum


class FollowerState(Enum):
    FOLLOWING = 0
    TURNING_L = 1
    TURNING_R = 2
    SEARCHING = 3


class LineFollower(Node):
    def __init__(self):
        super().__init__('line_follower')

        # Declare parameters
        self.declare_parameter('linear_speed', 0.10)
        self.declare_parameter('angular_speed_soft', 0.8)
        self.declare_parameter('angular_speed_hard', 2.0)
        self.declare_parameter('lost_line_speed', 0.5)
        self.declare_parameter('lost_line_timeout', 3.0)
        self.declare_parameter('slow_on_turn', True)
        self.declare_parameter('turn_linear_factor', 0.3)
        self.declare_parameter('turn_commit_angular_speed', 2.5)
        self.declare_parameter('turn_commit_linear_speed', 0.05)
        self.declare_parameter('turn_commit_timeout', 2.0)
        self.declare_parameter('search_sweep_duration', 1.5)

        # Get parameters
        self.linear_speed = self.get_parameter('linear_speed').value
        self.angular_speed_soft = self.get_parameter('angular_speed_soft').value
        self.angular_speed_hard = self.get_parameter('angular_speed_hard').value
        self.lost_line_speed = self.get_parameter('lost_line_speed').value
        self.lost_line_timeout = self.get_parameter('lost_line_timeout').value
        self.slow_on_turn = self.get_parameter('slow_on_turn').value
        self.turn_linear_factor = self.get_parameter('turn_linear_factor').value
        self.turn_commit_angular = self.get_parameter('turn_commit_angular_speed').value
        self.turn_commit_linear = self.get_parameter('turn_commit_linear_speed').value
        self.turn_commit_timeout = self.get_parameter('turn_commit_timeout').value
        self.search_sweep_duration = self.get_parameter('search_sweep_duration').value

        # State
        self.state = FollowerState.FOLLOWING
        self.last_direction = 0
        self.last_valid_state = (0, 0, 0)
        self.lost_start_time = None
        self.turn_start_time = None
        self.search_phase = 0
        self.search_sweep_start = None
        self.is_running = True

        # Publisher
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        # Subscriber
        self.ir_sub = self.create_subscription(
            Int32MultiArray,
            '/ir_sensors',
            self.sensor_callback,
            10
        )

        # Safety timer
        self.watchdog_timer = self.create_timer(0.5, self.watchdog_callback)
        self.last_sensor_time = self.get_clock().now()

        self.get_logger().info('Line Follower Node started')
        self.get_logger().info(f'  Linear speed: {self.linear_speed} m/s')
        self.get_logger().info(f'  Soft turn: {self.angular_speed_soft} rad/s')
        self.get_logger().info(f'  Hard turn: {self.angular_speed_hard} rad/s')
        self.get_logger().info(f'  Turn commit: {self.turn_commit_angular} rad/s, {self.turn_commit_linear} m/s')
        self.get_logger().info(f'  Search sweep: {self.search_sweep_duration}s per direction')

    def now_sec(self):
        t = self.get_clock().now()
        sec, nsec = t.seconds_nanoseconds()
        return sec + nsec / 1e9

    def sensor_callback(self, msg):
        if len(msg.data) != 3:
            self.get_logger().warn(f'Expected 3 sensor values, got {len(msg.data)}')
            return

        self.last_sensor_time = self.get_clock().now()
        left, center, right = msg.data[0], msg.data[1], msg.data[2]
        state_tuple = (left, center, right)
        self.get_logger().info(f'Sensor callback — [{left},{center},{right}]', throttle_duration_sec=1.0)

        # If any sensor detects line while in special states, return to FOLLOWING
        if state_tuple != (0, 0, 0) and self.state != FollowerState.FOLLOWING:
            self.state = FollowerState.FOLLOWING
            self.lost_start_time = None
            self.get_logger().info('Line reacquired — back to FOLLOWING')

        twist = Twist()
        now = self.now_sec()

        # --- State machine ---
        if self.state == FollowerState.TURNING_L:
            if center == 1:
                self.state = FollowerState.FOLLOWING
                self.get_logger().info('Left turn complete, back to FOLLOWING')
            elif self.turn_start_time and (now - self.turn_start_time) > self.turn_commit_timeout:
                self.state = FollowerState.SEARCHING
                self.search_phase = 0
                self.search_sweep_start = now
                self.get_logger().info('Turn L timeout — entering SEARCHING (phase 0)')
            else:
                twist.linear.x = self.turn_commit_linear
                twist.angular.z = +self.turn_commit_angular
                self.cmd_vel_pub.publish(twist)
                return

        elif self.state == FollowerState.TURNING_R:
            if center == 1:
                self.state = FollowerState.FOLLOWING
                self.get_logger().info('Right turn complete, back to FOLLOWING')
            elif self.turn_start_time and (now - self.turn_start_time) > self.turn_commit_timeout:
                self.state = FollowerState.SEARCHING
                self.search_phase = 0
                self.search_sweep_start = now
                self.get_logger().info('Turn R timeout — entering SEARCHING (phase 0)')
            else:
                twist.linear.x = self.turn_commit_linear
                twist.angular.z = -self.turn_commit_angular
                self.cmd_vel_pub.publish(twist)
                return

        elif self.state == FollowerState.SEARCHING:
            if self.lost_start_time is None:
                self.lost_start_time = now
            total_elapsed = now - self.lost_start_time

            if total_elapsed > self.lost_line_timeout:
                twist.linear.x = 0.0
                twist.angular.z = 0.0
                self.get_logger().warn('Line lost for too long, stopping')
                self.cmd_vel_pub.publish(twist)
                return

            phase_dirs = [1, -1, -1, 1]
            labels = ['sweep LEFT', 'RETURN to center', 'sweep RIGHT', 'RETURN to center']

            sweep_elapsed = now - self.search_sweep_start
            if sweep_elapsed > self.search_sweep_duration:
                self.search_phase = (self.search_phase + 1) % 4
                self.search_sweep_start = now
                self.get_logger().info(f'Phase {self.search_phase} — {labels[self.search_phase]}')

            twist.linear.x = 0.0
            twist.angular.z = phase_dirs[self.search_phase] * self.lost_line_speed
            self.cmd_vel_pub.publish(twist)
            return

        # --- FOLLOWING logic ---
        if state_tuple == (0, 1, 0):
            twist.linear.x = self.linear_speed
            twist.angular.z = 0.0
            self.last_direction = 0
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (1, 1, 0):
            twist.linear.x = self.linear_speed * (self.turn_linear_factor if self.slow_on_turn else 1.0)
            twist.angular.z = self.angular_speed_soft
            self.last_direction = -1
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (1, 0, 0):
            twist.linear.x = self.linear_speed * (self.turn_linear_factor if self.slow_on_turn else 1.0)
            twist.angular.z = self.angular_speed_hard
            self.last_direction = -1
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (0, 1, 1):
            twist.linear.x = self.linear_speed * (self.turn_linear_factor if self.slow_on_turn else 1.0)
            twist.angular.z = -self.angular_speed_soft
            self.last_direction = 1
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (0, 0, 1):
            twist.linear.x = self.linear_speed * (self.turn_linear_factor if self.slow_on_turn else 1.0)
            twist.angular.z = -self.angular_speed_hard
            self.last_direction = 1
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (1, 1, 1):
            twist.linear.x = self.linear_speed
            twist.angular.z = 0.0
            self.last_direction = 0
            self.last_valid_state = state_tuple
            self.lost_start_time = None

        elif state_tuple == (0, 0, 0):
            l, c, r = self.last_valid_state

            if l == 1 and r == 0:
                direction = -1
            elif l == 0 and r == 1:
                direction = 1
            else:
                direction = self.last_direction

            if direction == -1:
                self.state = FollowerState.TURNING_L
                self.turn_start_time = now
                self.lost_start_time = None
                self.get_logger().info('Lost line — entering TURNING_L')
                twist.linear.x = self.turn_commit_linear
                twist.angular.z = +self.turn_commit_angular
            elif direction == 1:
                self.state = FollowerState.TURNING_R
                self.turn_start_time = now
                self.lost_start_time = None
                self.get_logger().info('Lost line — entering TURNING_R')
                twist.linear.x = self.turn_commit_linear
                twist.angular.z = -self.turn_commit_angular
            else:
                self.state = FollowerState.SEARCHING
                self.search_phase = 0
                self.search_sweep_start = now
                self.lost_start_time = now
                self.get_logger().info('Lost line — entering SEARCHING (phase 0 — sweep LEFT)')
                twist.linear.x = 0.0
                twist.angular.z = self.lost_line_speed

        else:
            twist.linear.x = self.linear_speed * 0.5
            twist.angular.z = 0.0
            self.last_valid_state = state_tuple

        self.cmd_vel_pub.publish(twist)

    def watchdog_callback(self):
        delta = self.get_clock().now() - self.last_sensor_time
        elapsed = delta.nanoseconds / 1e9
        if elapsed > 1.0:
            twist = Twist()
            twist.linear.x = 0.0
            twist.angular.z = 0.0
            self.cmd_vel_pub.publish(twist)
            if elapsed > 2.0 and self.is_running:
                self.get_logger().warn('No sensor data received - robot stopped')
                self.is_running = False
        else:
            self.is_running = True

    def destroy_node(self):
        twist = Twist()
        self.cmd_vel_pub.publish(twist)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = LineFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
