#!/usr/bin/env python3
"""
Single IR Sensor Line Follower for TurtleBot3 Burger.

Usa 1 solo sensor TCRT5000 conectado a un GPIO de la Raspberry Pi.
Estrategia: el sensor se monta sobre el BORDE de la linea (no en el centro).
  - Cuando ve NEGRO  -> gira hacia un lado
  - Cuando ve BLANCO -> gira hacia el otro lado
Esto produce un movimiento en zig-zag que mantiene al robot siguiendo el borde.

Lee el GPIO, publica /ir_sensor (Int32) y /cmd_vel (Twist).

Conexion (por defecto):
  DO del sensor -> GPIO 2 (pin fisico 3)
  VCC           -> 5V (pin 2) o 3.3V (pin 1)
  GND           -> GND (pin 6)
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32
from geometry_msgs.msg import Twist

try:
    from gpiozero import DigitalInputDevice
    GPIO_OK = True
except ImportError:
    GPIO_OK = False


class SingleSensorLineFollower(Node):
    def __init__(self):
        super().__init__('single_sensor_line_follower')

        # Parametros
        self.declare_parameter('pin', 2)
        self.declare_parameter('linear_speed', 0.08)       # m/s
        self.declare_parameter('angular_speed', 0.8)       # rad/s
        self.declare_parameter('publish_rate', 30.0)       # Hz
        # Si invert = false: HIGH (1) = sobre blanco, LOW (0) = sobre linea negra
        # Si invert = true: al reves
        self.declare_parameter('invert', False)
        # Lado del borde:
        #   'left'  -> sensor montado al lado izquierdo de la linea
        #   'right' -> sensor montado al lado derecho de la linea
        self.declare_parameter('edge_side', 'right')

        self.pin = self.get_parameter('pin').value
        self.linear_speed = self.get_parameter('linear_speed').value
        self.angular_speed = self.get_parameter('angular_speed').value
        self.publish_rate = self.get_parameter('publish_rate').value
        self.invert = self.get_parameter('invert').value
        self.edge_side = self.get_parameter('edge_side').value.lower()

        if not GPIO_OK:
            self.get_logger().error(
                'gpiozero no disponible. Instala con: sudo apt install python3-gpiozero'
            )
            raise RuntimeError('gpiozero missing')

        self.sensor = DigitalInputDevice(self.pin)

        # Publishers
        self.pub_sensor = self.create_publisher(Int32, '/ir_sensor', 10)
        self.pub_cmd = self.create_publisher(Twist, '/cmd_vel', 10)

        # Timer
        self.timer = self.create_timer(1.0 / self.publish_rate, self.loop)

        self.get_logger().info(
            f'Single sensor line follower iniciado '
            f'(pin={self.pin}, edge_side={self.edge_side}, invert={self.invert})'
        )

    def loop(self):
        # Lectura cruda del GPIO
        raw = 1 if self.sensor.value else 0

        # Aplicar inversion si hace falta
        # 'line_detected' = 1 cuando estamos sobre la linea negra
        if self.invert:
            line_detected = raw
        else:
            line_detected = 1 - raw  # logica por defecto: LOW = linea

        # Publicar estado del sensor
        sensor_msg = Int32()
        sensor_msg.data = line_detected
        self.pub_sensor.publish(sensor_msg)

        # Calcular cmd_vel segun estrategia de borde
        cmd = Twist()
        cmd.linear.x = self.linear_speed

        # Si el sensor esta del lado DERECHO del borde:
        #   - sobre la linea (1) -> giramos a la izquierda (alejarnos)
        #   - fuera (0)          -> giramos a la derecha (volver al borde)
        # Si el sensor esta del lado IZQUIERDO del borde:
        #   - es al reves
        if self.edge_side == 'right':
            if line_detected == 1:
                cmd.angular.z = +self.angular_speed   # girar izq
            else:
                cmd.angular.z = -self.angular_speed   # girar der
        else:  # 'left'
            if line_detected == 1:
                cmd.angular.z = -self.angular_speed
            else:
                cmd.angular.z = +self.angular_speed

        self.pub_cmd.publish(cmd)

    def destroy_node(self):
        # Detener el robot al apagar
        try:
            stop = Twist()
            self.pub_cmd.publish(stop)
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = SingleSensorLineFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
