#!/usr/bin/env python3
"""
Diagnóstico de sensores TCRT5000 para TurtleBot3 Line Follower.

Ejecuta este script para verificar que los 3 sensores IR funcionan correctamente.
Muestra en tiempo real los valores analógicos y el estado digital de cada sensor.

Uso:
  python3 ir_sensor_debug.py [puerto_serial]

  Ejemplo:
    python3 ir_sensor_debug.py /dev/ttyACM0
    python3 ir_sensor_debug.py COM3   (Windows)
"""

import sys
import time
import serial

# Configuración por defecto
DEFAULT_PORT = '/dev/ttyACM0'
BAUD_RATE = 115200
THRESHOLD = 500  # Ajustar según tus sensores


def print_header():
    print("\033[2J\033[H")  # Clear screen
    print("=" * 60)
    print("  DIAGNÓSTICO SENSORES TCRT5000 - TurtleBot3 Line Follower")
    print("=" * 60)
    print()
    print("  Conexiones esperadas:")
    print("    Sensor Izquierdo -> A0")
    print("    Sensor Centro    -> A1")
    print("    Sensor Derecho   -> A2")
    print()
    print(f"  Threshold actual: {THRESHOLD}")
    print("  (Valor < threshold = LÍNEA DETECTADA)")
    print()
    print("-" * 60)


def visualize_sensor(name, value, threshold):
    """Genera una barra visual para el valor del sensor."""
    max_val = 1023
    bar_width = 30
    filled = int((value / max_val) * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)

    detected = value < threshold
    status = "\033[92m● LÍNEA\033[0m" if detected else "\033[91m○ PISO \033[0m"

    return f"  {name:12s} [{bar}] {value:4d}  {status}"


def print_sensor_diagram(left_det, center_det, right_det):
    """Muestra diagrama ASCII del robot con estado de sensores."""
    l = "\033[92m[■]\033[0m" if left_det else "\033[91m[□]\033[0m"
    c = "\033[92m[■]\033[0m" if center_det else "\033[91m[□]\033[0m"
    r = "\033[92m[■]\033[0m" if right_det else "\033[91m[□]\033[0m"

    print()
    print("  Vista del robot (frente arriba):")
    print(f"        ┌───────────────┐")
    print(f"        │  {l} {c} {r}  │")
    print(f"        │               │")
    print(f"        │   TurtleBot3  │")
    print(f"        └───────────────┘")
    print()
    print("  \033[92m■ = Detecta línea\033[0m   \033[91m□ = No detecta\033[0m")


