---
marp: true
theme: default
paginate: true
size: 16:9
header: 'TurtleBot3 Line Follower · ROS2'
footer: 'Presentación técnica · Julio 2026'
style: |
  section {
    font-size: 26px;
    background: #0d1117;
    color: #e6edf3;
  }
  h1 { color: #3fb950; }
  h2 {
    color: #3fb950;
    border-left: 5px solid #2ea043;
    padding-left: 12px;
    padding-bottom: 4px;
    border-bottom: 1px solid #238636;
    font-size: 1.15em;
  }
  h3 {
    margin-top: 0.4em;
    margin-bottom: 0.15em;
    font-size: 1.0em;
    color: #7ee787;
  }
  table { font-size: 18px; width: 100%; border-collapse: collapse; }
  th {
    background: #2ea043;
    color: #ffffff;
    border: 1px solid #3fb950;
  }
  tr:nth-child(odd) { background: #161b22; }
  tr:nth-child(even) { background: #6e7681; }
  tr:nth-child(even) td { color: #0d1117; }
  tr:nth-child(even) td strong { color: #0d1117; }
  td, th {
    padding: 4px 8px;
    border: 1px solid #30363d;
    color: #f0f6fc;
  }
  code {
    background: #161b22;
    color: #e6edf3;
    padding: 1px 4px;
    border-radius: 3px;
    border: 1px solid #30363d;
  }
  pre {
    font-size: 14px;
    line-height: 1.3;
    background: #161b22;
    border: 1px solid #30363d;
  }
  pre code {
    background: transparent;
    border: none;
  }
  ul, ol { margin-top: 0.2em; margin-bottom: 0.2em; }
  li { margin-bottom: 0.1em; }
  p { margin-top: 0.3em; margin-bottom: 0.3em; }
  a { color: #58a6ff; }
  strong { color: #e6edf3; }
  header, footer { color: #8b949e; }
  section::after { color: #8b949e; }
  section.lead { text-align: center; }
  .demo { background: #161b22; color: #e6edf3; }
  .demo h2 {
    color: #ffd166;
    border-left-color: #ffd166;
  }
---

<!-- _class: lead -->

# Seguidor de Línea con TurtleBot3 Burger
## Implementación en ROS2 con sensores IR TCRT5000 por GPIO

**Equipo de Robótica** · Julio 2026

<!-- speaker notes -->
<!--
Slide de portada: saludar, presentar al equipo y el objetivo de la charla.
Mencionar que tendremos una demostración en video al final para verificar el funcionamiento.
-->

---

## Problema y objetivo

**Problema**: Programar un robot móvil autónomo que siga una línea negra trazada en el suelo.

**Objetivo**: Implementar un paquete ROS2 que, usando 3 sensores IR TCRT5000 conectados a una Raspberry Pi, permita al TurtleBot3 Burger seguir líneas rectas, curvas suaves y esquinas de 90° sin perderse.

**Logro**: El seguidor de línea **está funcionando** — lo veremos en video.

<!-- speaker notes: introducción general -->

---

## Hardware utilizado

| Componente | Rol |
|---|---|
| **TurtleBot3 Burger** | Plataforma móvil diferencial con ROS2 (Dynamixel + LDS) |
| **Raspberry Pi** (a bordo) | Ejecuta los nodos ROS2 y lee los GPIO |
| **3 × TCRT5000** | Sensores IR con salida digital (DO) |
| Pines GPIO 17 / 27 / 22 | Lectura de los 3 sensores (BCM) |

**Conexiones** (pin físico / BCM):

| Sensor | GPIO | Pin físico |
|---|---|---|
| Izquierdo | 17 | 11 |
| Centro | 27 | 13 |
| Derecho | 22 | 15 |

**Nota**: los TCRT5000 se conectaron directamente a la Raspberry Pi (no se usó la OpenCR).

<!-- speaker notes
Hardware clave:
- Sensores TCRT5000 con salida digital DO (no usar los pines analógicos AO).
- Se eligió GPIO frente a OpenCR/serial para simplificar cableado y reducir latencia.
- Lógica active-low: LOW = detecta línea negra (comportamiento típico del módulo).
-->

---

## Arquitectura ROS2

```
┌──────────────┐   GPIO 17/27/22   ┌──────────────────┐
│ 3× TCRT5000  │ ────────────────> │ ir_sensor_reader │
│ (izq,cen,der)│    (salida DO)    │ _gpio.py (50Hz)  │
└──────────────┘                   └────────┬─────────┘
                                            │
                               /ir_sensors (Int32MultiArray)
                                            │
                                            ▼
                               ┌──────────────────────┐
                               │ line_follower_node   │
                               │ (máquina de estados) │
                               └──────────┬───────────┘
                                          │
                                   /cmd_vel (Twist)
                                          │
                                          ▼
                               ┌──────────────────────┐
                               │  TurtleBot3 Motores  │
                               └──────────────────────┘
```

Topics: `/ir_sensors` · `/cmd_vel` · (opcional) `/odom` para path recorder.

<!-- speaker notes
Arquitectura limpia y modular:
- `ir_sensor_reader_gpio.py` lee los 3 DO a 50Hz y publica Int32MultiArray [L, C, R] en /ir_sensors.
- `line_follower_node.py` suscrito a /ir_sensors, decide acción y publica Twist en /cmd_vel.
- El motor del TurtleBot3 consume /cmd_vel automáticamente.
- El watchdog interno garantiza que el robot se detiene si no llega ningún mensaje de sensores en >1s.
-->

---

## Lectura de sensores por GPIO

**Archivo**: `scripts/ir_sensor_reader_gpio.py`

- **Backend**: `gpiozero` (preferido), con fallback automático a `RPi.GPIO`.
- **Frecuencia**: 50 Hz (configurable con `publish_rate`).
- **Publicación**: `/ir_sensors` → `Int32MultiArray` con `[left, center, right]` (0/1).
- **Lógica active-low** (típica del TCRT5000):
  - `DO = LOW` (0) → línea negra detectada
  - `DO = HIGH` (1) → fuera de línea
  - Si tu potenciómetro está invertido: parámetro `invert:=true`.

<!-- speaker notes
- El nodo está definido como IRSensorReaderGPIO y registra parámetros para que puedan sobrescribirse vía YAML o launch args.
- Backend: sigue siendo genérico porque gpiozero puede no estar en todas las imágenes; el fallback a RPi.GPIO elimina dependencias duras.
- La elección active-low + soporte de `invert` permite adaptarse a 2 tipos de módulos TCRT5000 que circulan en el mercado.
- `pull_up` es importante si el DO es salida open-collector (suelen serlo).
- 50 Hz es más que suficiente para la velocidad lineal usada (0.10 m/s).
-->

---

## Lectura de sensores: parámetros

**Parámetros relevantes del YAML**:

| Parámetro | Default | Descripción |
|---|---|---|
| `pin_left` | 17 | GPIO BCM del sensor izquierdo |
| `pin_center` | 27 | GPIO BCM del sensor central |
| `pin_right` | 22 | GPIO BCM del sensor derecho |
| `publish_rate` | 50.0 | Hz de publicación |
| `invert` | false | Invertir lógica HIGH/LOW |
| `pull_up` | false | Pull-up interno (DO open-collector) |

---

## Máquina de estados del controlador

```
     [0,0,0] + dir. conocida         línea detectada
  ┌──────────────────────────┐   (en cualquier estado)
  │                          ▼   ◀────────────────────┐
  │  ┌──────────┐  pierde  ┌───────────┐ ┌──────────┐ │
  │  │FOLLOWING │ ───────> │           │ │TURNING_L │ │
  │  │seguim.   │          │           │ │ alto ω   │ │
  │  └────┬─────┘          │           │ │ bajo v   │ │
  │       │ sin dir.       │           │ └────┬─────┘ │
  │       └──────────────> │ SEARCHING │ ┌────┴─────┐ │
  │                        │ (barrido) │ │TURNING_R │ │
  │                        └───────────┘ │ alto ω   │ │
  │                                      │ bajo v   │ │
  │                                      └──────────┘ │
  └───────────────────────────────────────────────────┘
```

**Estados**:

- `FOLLOWING` — seguimiento normal según la tabla de decisión.
- `TURNING_L` / `TURNING_R` — giro confirmado (esquina de 90°), alta ω + baja v.
- `SEARCHING` — barrido izquierda/centro/derecha/centro alternando cada `search_sweep_duration`.

<!-- speaker notes
- Esta máquina de estados es la principal diferencia respecto al REVIEW.md original, que mostraba solo una tabla.
- La transición a TURNING_L/R sucede SOLO cuando se pierde la línea (0,0,0) y se conoce la última dirección tomada. Es lo que permite superar esquinas de 90°.
- SEARCHING entra cuando se pierde la línea y no se sabe hacia dónde girar; hace un movimiento en Z para localizar la línea.
- Cualquier sensor en 1 saca inmediatamente al robot de los estados TURNING/SEARCHING y vuelve a FOLLOWING.
- `last_valid_state` conserva el último patrón no nulo para decidir dirección al perder la línea.
-->

---

## Tabla de decisión (estado FOLLOWING)

| L | C | R | Acción | ω firmado |
|---|---|---|---|---|
| 0 | 1 | 0 | Recto | 0 |
| 1 | 1 | 0 | Giro suave izquierda | +ω_soft |
| 1 | 0 | 0 | Giro fuerte izquierda | +ω_hard |
| 0 | 1 | 1 | Giro suave derecha | −ω_soft |
| 0 | 0 | 1 | Giro fuerte derecha | −ω_hard |
| 1 | 1 | 1 | Recto (intersección/línea ancha) | 0 |
| 0 | 0 | 0 | Pierde línea → `TURNING_L/R` o `SEARCHING` según `last_direction` y `last_valid_state` | — |

**Convención**: `1` = línea detectada · `ω > 0` = giro antihorario (izquierda).

<!-- speaker notes
- La tabla es la base del FOLLOWING: cubre los 8 casos posibles de 3 bits.
- En giros suaves y fuertes, si `slow_on_turn=true`, la velocidad lineal se multiplica por `turn_linear_factor` (0.3 en nuestro YAML) para evitar derrapar en curva.
- Cuando se pierde la línea, el código usa `last_valid_state`: si el último sensor activo fue izquierdo (L=1, R=0) entra en TURNING_L; si fue derecho (L=0, R=1) entra en TURNING_R.
- Si no hay dirección previa conocida, va a SEARCHING.
- Invariante: `last_direction` se actualiza en cada acción para mantener memoria de hacia dónde iba el robot.
-->

---

## Esquinas de 90° y búsqueda

**Modo "turn commit"** (estados `TURNING_L`/`TURNING_R`):

- Velocidad angular alta: `turn_commit_angular_speed = 2.5 rad/s`
- Velocidad lineal baja: `turn_commit_linear_speed = 0.05 m/s`
- Timeout: `turn_commit_timeout = 2.0 s` → si no recupera línea, pasa a `SEARCHING`.
- Recupera `FOLLOWING` en cuanto el sensor central (`C=1`) detecta línea.

**Modo `SEARCHING`**:

- Barrido por fases: `[izquierda, regreso, derecha, regreso]` (`phase_dirs = [1,-1,-1,1]`).
- Cada fase dura `search_sweep_duration = 3.0 s`.
- Si transcurre más de `lost_line_timeout = 8.0 s` → **detiene el robot** por seguridad.

<!-- speaker notes
- El "turn commit" es lo que diferencia un seguidor básico de uno robusto: cuando se llega a una esquina de 90° el sensor central pierde la línea de golpe. En lugar de girar lentamente buscando, el robot confirma el giro a alta velocidad angular y avanza despacio.
- El timeout del turn commit evita girar indefinidamente si la línea desaparece del todo (por ejemplo, el robot descarriló varios cm).
- SEARCHING usa un patrón en forma de 8: izq→centro→der→centro, no busca en círculo — esto aumenta la probabilidad de cruzar la línea.
- `lost_line_timeout` debe ser > 2 × `search_sweep_duration` para que el robot llegue a probar ambas direcciones antes de parar. En nuestro YAML: 8 > 6 ✓.
-->

---

## Parámetros finales (`line_follower_params.yaml`)

| Parámetro | Valor | Descripción |
|---|---|---|
| `linear_speed` | **0.10** m/s | Velocidad hacia adelante en FOLLOWING |
| `angular_speed_soft` | 0.8 rad/s | Giro suave (1 sensor lateral) |
| `angular_speed_hard` | **2.0** rad/s | Giro brusco (1 sensor extremo) |
| `lost_line_speed` | 0.5 rad/s | Velocidad angular en SEARCHING |
| `lost_line_timeout` | **8.0** s | Tiempo antes de detenerse |
| `slow_on_turn` | true | Reducir velocidad lineal en giros |
| `turn_linear_factor` | **0.3** | Factor de reducción en giros |
| `turn_commit_angular_speed` | 2.5 rad/s | ω durante un "turn commit" |
| `turn_commit_linear_speed` | 0.05 m/s | v durante un "turn commit" |
| `turn_commit_timeout` | 2.0 s | Máx duración del "turn commit" |
| `search_sweep_duration` | 3.0 s | Duración de cada fase de barrido |

En **negrita** los valores ajustados frente al REVIEW original.

<!-- speaker notes
- Los parámetros en negrita fueron ajustados tras pruebas en pista: la velocidad lineal bajó de 0.15 a 0.10 m/s para mejorar la estabilidad en curva; la angular dura subió de 1.5 a 2.0 para reaccionar antes en esquinas.
- turn_linear_factor bajó de 0.5 a 0.3: en giros, el robot circula a 30% de su velocidad lineal — esto reduce significativamente el descarrilamiento.
- lost_line_timeout subió de 3 a 8 s para dar tiempo al SEARCHING completo (2·sweep=6s) antes de parar.
- Todos los parámetros están en el YAML y se cargan automáticamente por el bringup.
-->

---

## Seguridad: watchdog

**Mecanismo** en `line_follower_node.py`:

- **Timer independiente** a 0.5 s que compara `now()` contra `last_sensor_time`.
- Si **> 1 s** sin mensaje de `/ir_sensors` → publica `Twist` nulo → robot frenado.
- Tras **> 2 s** sin datos → emite `WARN` una sola vez y persiste el freno.
- Al reanudarse los datos, levanta automáticamente `is_running`.

Garantiza que un fallo de hardware (sensor desconectado, GPIO caído) **no deje el robot sin control**.

<!-- speaker notes
- El watchdog es independiente de la máquina de estados; corre en su propio timer.
- Es un patrón estándar en robótica: siempre que un consumidor dependa de un topic cuya ausencia sea peligrosa, debe implementar timeout.
- La ventana de 1 s es cómoda: a 50 Hz publicamos 50 msg/s; perder 50 mensajes seguidos indica un fallo real, no jitter normal.
-->

---

## Watchdog: implementación

```python
# watchdog_callback — corre cada 0.5 s en su propio timer
def watchdog_callback(self):
    delta = self.get_clock().now() - self.last_sensor_time
    elapsed = delta.nanoseconds / 1e9

    if elapsed > 1.0:
        twist = Twist()                    # velocidad cero
        self.cmd_vel_pub.publish(twist)

        if elapsed > 2.0 and self.is_running:
            self.get_logger().warn('No sensor data — robot stopped')
            self.is_running = False
    else:
        self.is_running = True
```

---

## Funcionalidad extra: grabación de caminos

**Archivo**: `scripts/path_recorder.py` + `launch/record_path.launch.py`

- Se suscribe a `/odom` (`nav_msgs/Odometry`).
- Cada `record_interval` (0.1 s por defecto) almacena `[x, y, θ]` (yaw extraído del quaternion).
- Al detener el nodo (Ctrl+C), exporta un YAML:
  ```yaml
  waypoints:
    - [0.0, 0.0, 0.0]
    - [0.45, 0.0, 0.0]
    - [0.92, 0.05, 0.10]
    - ...
  ```
- Guarda por defecto en `~/recorded_path.yaml` (configurable por params `output_file` / `output_dir`).

<!-- speaker notes
- El recorder corre mientras el seguidor de línea lleva el robot: grabamos la trayectoria REAL seguida por el robot, no una idealizada.
- Implementación simple: append a una lista Python y dump YAML al apagar. Suficiente para unos cientos de waypoints.
- 10 Hz de sampling balancea detalle vs tamaño: 1 minuto de grabación = 600 puntos (~30 KB).
- Útil para depurar/recorrer offline el camino sin necesidad de re-ejecutar la detección IR.
-->

---

## Grabación: uso

```bash
ros2 launch turtlebot3_line_follower record_path.launch.py \
  output_file:=mi_ruta.yaml
# Ctrl+C para guardar /home/tb8/mi_ruta.yaml
```

---

## Funcionalidad extra: reproducción de caminos

**Archivo**: `scripts/path_follower.py` + `launch/follow_path.launch.py`

- Carga un YAML generado por `path_recorder.py`.
- Control proporcional waypoint a waypoint:
  - Calcula `angle_error = normalize(θ_destino − θ_actual)`.
  - `ω = angular_gain · angle_error` (P-controller).
  - `v = min(linear_speed, 2 · distancia)` y solo avanza si `|angle_error| < 30°`.
- Pasa al siguiente waypoint cuando `distancia < waypoint_tolerance` (0.05 m).
- Al terminar todos → publica `Twist` nulo y se detiene.

<!-- speaker notes
- La reproducción NO usa los sensores IR: es una navegación odometry-based pura. Sigue la trayectoria grabada previamente.
- El control P es simple pero efectivo para trayectorias suaves. Para robots con fricción o velocidades más altas conviene un PID.
- La condición "distance × 2.0" limita v conforme el robot se acerca al siguiente waypoint, evitando pasarse.
- `normalize_angle` envuelve el error de orientación a [-π, π] para que los giros siempre tomen el camino corto.
- Caso de uso típico: grabar una ruta con line follower (sentido preciso), luego repetirla las veces que haga falta sin necesidad de línea física (por ejemplo ruta de reparto).
-->

---

## Reproducción: parámetros

**Parámetros del launch**:

| Parámetro | Default | Descripción |
|---|---|---|
| `input_file` | `/home/tb8/recorded_path.yaml` | YAML con waypoints |
| `linear_speed` | 0.15 m/s | Velocidad de avance |
| `angular_gain` | 1.5 | Ganancia proporcional |
| `waypoint_tolerance` | 0.05 m | Distancia considerada "alcanzado" |

---

<!-- _class: demo -->

## 🎬 Demostración en vídeo

El seguidor de línea está **operativo**. Inserta aquí los clips:

### Clip 1 — Línea recta y curvas suaves
<!-- TODO: insertar video (≈15 s) del robot siguiendo segmentos de pista rectos y curvas suaves. Enfocar la superficie para ver la línea y el robot -->

### Clip 2 — Esquinas de 90°
<!-- TODO: insertar video (≈10 s) del robot superando 1 o 2 esquinas en L. Útil para ilustrar el “turn commit” -->

### Clip 3 — Recuperación de línea perdida
<!-- TODO: insertar video (≈10 s) del robot perdiendo la línea y barriendo (SEARCHING) hasta recuperarla -->

**Sugerencia**: si exportas a HTML, embebe los `<video controls>` aquí; si exportas a PPTX, usa *Insertar > Vídeo* en esta diapositiva.

<!-- speaker notes
- Mostrar los 3 clips en orden: primero el caso nominal, después las esquinas (que es lo más difícil), finalmente la recuperación (comportamiento robusto ante fallos).
- Mientras suena el video 2, explicar verbalmente: "observen cómo aquí el sensor central pierde la línea; el robot entra en TURNING_R y acelera el giro angular para confirmar la esquina".
- Mientras el video 3, comentar: "en este instante se pierde la línea por completo; el robot barre en Z durante unos segundos y la recupera".
-->

---

## Comandos de ejecución

**Arranque completo (robot + GPIO reader + follower)**:
```bash
ros2 launch turtlebot3_line_follower bringup_line_follower.launch.py
```

**Solo seguidor (sin bringup de motores, ya activos)**:
```bash
ros2 launch turtlebot3_line_follower line_follower.launch.py
```

**Calibrar sensores en campo (sin ROS2)**:
```bash
python3 scripts/ir_sensor_debug.py
```

---

## Comandos: grabación y reproducción

**Grabar un camino mientras sigue la línea**:
```bash
ros2 launch turtlebot3_line_follower record_path.launch.py \
  output_file:=mi_ruta.yaml
# Ctrl+C para guardar /home/tb8/mi_ruta.yaml
```

**Reproducir un camino grabado**:
```bash
ros2 launch turtlebot3_line_follower follow_path.launch.py \
  input_file:=/home/tb8/mi_ruta.yaml
```

---

## Estado del proyecto

✅ **Funcional**:
- Seguidor de línea recta + curvas suaves + esquinas 90°.
- Recuperación de línea perdida (SEARCHING).
- Watchdog de seguridad.

✅ **Extras operativos**:
- Grabación y reproducción de caminos en YAML.

⚠️ **Issues conocidos** (de `REVIEW.md`):

| Severidad | Archivo | Problema |
|---|---|---|
| **Crítico** | `ir_sensor_debug_node.py` | Crashea: variables no definidas + tipo de topic incorrecto |
| Menor | `line_follower.launch.py` | Argumento `use_sim` declarado pero no usado |
| Menor | `platformio.ini` | Puerto `COM7` hardcodeado (obsoleto, ya usamos GPIO) |
| Menor | `line_follower_node.py` | `lost_time` incrementado con valor fijo 0.02 (sin valorar en esta versión) |

<!-- speaker notes
- El issue crítico de ir_sensor_debug_node.py no afecta al funcionamiento del seguidor de línea (es solo la herramienta de visualización opcional).
- El firmware.ino y platformio.ini son vestigios de la etapa OpenCR; podrían eliminarse o moverse a una carpeta deprecated/.
-->

---

<!-- _class: lead -->

## Conclusiones y futuro

**Logrado**: seguidor de línea ROS2 robusto, sin perder línea en esquinas de 90°, con watchdog de seguridad y capacidad de grabación/repetición de rutas.

**Próximos pasos**:

- 🔧 Reemplazar el control bang-bang por **PID** para reducir oscilación.
- 🗺️ Integrar `path_follower` con **Nav2** (waypoint follower estándar).
- 🌑 Añadir detección de **marcadores AprilTag** en intersecciones para navegación topológica.
- 📊 Telemetría y ajuste de parámetros con **rqt_dynamic_reconfigure**.
- 🛠️ Corregir `ir_sensor_debug_node.py` para diagnóstico en tiempo real durante demos.

### ¡Gracias! ¿Preguntas?

<!-- speaker notes
Closing: resaltar que es una base sólida y extensible.
Posibles preguntas frecuentes:
- "¿Por qué GPIO y no OpenCR?" → respuesta: parte del bloqueo de la OpenCR no permitía acceso fácil a las salidas digitales; el módulo TCRT5000 DO es más fácil de leer por GPIO de la Raspberry Pi integrada.
- "¿Por qué 50 Hz?" → suficiente para velocidades de 0.10 m/s; tasas más altas saturarían el espacio de ROS sin mejorar el control.
- "¿Limitaciones?" → el control bang-bang es excelente para line-follow pero oscila un poco; el control PID propuesto mejoraría suavidad.
-->