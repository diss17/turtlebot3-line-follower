#!/usr/bin/env python3
"""
IR Sensor Reader (GPIO version) for TurtleBot3 Line Follower.

Lee 3 sensores TCRT5000 conectados directamente a los GPIO de la Raspberry Pi
usando la salida DIGITAL (DO) de cada modulo.

Publica:
  /ir_sensors -> Int32MultiArray [left, center, right] valores 0/1

Conexiones por defecto (BCM):
  DO sensor izquierdo -> GPIO 17 (pin fisico 11)
  DO sensor centro    -> GPIO 27 (pin fisico 13)
  DO sensor derecho   -> GPIO 22 (pin fisico 15)
  VCC                 -> pin 2 (5V) o pin 1 (3.3V)
  GND                 -> pin 6 (GND)

Logica:
  - Cuando el modulo TCRT5000 detecta la linea negra, DO suele dar LOW (0).
  - Cuando esta sobre blanco/reflejante, DO suele dar HIGH (1).
  - Esto depende del modulo y de como este ajustado el potenciometro.
  - Si esta invertido, cambia el parametro 'invert' a true.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray

try:
    from gpiozero import DigitalInputDevice
    GPIO_BACKEND = 'gpiozero'
except ImportError:
    try:
        import RPi.GPIO as GPIO
        GPIO_BACKEND = 'rpi_gpio'
    except ImportError:
        GPIO_BACKEND = None


class IRSensorReaderGPIO(Node):
    def __init__(self):
        super().__init__('ir_sensor_reader')

        # Parametros
        self.declare_parameter('pin_left', 17)
        self.declare_parameter('pin_center', 27)
        self.declare_parameter('pin_right', 22)
        self.declare_parameter('publish_rate', 50.0)
        # Si true: detecta linea cuando GPIO esta en HIGH
        # Si false: detecta linea cuando GPIO esta en LOW
        self.declare_parameter('invert', False)
        # Usar pull-up interno (recomendado si el DO es open-collector)
        self.declare_parameter('pull_up', False)

        self.pin_left = self.get_parameter('pin_left').value
        self.pin_center = self.get_parameter('pin_center').value
        self.pin_right = self.get_parameter('pin_right').value
        self.publish_rate = self.get_parameter('publish_rate').value
        self.invert = self.get_parameter('invert').value
        self.pull_up = self.get_parameter('pull_up').value

        if GPIO_BACKEND is None:
            self.get_logger().error(
                'No GPIO library available. Install with: sudo apt install python3-gpiozero'
            )
            raise RuntimeError('GPIO library not available')

        # Configurar pines
        if GPIO_BACKEND == 'gpiozero':
            self.sensor_left = DigitalInputDevice(self.pin_left, pull_up=self.pull_up)
            self.sensor_center = DigitalInputDevice(self.pin_center, pull_up=self.pull_up)
            self.sensor_right = DigitalInputDevice(self.pin_right, pull_up=self.pull_up)
            self.get_logger().info('Usando backend: gpiozero')
        else:
            GPIO.setmode(GPIO.BCM)
            pud = GPIO.PUD_UP if self.pull_up else GPIO.PUD_OFF
            GPIO.setup(self.pin_left, GPIO.IN, pull_up_down=pud)
            GPIO.setup(self.pin_center, GPIO.IN, pull_up_down=pud)
            GPIO.setup(self.pin_right, GPIO.IN, pull_up_down=pud)
            self.get_logger().info('Usando backend: RPi.GPIO')

        # Publisher
        self.publisher = self.create_publisher(Int32MultiArray, '/ir_sensors', 10)

        # Debug counter
        self.publish_count = 0

        # Timer
        self.timer = self.create_timer(1.0 / self.publish_rate, self.read_sensors)

        self.get_logger().info(
            f'IR Sensor Reader GPIO iniciado (pins L={self.pin_left}, '
            f'C={self.pin_center}, R={self.pin_right}, invert={self.invert})'
        )

    def read_pin(self, sensor_or_pin):
        """Lee el estado de un pin (0 o 1)."""
        if GPIO_BACKEND == 'gpiozero':
            return 1 if sensor_or_pin.value else 0
        else:
            return GPIO.input(sensor_or_pin)

    def read_sensors(self):
        try:
            if GPIO_BACKEND == 'gpiozero':
                left = self.read_pin(self.sensor_left)
                center = self.read_pin(self.sensor_center)
                right = self.read_pin(self.sensor_right)
            else:
                left = self.read_pin(self.pin_left)
                center = self.read_pin(self.pin_center)
                right = self.read_pin(self.pin_right)

            if self.invert:
                left = 1 - left
                center = 1 - center
                right = 1 - right

            msg = Int32MultiArray()
            msg.data = [left, center, right]
            self.publisher.publish(msg)

            self.publish_count += 1
            if self.publish_count % 100 == 0:
                self.get_logger().info(f'Published {self.publish_count} msgs — values: [{left},{center},{right}]')
        except Exception as e:
            self.get_logger().error(f'Error reading sensors: {e}')

    def destroy_node(self):
        if GPIO_BACKEND == 'rpi_gpio':
            try:
                GPIO.cleanup()
            except Exception:
                pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = IRSensorReaderGPIO()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