def diagnose_state(left, center, right):
    """Muestra el estado lógico y la acción que tomaría el robot."""
    l = 1 if left < THRESHOLD else 0
    c = 1 if center < THRESHOLD else 0
    r = 1 if right < THRESHOLD else 0

    states = {
        (0, 1, 0): ("→ RECTO", "Línea centrada"),
        (1, 1, 0): ("↰ GIRO SUAVE IZQ", "Línea desviándose a la izquierda"),
        (1, 0, 0): ("⟲ GIRO FUERTE IZQ", "Línea muy a la izquierda"),
        (0, 1, 1): ("↱ GIRO SUAVE DER", "Línea desviándose a la derecha"),
        (0, 0, 1): ("⟳ GIRO FUERTE DER", "Línea muy a la derecha"),
        (1, 1, 1): ("→ RECTO (intersección)", "Todos los sensores detectan"),
        (0, 0, 0): ("⚠ LÍNEA PERDIDA", "Ningún sensor detecta - BUSCAR"),
        (1, 0, 1): ("? ESTADO RARO", "Solo lados detectan - verificar montaje"),
    }

    state = states.get((l, c, r), ("? DESCONOCIDO", ""))
    print(f"\n  Estado: [{l}, {c}, {r}]  ->  {state[0]}")
    print(f"  {state[1]}")

    return l, c, r


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PORT

    print(f"\nConectando a {port} @ {BAUD_RATE} baud...")

    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
        time.sleep(2)  # Esperar a que OpenCR reinicie
        print(f"✓ Conectado a {port}")
    except serial.SerialException as e:
        print(f"\n\033[91mERROR: No se puede conectar a {port}\033[0m")
        print(f"  {e}")
        print()
        print("Soluciones:")
        print("  1. Verifica que el OpenCR está conectado: ls /dev/ttyACM*")
        print("  2. Verifica permisos: sudo chmod 666 /dev/ttyACM0")
        print("  3. Agrega tu usuario al grupo dialout: sudo usermod -aG dialout $USER")
        print("  4. En Windows usa COM3, COM4, etc.")
        sys.exit(1)

    print("\nIniciando lectura de sensores... (Ctrl+C para salir)\n")
    time.sleep(1)

    # Flush buffer
    ser.reset_input_buffer()

    read_count = 0
    error_count = 0
    min_values = [1023, 1023, 1023]
    max_values = [0, 0, 0]

    try:
        while True:
            try:
                # Solicitar lectura
                ser.write(b'R')
                line = ser.readline().decode('utf-8').strip()

                if not line:
                    error_count += 1
                    if error_count > 10:
                        print("\033[91m  ⚠ Sin respuesta del OpenCR - verifica firmware\033[0m")
                    time.sleep(0.1)
                    continue

                values = [int(v) for v in line.split(',')]
                if len(values) != 3:
                    error_count += 1
                    continue

                read_count += 1
                left, center, right = values

                # Actualizar min/max
                for i, v in enumerate(values):
                    min_values[i] = min(min_values[i], v)
                    max_values[i] = max(max_values[i], v)

                # Mostrar información
                print_header()
                print(f"  Lecturas: {read_count}  |  Errores: {error_count}")
                print()
                print(visualize_sensor("IZQUIERDO", left, THRESHOLD))
                print(visualize_sensor("CENTRO", center, THRESHOLD))
                print(visualize_sensor("DERECHO", right, THRESHOLD))

                l_det = left < THRESHOLD
                c_det = center < THRESHOLD
                r_det = right < THRESHOLD
                print_sensor_diagram(l_det, c_det, r_det)
                diagnose_state(left, center, right)

                # Mostrar rangos observados
                print()
                print("-" * 60)
                print("  Rangos observados (min - max):")
                print(f"    Izquierdo: {min_values[0]:4d} - {max_values[0]:4d}")
                print(f"    Centro:    {min_values[1]:4d} - {max_values[1]:4d}")
                print(f"    Derecho:   {min_values[2]:4d} - {max_values[2]:4d}")
                print()

                # Sugerencia de threshold
                all_min = min(min_values)
                all_max = max(max_values)
                if all_max - all_min > 100:
                    suggested = (all_min + all_max) // 2
                    print(f"  💡 Threshold sugerido: {suggested}")
                    print(f"     (basado en rango {all_min}-{all_max})")

                print()
                print("  [Ctrl+C para salir]")

                time.sleep(0.05)  # 20 Hz refresh

            except ValueError:
                error_count += 1
                continue

    except KeyboardInterrupt:
        print("\n\n  Detenido por el usuario.")
        print(f"  Total lecturas: {read_count}")
        print(f"  Total errores: {error_count}")
        if read_count > 0:
            print(f"\n  Resumen de calibración:")
            print(f"    Izquierdo: {min_values[0]:4d} - {max_values[0]:4d}")
            print(f"    Centro:    {min_values[1]:4d} - {max_values[1]:4d}")
            print(f"    Derecho:   {min_values[2]:4d} - {max_values[2]:4d}")
            all_min = min(min_values)
            all_max = max(max_values)
            if all_max - all_min > 100:
                print(f"\n    Threshold recomendado: {(all_min + all_max) // 2}")
        print()
    finally:
        ser.close()


if __name__ == '__main__':
    main()
