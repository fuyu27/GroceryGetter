// MBot ESP32 I/O board — extra servos, MOSFET/PWM outputs and analog inputs,
// commanded by the Pi over USB serial (115200 baud, one text command per line).
//
// Commands (Pi -> ESP32):
//   S <i> <us>     servo i: pulse width in microseconds (500..2500), 0 = no pulses (limp)
//   O <i> <duty>   output i: 0.0..1.0 (0 / 1 for a MOSFET switch, in between = PWM)
//   X              everything off
//   ?              print pin map
// Any valid command feeds the watchdog. With no command for WATCHDOG_MS (Pi or
// USB died), every servo and output turns off.
//
// Telemetry (ESP32 -> Pi), 20 Hz:
//   A <mV> <mV> ...   analog inputs, millivolts
//   W                 watchdog tripped (outputs off)
//   ERR <why>         bad command (valid commands are silent)

#include <Arduino.h>

// Pins chosen to avoid flash (6-11), strapping (0, 2, 5, 12, 15) and input-only (34-39) pins.
static const int SERVO_PINS[] = {13, 14, 27, 26, 25, 33};
static const int OUT_PINS[]   = {16, 17, 18, 19, 21, 22, 23, 4};
static const int ADC_PINS[]   = {32, 34, 35, 36, 39};   // ADC1 only (ADC2 conflicts with Wi-Fi)

static const int N_SERVO = sizeof(SERVO_PINS) / sizeof(int);
static const int N_OUT   = sizeof(OUT_PINS) / sizeof(int);
static const int N_ADC   = sizeof(ADC_PINS) / sizeof(int);

static const uint32_t SERVO_HZ = 50, SERVO_BITS = 16;     // 20 ms period
static const uint32_t OUT_HZ = 20000, OUT_BITS = 10;      // 20 kHz: silent for motors/pumps
static const uint32_t WATCHDOG_MS = 500;
static const uint32_t TELEM_MS = 50;

static uint32_t last_cmd_ms = 0, last_telem_ms = 0;
static bool tripped = true;
static char line[64];
static size_t len = 0;

static void servo_us(int i, float us) {
  uint32_t duty = 0;
  if (us > 0) {
    us = constrain(us, 500.0f, 2500.0f);
    duty = (uint32_t)(us * ((1UL << SERVO_BITS) - 1) * SERVO_HZ / 1e6f);
  }
  ledcWrite(SERVO_PINS[i], duty);
}

static void out_duty(int i, float d) {
  d = constrain(d, 0.0f, 1.0f);
  ledcWrite(OUT_PINS[i], (uint32_t)(d * ((1UL << OUT_BITS) - 1) + 0.5f));
}

static void all_off() {
  for (int i = 0; i < N_SERVO; i++) servo_us(i, 0);
  for (int i = 0; i < N_OUT; i++) out_duty(i, 0);
}

static void print_map() {
  Serial.print("MAP servo");
  for (int i = 0; i < N_SERVO; i++) { Serial.print(' '); Serial.print(i); Serial.print('='); Serial.print(SERVO_PINS[i]); }
  Serial.print(" | out");
  for (int i = 0; i < N_OUT; i++) { Serial.print(' '); Serial.print(i); Serial.print('='); Serial.print(OUT_PINS[i]); }
  Serial.print(" | adc");
  for (int i = 0; i < N_ADC; i++) { Serial.print(' '); Serial.print(i); Serial.print('='); Serial.print(ADC_PINS[i]); }
  Serial.println();
}

static void handle(char *s) {
  char c = s[0];
  int i = 0; float v = 0;
  if (c == 'S' || c == 'O') {
    if (sscanf(s + 1, "%d %f", &i, &v) != 2) { Serial.println("ERR syntax"); return; }
    if (c == 'S') { if (i < 0 || i >= N_SERVO) { Serial.println("ERR channel"); return; } servo_us(i, v); }
    else          { if (i < 0 || i >= N_OUT)   { Serial.println("ERR channel"); return; } out_duty(i, v); }
  } else if (c == 'X') {
    all_off();
  } else if (c == '?') {
    print_map();
  } else if (c == 0) {
    return;
  } else {
    Serial.println("ERR unknown"); return;
  }
  last_cmd_ms = millis();
  tripped = false;
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < N_SERVO; i++) ledcAttach(SERVO_PINS[i], SERVO_HZ, SERVO_BITS);
  for (int i = 0; i < N_OUT; i++)   ledcAttach(OUT_PINS[i], OUT_HZ, OUT_BITS);
  all_off();
  analogReadResolution(12);
  delay(50);
  Serial.println("READY mbot-esp32-io v1");
  print_map();
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      line[len] = 0;
      if (len) handle(line);
      len = 0;
    } else if (len < sizeof(line) - 1) {
      line[len++] = ch;
    }
  }

  uint32_t now = millis();
  if (!tripped && now - last_cmd_ms > WATCHDOG_MS) {
    all_off();
    tripped = true;
    Serial.println("W");
  }
  if (now - last_telem_ms >= TELEM_MS) {
    last_telem_ms = now;
    Serial.print('A');
    for (int i = 0; i < N_ADC; i++) { Serial.print(' '); Serial.print(analogReadMilliVolts(ADC_PINS[i])); }
    Serial.println();
  }
}
