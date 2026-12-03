/*
 * Guardián EPP — Controlador de Tira LED WS2812B / NeoPixel (Arduino Nano)
 *
 * Conexiones:
 *   - Pin D12 -> Señal de datos (DIN) de la tira LED WS2812B
 *                (se recomienda resistencia de 330-470 ohm en serie con DIN
 *                 y fuente externa de 5V si la tira tiene más de 8-10 LEDs;
 *                 compartir GND entre fuente, tira LED y Arduino Nano).
 *   - LED_BUILTIN (D13) -> Espejo de alarma (encendido en LOCK).
 *
 * Librería requerida (Arduino IDE -> Gestor de bibliotecas):
 *   - "Adafruit NeoPixel" por Adafruit
 *
 * Protocolo serial (9600 baudios, terminado en '\n'):
 *   - "OK"   o "0" -> Verde fijo (zona conforme / sin infracciones)
 *   - "LOCK" o "1" -> Rojo alarma (infracción confirmada)
 *   - "IDLE" o "2" -> Azul tenue (en espera / sin cámara / app cerrada)
 *   - "TEST"       -> Secuencia rápida de prueba RGB
 */

#include <Adafruit_NeoPixel.h>

#define PIN_LED    12
#define NUM_LEDS   30   // Ajustar al número real de LEDs de tu tira
#define BRIGHTNESS 80   // Brillo (0-255). Mantener moderado si alimentas por USB.

Adafruit_NeoPixel strip(NUM_LEDS, PIN_LED, NEO_GRB + NEO_KHZ800);

enum State {
  STATE_IDLE,
  STATE_OK,
  STATE_LOCK
};

State currentState = STATE_IDLE;
char cmdBuf[32];
uint8_t cmdIdx = 0;

void fillStrip(uint8_t r, uint8_t g, uint8_t b) {
  uint32_t color = strip.Color(r, g, b);
  for (uint16_t i = 0; i < NUM_LEDS; i++) {
    strip.setPixelColor(i, color);
  }
  strip.show();
}

void applyState(State st) {
  currentState = st;
  switch (st) {
    case STATE_OK:
      digitalWrite(LED_BUILTIN, LOW);
      fillStrip(0, 180, 0);     // Verde: conforme
      break;
    case STATE_LOCK:
      digitalWrite(LED_BUILTIN, HIGH);
      fillStrip(220, 0, 0);     // Rojo: infracción / bloqueo
      break;
    case STATE_IDLE:
    default:
      digitalWrite(LED_BUILTIN, LOW);
      fillStrip(0, 30, 90);     // Azul tenue: en espera
      break;
  }
}

void runTestSequence() {
  fillStrip(200, 0, 0);
  delay(250);
  fillStrip(0, 180, 0);
  delay(250);
  fillStrip(0, 0, 200);
  delay(250);
  applyState(currentState);
}

void handleCommand(const char* raw) {
  // Normalizar a mayúsculas sin espacios al final
  char cmd[32];
  uint8_t j = 0;
  for (uint8_t i = 0; raw[i] != '\0' && j < sizeof(cmd) - 1; i++) {
    char c = raw[i];
    if (c == ' ' || c == '\r' || c == '\n' || c == '\t') continue;
    if (c >= 'a' && c <= 'z') c = c - 'a' + 'A';
    cmd[j++] = c;
  }
  cmd[j] = '\0';
  if (j == 0) return;

  if (strcmp(cmd, "LOCK") == 0 || strcmp(cmd, "1") == 0) {
    applyState(STATE_LOCK);
    Serial.println("ACK:LOCK");
  } else if (strcmp(cmd, "OK") == 0 || strcmp(cmd, "0") == 0) {
    applyState(STATE_OK);
    Serial.println("ACK:OK");
  } else if (strcmp(cmd, "IDLE") == 0 || strcmp(cmd, "2") == 0) {
    applyState(STATE_IDLE);
    Serial.println("ACK:IDLE");
  } else if (strcmp(cmd, "TEST") == 0) {
    runTestSequence();
    Serial.println("ACK:TEST");
  } else {
    Serial.print("ERR:");
    Serial.println(cmd);
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);

  strip.begin();
  strip.setBrightness(BRIGHTNESS);
  applyState(STATE_IDLE);

  Serial.begin(9600);
  Serial.println("READY");
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmdIdx > 0) {
        cmdBuf[cmdIdx] = '\0';
        handleCommand(cmdBuf);
        cmdIdx = 0;
      }
    } else if (cmdIdx < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdIdx++] = c;
    } else {
      // Desbordamiento: reiniciar buffer
      cmdIdx = 0;
    }
  }
}
