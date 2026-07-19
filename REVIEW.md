# Review del Proyecto: `turtlebot3_line_follower`

Paquete ROS2 para seguimiento de línea con TurtleBot3 Burger usando sensores IR TCRT5000.

---

## Estructura del Proyecto

```
turtlebot3_line_follower/
├── config/
│   └── line_follower_params.yaml
├── firmware/
│   ├── firmware.ino
│   └── platformio.ini
├── launch/
│   ├── line_follower.launch.py
│   └── bringup_line_follower.launch.py
├── scripts/
│   ├── line_follower_node.py
│   ├── ir_sensor_reader.py
│   ├── ir_sensor_reader_gpio.py
│   ├── single_sensor_follower.py
│   ├── ir_sensor_debug.py
│   └── ir_sensor_debug_node.py
├── turtlebot3_line_follower/
│   └── __init__.py
├── CMakeLists.txt
├── package.xml
└── README.md
```

---

## Scripts

### 1. `scripts/line_follower_node.py` — Nodo principal de control

Es el cerebro del seguidor de línea. Se suscribe a `/ir_sensors` (3 valores binarios `[L, C, R]`) y publica comandos de velocidad en `/cmd_vel`.

**Lógica de decisión:**

| Izq | Centro | Der | Acción |
|-----|--------|-----|--------|
| 0 | 1 | 0 | Recto |
| 1 | 1 | 0 | Giro suave izquierda |
| 1 | 0 | 0 | Giro fuerte izquierda |
| 0 | 1 | 1 | Giro suave derecha |
| 0 | 0 | 1 | Giro fuerte derecha |
| 1 | 1 | 1 | Recto (intersección) |
| 0 | 0 | 0 | Búsqueda (última dirección conocida) |

**Seguridad:** Incluye un watchdog que detiene el robot si no recibe datos de sensores en >1s.

**Parámetros configurables:** Velocidades lineal/angular, timeout de pérdida de línea, reducción de velocidad en giros.

---

### 2. `scripts/ir_sensor_reader.py` — Lector de sensores por serial (OpenCR)

Lee datos de 3 sensores TCRT5000 conectados a la OpenCR vía serial (`/dev/ttyACM0`).

**Topics que publica:**

| Topic | Tipo | Descripción |
|-------|------|-------------|
| `/ir_sensors` | `Int32MultiArray` | Valores binarios [L, C, R] (0/1) |
| `/ir_sensors_raw` | `Int32MultiArray` | Valores analógicos crudos (0-4095) |

**Funcionamiento:** Un hilo en background lee líneas CSV del puerto serial, aplica un threshold con lógica `active_low` y publica ambos topics.

---

### 3. `scripts/ir_sensor_reader_gpio.py` — Lector de sensores por GPIO (Raspberry Pi)

Alternativa al anterior. Lee la salida **digital** (DO) de los sensores directamente desde los GPIO de la Raspberry Pi.

**Conexiones por defecto (BCM):**

| Sensor | GPIO | Pin físico |
|--------|------|------------|
| Izquierdo | 17 | 11 |
| Centro | 27 | 13 |
| Derecho | 22 | 15 |

**Backends soportados:** `gpiozero` (preferido) y `RPi.GPIO` (fallback automático).

**Publica:** Solo `/ir_sensors` (binario).

**Parámetros:** Pines, frecuencia de publicación, inversión lógica, pull-up interno.

---

### 4. `scripts/single_sensor_follower.py` — Seguidor con 1 solo sensor

Variante simplificada que usa **1 solo sensor** montado en el borde de la línea. Sigue la línea con estrategia de zig-zag (borde).

**Lógica:**
- Si detecta línea → gira hacia un lado
- Si no detecta → gira hacia el otro
- El lado depende del parámetro `edge_side` (`left` o `right`)

**Conexión:** Directo a GPIO de Raspberry Pi (BCM 2 por defecto).

**Publica:** `/ir_sensor` (Int32) y `/cmd_vel` (Twist).

---

### 5. `scripts/ir_sensor_debug.py` — Herramienta de diagnóstico standalone

Script **independiente** (no es nodo ROS2) para calibrar sensores en campo.

**Funcionalidades:**
- Se conecta por serial a la OpenCR (envía `'R'` para solicitar lectura)
- Barras visuales de valores analógicos por sensor
- Diagrama ASCII del robot con estado de sensores en tiempo real
- Diagnóstico de la acción que tomaría el robot
- Rangos min/max observados y threshold sugerido automáticamente

**Uso:**
```bash
python3 ir_sensor_debug.py /dev/ttyACM0
```

---

### 6. `scripts/ir_sensor_debug_node.py` — Nodo ROS2 de diagnóstico

Nodo ROS2 que debería suscribirse a datos de sensores y mostrar información visual en terminal.

> **BUG CRÍTICO:** Este nodo tiene errores que causan crash inmediato. Ver sección de problemas.

---

## Launch Files

### 7. `launch/line_follower.launch.py`

Lanza solo el seguidor de línea:
- `ir_sensor_reader.py` — lectura de sensores
- `line_follower_node.py` — control del robot

Carga parámetros desde `line_follower_params.yaml`.

> **Nota:** Declara un argumento `use_sim` que nunca se usa (código muerto).

**Uso:**
```bash
ros2 launch turtlebot3_line_follower line_follower.launch.py
```

### 8. `launch/bringup_line_follower.launch.py`

Launch completo "todo en uno":
- Incluye `robot.launch.py` de `turtlebot3_bringup` (arranque del TurtleBot3)
- Lanza `ir_sensor_reader.py` + `line_follower_node.py`

