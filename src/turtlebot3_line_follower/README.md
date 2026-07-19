# TurtleBot3 Line Follower - Seguidor de Línea

## Descripción

Paquete ROS2 para seguimiento de línea con TurtleBot3 Burger usando 3 sensores infrarrojos (IR).

## Hardware Necesario

- TurtleBot3 Burger
- 3 sensores infrarrojos (recomendado: TCRT5000 o similar)
- Cables dupont (jumper wires)
- Pista con línea negra sobre superficie blanca (o viceversa)

## Conexión de Sensores IR al OpenCR

```
Sensor Izquierdo  -> A0 (OpenCR)
Sensor Centro     -> A1 (OpenCR)  
Sensor Derecho    -> A2 (OpenCR)
VCC (todos)       -> 5V (OpenCR)
GND (todos)       -> GND (OpenCR)
```

### Disposición física de sensores (vista desde arriba):

```
        Frente del robot
    ┌─────────────────────┐
    │   [L]   [C]   [R]  │  <- sensores IR
    │                     │
    │     TurtleBot3      │
    │      Burger         │
    │                     │
    └─────────────────────┘
```

Los sensores deben estar montados a ~5-15mm del suelo, separados ~2-3cm entre sí.

## Estructura del Proyecto

```
turtlebot3_line_follower/
├── config/
│   └── line_follower_params.yaml    # Parámetros ajustables
├── firmware/
│   └── opencr_ir_sensors.ino        # Firmware para OpenCR
├── launch/
│   ├── line_follower.launch.py      # Solo el seguidor de línea
│   └── bringup_line_follower.launch.py  # Bringup completo + seguidor
├── scripts/
│   ├── ir_sensor_reader.py          # Nodo lector de sensores IR
│   └── line_follower_node.py        # Nodo principal de control
├── turtlebot3_line_follower/
│   └── __init__.py
├── CMakeLists.txt
├── package.xml
└── README.md
```

## Instalación

### 1. Cargar firmware en OpenCR

1. Abre el Arduino IDE
2. Selecciona la placa OpenCR
3. Abre `firmware/opencr_ir_sensors.ino`
4. Sube el sketch al OpenCR

**IMPORTANTE**: Si ya usas el firmware estándar de TurtleBot3, necesitarás modificarlo para agregar la lectura de sensores. El firmware proporcionado es un ejemplo independiente.

### 2. Compilar el paquete ROS2

```bash
# En tu workspace de ROS2 (ej: ~/turtlebot3_ws)
cd ~/turtlebot3_ws
colcon build --packages-select turtlebot3_line_follower
source install/setup.bash
```

### 3. Dependencias Python

```bash
pip3 install pyserial
```

## Uso

### Opción A: Solo el seguidor de línea (si ya tienes el bringup corriendo)

```bash
# Terminal 1: Bringup del TurtleBot3 (si no está corriendo)
ros2 launch turtlebot3_bringup robot.launch.py

# Terminal 2: Line follower
ros2 launch turtlebot3_line_follower line_follower.launch.py
```

### Opción B: Todo junto

```bash
ros2 launch turtlebot3_line_follower bringup_line_follower.launch.py
```

## Calibración

### 1. Verificar lecturas de sensores

```bash
# Ver datos crudos de los sensores
ros2 topic echo /ir_sensors
```

Coloca el robot sobre la línea y luego fuera de ella. Observa los valores para ajustar el `threshold` en `config/line_follower_params.yaml`.

### 2. Ajustar parámetros

Edita `config/line_follower_params.yaml`:

| Parámetro | Descripción | Valor por defecto |
|-----------|-------------|-------------------|
| `threshold` | Umbral analógico para detectar línea | 500 |
| `active_low` | `true` si valor bajo = línea | true |
| `linear_speed` | Velocidad hacia adelante (m/s) | 0.15 |
| `angular_speed_soft` | Giro suave (rad/s) | 0.8 |
| `angular_speed_hard` | Giro brusco (rad/s) | 1.5 |
| `lost_line_speed` | Velocidad de búsqueda (rad/s) | 0.5 |
| `lost_line_timeout` | Tiempo antes de parar (s) | 3.0 |

### 3. Tips de calibración

1. **Empieza lento**: Reduce `linear_speed` a 0.08 para las primeras pruebas
2. **Ajusta el threshold**: Los valores dependen de tu superficie y sensores
3. **Curvas cerradas**: Aumenta `angular_speed_hard` si no logra seguir curvas
4. **Intersecciones**: El estado [1,1,1] va recto - modifica si necesitas otro comportamiento

## Lógica de Decisión

| Izq | Centro | Der | Acción |
|-----|--------|-----|--------|
| 0 | 1 | 0 | Recto |
| 1 | 1 | 0 | Giro suave izquierda |
| 1 | 0 | 0 | Giro brusco izquierda |
| 0 | 1 | 1 | Giro suave derecha |
| 0 | 0 | 1 | Giro brusco derecha |
| 1 | 1 | 1 | Recto (intersección) |
| 0 | 0 | 0 | Búsqueda (última dirección) |

## Topics ROS2

| Topic | Tipo | Descripción |
|-------|------|-------------|
| `/ir_sensors` | `std_msgs/Int32MultiArray` | Datos de sensores [L, C, R] |
| `/cmd_vel` | `geometry_msgs/Twist` | Comandos de velocidad |

## Solución de Problemas

### El robot no se mueve
- Verifica que el OpenCR está conectado: `ls /dev/ttyACM*`
- Verifica el topic: `ros2 topic echo /ir_sensors`
- Revisa que `turtlebot3_bringup` está corriendo

### El robot se desvía constantemente
- Calibra el `threshold` para tus sensores
- Verifica que los sensores están centrados y a la misma altura
- Aumenta `angular_speed_soft`

### El robot pierde la línea en curvas
- Reduce `linear_speed`
- Aumenta `angular_speed_hard`
- Verifica la separación entre sensores

### Sensores dan lecturas incorrectas
- Verifica la distancia sensor-suelo (5-15mm ideal)
- Limpia los sensores
- Verifica que `active_low` coincide con tu tipo de sensor

## Creación de la Pista

### Materiales recomendados:
- **Superficie**: Cartulina blanca, papel bond, o superficie clara
- **Línea**: Cinta eléctrica negra (19mm ancho) o cinta aislante

### Especificaciones de la pista:
- Ancho de línea: 18-25mm
- Radio mínimo de curva: 15cm (para velocidad 0.15 m/s)
- Superficie contrastante (blanco mate ideal)
- Evitar superficies brillantes/reflectantes

## Licencia

Apache 2.0
