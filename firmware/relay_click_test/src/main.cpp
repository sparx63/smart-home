#include <Arduino.h>

// Active-LOW relay: LOW = coil ON (click), HIGH = OFF
static const int RELAY_PIN = 26;
static const unsigned long TOGGLE_MS = 2000;

void setup() {
  Serial.begin(115200);
  delay(500);
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);  // start OFF
  Serial.println();
  Serial.println("relay_click_test: GPIO26 active-LOW, toggle every 2s");
  Serial.println("HIGH=OFF  LOW=ON");
}

void loop() {
  digitalWrite(RELAY_PIN, LOW);
  Serial.println("IN1 LOW  -> relay ON");
  delay(TOGGLE_MS);

  digitalWrite(RELAY_PIN, HIGH);
  Serial.println("IN1 HIGH -> relay OFF");
  delay(TOGGLE_MS);
}