**Uso:**
```bash
ros2 launch turtlebot3_line_follower bringup_line_follower.launch.py
```

---

## Firmware

### 9. `firmware/firmware.ino`

Firmware Arduino para la placa OpenCR.

**Funcionalidad:**
- Lee 3 pines analógicos (A0, A1, A2) con ADC de 12 bits (0-4095)
- Stream CSV a ~100Hz por puerto serial: `"<izq>,<centro>,<der>\n"`
- Promedio de 4 muestras por lectura para reducir ruido
- Comandos seriales opcionales: `'R'` (lectura inmediata), `'D'` (toggle stream)

**Nota importante:** Usar divisor de voltaje (1kΩ + 2kΩ) en la salida AO de cada sensor para no exceder los 3.3V del ADC de la OpenCR.

### 10. `firmware/platformio.ini`

Configuración PlatformIO para compilar y flashear el firmware.

| Campo | Valor |
|-------|-------|
| Platform | `atmelsam` |
| Board | `opencr` |
| Framework | `arduino` |
| Upload port | `COM7` (hardcodeado) |

---

## Configuración

### 11. `config/line_follower_params.yaml`

Parámetros ajustables organizados en dos secciones:

**ir_sensor_reader:**

| Parámetro | Descripción | Default |
|-----------|-------------|---------|
| `serial_port` | Puerto serial del OpenCR | `/dev/ttyACM0` |
| `baud_rate` | Velocidad de comunicación | `115200` |
| `threshold` | Umbral analógico para detectar línea | `500` |
| `active_low` | `true` si valor bajo = línea detectada | `true` |

**line_follower:**

| Parámetro | Descripción | Default |
|-----------|-------------|---------|
| `linear_speed` | Velocidad hacia adelante (m/s) | `0.15` |
| `angular_speed_soft` | Giro suave (rad/s) | `0.8` |
| `angular_speed_hard` | Giro brusco (rad/s) | `1.5` |
| `lost_line_speed` | Velocidad de búsqueda (rad/s) | `0.5` |
| `lost_line_timeout` | Tiempo antes de parar (s) | `3.0` |
| `slow_on_turn` | Reducir velocidad en giros | `true` |
| `turn_linear_factor` | Factor de reducción en giros | `0.5` |

---

## Problemas Encontrados

| Severidad | Archivo | Línea | Problema |
|-----------|---------|-------|----------|
| **CRÍTICO** | `ir_sensor_debug_node.py` | 55-58 | Variables `left`, `center`, `right`, `l_sym`, `c_sym`, `r_sym` nunca se definen — crash inmediato al recibir un mensaje |
| **CRÍTICO** | `ir_sensor_debug_node.py` | 24 | Suscrito a `/ir_sensor` (`Int32`) en vez de `/ir_sensors` (`Int32MultiArray`) — inconsistente con el resto del proyecto |
| Menor | `line_follower.launch.py` | 16-19 | Argumento `use_sim` declarado pero nunca utilizado (código muerto) |
| Menor | `platformio.ini` | 5 | Puerto `COM7` hardcodeado — debería ser configurable o documentado |
| Menor | `line_follower_node.py` | 129 | `lost_time` incrementado con valor fijo `0.02s` en vez de usar el reloj del nodo (aproximación imprecisa) |

### Detalle del bug en `ir_sensor_debug_node.py`

El callback `sensor_callback` recibe un mensaje de tipo `Int32` (un solo valor entero), pero en las líneas 55-58 intenta acceder a variables `left`, `center`, `right` que no existen en el scope. El código parece haber sido copiado de un contexto donde se procesaban 3 sensores pero nunca se adaptó correctamente.

```python
# Línea 55-58 — VARIABLES NO DEFINIDAS
state = states.get((left, center, right), "?")    # NameError
self.get_logger().info(
    f'[{l_sym}][{c_sym}][{r_sym}]  ({left},{center},{right})  -> {state}'  # NameError
)
```

**Fix sugerido:** Suscribirse a `/ir_sensors` (`Int32MultiArray`) y extraer los 3 valores de `msg.data`, o bien adaptar la lógica para un solo sensor.

---

## Flujo de Datos

```
┌──────────────┐     Serial CSV      ┌─────────────────────┐
│   OpenCR     │ ──────────────────> │  ir_sensor_reader   │
│  (firmware)  │   /dev/ttyACM0      │                     │
│  A0, A1, A2 │                      │  threshold + logic  │
└──────────────┘                      └────────┬────────────┘
                                               │
                                    /ir_sensors (Int32MultiArray)
                                    /ir_sensors_raw (Int32MultiArray)
                                               │
                                               ▼
                                        ┌──────────────────┐
                                        │ line_follower_node│
                                        │                  │
                                        │  L   C   R       │
                                        │  [0, 1, 0] →     │
                                        │  decisión →      │
                                        │  cmd_vel         │
                                        └────────┬─────────┘
                                                 │
                                          /cmd_vel (Twist)
                                                 │
                                                 ▼
                                        ┌──────────────────┐
                                        │   TurtleBot3     │
                                        │   Motores        │
                                        └──────────────────┘
```

---

## Arquitectura de Nodos (alternativas)

### Opción A: Sensores vía OpenCR (serial)
```
firmware.ino → ir_sensor_reader.py → line_follower_node.py → /cmd_vel
```

### Opción B: Sensores vía GPIO (Raspberry Pi)
```
ir_sensor_reader_gpio.py → line_follower_node.py → /cmd_vel
```

### Opción C: Sensor único (minimalista)
```
single_sensor_follower.py → /cmd_vel  (lee GPIO y controla directamente)
```
