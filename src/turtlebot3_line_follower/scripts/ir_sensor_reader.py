#!/usr/bin/env python3
"""
IR Sensor Reader Node for TurtleBot3 Line Follower.

Lee el stream continuo del firmware de la OpenCR (3 sensores TCRT5000 en A0, A1, A2).

Publica dos topics:
  /ir_sensors     -> Int32MultiArray [left, center, right] valores binarios (0/1)
  /ir_sensors_raw -> Int32MultiArray [left, center, right] valores crudos (0-4095)

Layout (vista desde arriba, frente del robot):
  A0 = Izquierdo
  A1 = Centro
  A2 = Derecho

Con active_low = true: valor BAJO = línea negra detectada.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray
import serial
import threading


class IRSensorReader(Node):
    def __init__(self):
        super().__init__('ir_sensor_reader')

        # Parameters
        self.declare_parameter('serial_port', '/dev/ttyACM0')
        self.declare_parameter('baud_rate', 115200)
        self.declare_parameter('threshold', 1500)
        self.declare_parameter('active_low', True)

        self.serial_port = self.get_parameter('serial_port').value
        self.baud_rate = self.get_parameter('baud_rate').value
        self.threshold = self.get_parameter('threshold').value
        self.active_low = self.get_parameter('active_low').value

        # Publishers
        self.pub_bin = self.create_publisher(Int32MultiArray, '/ir_sensors', 10)
        self.pub_raw = self.create_publisher(Int32MultiArray, '/ir_sensors_raw', 10)

        # Conexión serial
        try:
            self.serial_conn = serial.Serial(self.serial_port, self.baud_rate, timeout=1.0)
            self.get_logger().info(f'Connected to OpenCR on {self.serial_port}')
        except serial.SerialException as e:
            self.get_logger().error(f'Failed to connect to serial port: {e}')
            self.serial_conn = None
            return

        # Hilo lector del stream serial
        self.running = True
        self.reader_thread = threading.Thread(target=self.read_loop, daemon=True)
        self.reader_thread.start()

        self.get_logger().info(
            f'IR Sensor Reader iniciado (threshold={self.threshold}, active_low={self.active_low})'
        )

    def read_loop(self):
        """Lee continuamente líneas CSV desde la OpenCR y publica."""
        while self.running and self.serial_conn and self.serial_conn.is_open:
            try:
                raw_line = self.serial_conn.readline()
                if not raw_line:
                    continue
                line = raw_line.decode('utf-8', errors='ignore').strip()
                if not line or line.startswith('#'):
                    continue

                parts = line.split(',')
                if len(parts) != 3:
                    continue

                try:
                    values = [int(p) for p in parts]
                except ValueError:
                    continue

                # Publicar valores crudos
                raw_msg = Int32MultiArray()
                raw_msg.data = values
                self.pub_raw.publish(raw_msg)

                # Publicar valores binarios según threshold
                bin_msg = Int32MultiArray()
                if self.active_low:
                    bin_msg.data = [1 if v < self.threshold else 0 for v in values]
                else:
                    bin_msg.data = [1 if v > self.threshold else 0 for v in values]
                self.pub_bin.publish(bin_msg)

            except Exception as e:
                self.get_logger().warn(f'Error leyendo serial: {e}')

    def destroy_node(self):
        self.running = False
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = IRSensorReader()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
