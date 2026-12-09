# ROC303A Assignment Report — Embedded Processor and Controllers

**University:** Ramaiah University of Applied Sciences  
**Programme:** B. Tech in Robotics | Automotive and Robotics Engineering  
**Course:** ROC303A — Embedded Processor and Controllers  
**Course Leader:** Dr. U. Viji  
**Semester/Batch:** 5 / 2023  

**Name:** `[YOUR FULL NAME]`  
**Reg. No.:** `[YOUR REG. NO.]`  

> Replace placeholders and insert a real prototype photograph before printing.

## Question 1 (10 Marks) — Smart Home Application

### 1.1 Introduction
Embedded controllers handle real-time I/O near the plant; processors/hubs handle UI, speech, and coordination. In smart-home control, ESP32 drives relays safely (OFF on boot); Raspberry Pi runs Home Assistant + MQTT.

### 1.2 Comparison
Single MCU: best latency/cost, weak for rich services. Processor+controller: MCU keeps GPIO deadlines; hub scales interfaces via MQTT.

### 1.3 Advantages / Limitations
Pros: separation of concerns, multi-UI, observability. Cons: power/cost, network dependence, integration complexity.

### 1.4 Justification
ESP32 + Pi matches processing + real-time control for phone/web/voice appliance switching (LV prototype).

## Question 2 (15 Marks) — Mobile Robot Architecture

See generated Fig. 2.1 in the PDF. MCU (STM32F407 or ESP32) + ultrasonic/LiDAR/IMU/encoders/bumper + dual H-bridge + UART/I2C/SPI/Wi-Fi/(CAN).

## Question 3 (25 Marks) — Smart Home Dual-Control Prototype

Architecture Fig. 3.1; firmware MQTT GPIO26 active-LOW; HA + Mosquitto; tests for boot safety, MQTT, HA, LWT; challenges (2.4 GHz, brown-out, pin remap, USB mic).

### Firmware excerpt
```c
// Simulation / firmware sketch excerpt — ESP32 relay MQTT (active-LOW GPIO26)
// Tooling: Arduino IDE / arduino-cli  |  Board: ESP32 Dev Module
// Libraries: WiFi, WiFiManager, PubSubClient

#include <WiFi.h>
#include <WiFiManager.h>
#include <PubSubClient.h>

static const int RELAY_PIN = 26;          // active-LOW: LOW = ON
static const char *TOPIC_SET   = "smarthome/relay1/set";
static const char *TOPIC_STATE = "smarthome/relay1/state";
static const char *TOPIC_AVAIL = "smarthome/relay1/availability";

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);
bool relayOn = false;

void applyRelay(bool on) {
  relayOn = on;
  digitalWrite(RELAY_PIN, on ? LOW : HIGH);
  if (mqtt.connected()) {
    mqtt.publish(TOPIC_STATE, on ? "ON" : "OFF", true);  // retained
  }
}

void mqttCallback(char *topic, byte *payload, unsigned int length) {
  char msg[16];
  length = min(length, (unsigned)15);
  memcpy(msg, payload, length);
  msg[length] = '\0';
  if (strcasecmp(msg, "ON") == 0 || strcmp(msg, "1") == 0) applyRelay(true);
  else if (strcasecmp(msg, "OFF") == 0 || strcmp(msg, "0") == 0) applyRelay(false);
}

void setup() {
  Serial.begin(115200);
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);   // safe OFF on boot
  WiFiManager wm;
  wm.autoConnect("SmartHome-Relay1");
  mqtt.setServer("192.168.x.x", 1883);   // Pi Mosquitto
  mqtt.setCallback(mqttCallback);
}

void loop() {
  if (!mqtt.connected()) {
    if (mqtt.connect("esp32-relay1", TOPIC_AVAIL, 0, true, "offline")) {
      mqtt.publish(TOPIC_AVAIL, "online", true);
      mqtt.subscribe(TOPIC_SET);
    }
  } else {
    mqtt.loop();
  }
}

```

## References
Espressif ESP32; STM32F407; MQTT; Home Assistant MQTT; ROC303A notes; Smart Home Dual-Control lab docs.
