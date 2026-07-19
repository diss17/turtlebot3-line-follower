#!/usr/bin/env python3
"""
Nodo ROS2 de diagnóstico para sensores TCRT5000 (3 sensores).

Suscribe a /ir_sensors (Int32MultiArray) y muestra información visual
del estado de los 3 sensores y la acción que tomaría el seguidor de línea.

Uso:
  ros2 run turtlebot3_line_follower ir_sensor_debug_node.py
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray


class IRSensorDebugNode(Node):
    def __init__(self):
        super().__init__('ir_sensor_debug')

        self.declare_parameter('threshold', 500)
        self.threshold = self.get_parameter('threshold').value

        self.subscription = self.create_subscription(
            Int32MultiArray,
            '/ir_sensors',
            self.sensor_callback,
            10
        )

        self.count = 0
        self.get_logger().info('IR Sensor Debug Node started - watching /ir_sensors')

    def sensor_callback(self, msg):
        if len(msg.data) != 3:
            self.get_logger().warn(f'Expected 3 sensor values, got {len(msg.data)}')
            return

        self.count += 1
        left, center, right = msg.data

        l_sym = "■" if left == 1 else "□"
        c_sym = "■" if center == 1 else "□"
        r_sym = "■" if right == 1 else "□"

        states = {
            (0, 1, 0): "RECTO",
            (1, 1, 0): "IZQ suave",
            (1, 0, 0): "IZQ fuerte",
            (0, 1, 1): "DER suave",
            (0, 0, 1): "DER fuerte",
            (1, 1, 1): "INTERSECCIÓN",
            (0, 0, 0): "PERDIDA",
            (1, 0, 1): "RARO",
        }

        state = states.get((left, center, right), "?")

        if self.count % 3 == 0:
            self.get_logger().info(
                f'[{l_sym}][{c_sym}][{r_sym}]  ({left},{center},{right})  -> {state}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = IRSensorDebugNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
