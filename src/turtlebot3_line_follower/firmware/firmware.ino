/*
 * OpenCR Firmware - Line Follower con 3 sensores TCRT5000
 *
 * Stream continuo de los valores analógicos de 3 sensores
 * a ~100 Hz por el puerto serial.
 *
 * Conexiones:
 *   Sensor Izquierdo (AO) -> A0
 *   Sensor Centro    (AO) -> A1
 *   Sensor Derecho   (AO) -> A2
 *
 *   VCC sensores -> 5V del OpenCR
 *   GND sensores -> GND
 *
 *   IMPORTANTE: usar divisor de voltaje (1kΩ + 2kΩ) en la salida AO
 *   para no exceder los 3.3V del ADC de la OpenCR.
 *
 * Formato de salida (CSV terminado en \n):
 *   "<izq>,<centro>,<der>\n"
 *   Valores de 0 a 4095 (ADC de 12 bits)
 *
 * Comandos opcionales por serial:
 *   'R' -> fuerza una lectura inmediata
 *   'D' -> activa/desactiva el stream automático
 */

#define IR_LEFT   A0
#define IR_CENTER A1
#define IR_RIGHT  A2

#define BAUD_RATE 115200
#define STREAM_INTERVAL_MS 10   // 10ms = 100Hz
#define NUM_SAMPLES 4           // Promedio de N lecturas por sensor (reduce ruido)

bool stream_enabled = true;
unsigned long last_stream_time = 0;

int readSensorAvg(int pin) {
  long sum = 0;
  for (int i = 0; i < NUM_SAMPLES; i++) {
    sum += analogRead(pin);
  }
  return (int)(sum / NUM_SAMPLES);
}

void sendReading() {
  int left   = readSensorAvg(IR_LEFT);
  int center = readSensorAvg(IR_CENTER);
  int right  = readSensorAvg(IR_RIGHT);

  Serial.print(left);
  Serial.print(',');
  Serial.print(center);
  Serial.print(',');
  Serial.println(right);
}

void setup() {
  Serial.begin(BAUD_RATE);
  analogReadResolution(12);  // 12 bits: 0-4095

  pinMode(IR_LEFT, INPUT);
  pinMode(IR_CENTER, INPUT);
  pinMode(IR_RIGHT, INPUT);

  delay(500);
  Serial.println("# OpenCR Line Follower firmware ready (A0,A1,A2)");
}

void loop() {
  // Comandos opcionales
  if (Serial.available() > 0) {
    char cmd = Serial.read();
    if (cmd == 'R') {
      sendReading();
    } else if (cmd == 'D') {
      stream_enabled = !stream_enabled;
    }
  }

  // Stream automático
  if (stream_enabled) {
    unsigned long now = millis();
    if (now - last_stream_time >= STREAM_INTERVAL_MS) {
      last_stream_time = now;
      sendReading();
    }
  }
}
