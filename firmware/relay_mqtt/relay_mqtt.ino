/**
 * ESP32 relay MQTT control (GPIO26, active-LOW).
 * Boot: relay OFF (pin HIGH). No auto-toggle.
 * WiFi + MQTT broker IP via WiFiManager captive portal.
 *
 * Topics:
 *   smarthome/relay1/set    <- ON/OFF or 1/0
 *   smarthome/relay1/state  -> ON/OFF (retain)
 */

#include <WiFi.h>
#include <WiFiManager.h>
#include <PubSubClient.h>
#include <Preferences.h>

// Optional local credentials (gitignored). Create secrets.h to skip the portal.
#if __has_include("secrets.h")
#include "secrets.h"
#define USE_SECRETS 1
#else
#define USE_SECRETS 0
#endif

static const int RELAY_PIN = 26;  // active-LOW: LOW=ON, HIGH=OFF
static const char *AP_NAME = "SmartHome-Relay1";
static const char *MQTT_CLIENT_ID_PREFIX = "esp32-relay1-";
static const char *TOPIC_SET = "smarthome/relay1/set";
static const char *TOPIC_STATE = "smarthome/relay1/state";
static const char *TOPIC_AVAIL = "smarthome/relay1/availability";
static const char *HA_DISCOVERY = "homeassistant/switch/smarthome_relay1/config";

static const unsigned long WIFI_RECONNECT_MS = 10000;
static const unsigned long MQTT_RECONNECT_MS = 5000;

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);
Preferences prefs;

#if USE_SECRETS
char mqttServer[40] = MQTT_HOST;
uint16_t mqttPort = MQTT_PORT;
#else
char mqttServer[40] = "192.168.4.1";
uint16_t mqttPort = 1883;
#endif
bool relayOn = false;  // logical state; pin driven active-LOW
unsigned long lastWifiAttempt = 0;
unsigned long lastMqttAttempt = 0;
bool discoveryPublished = false;

void applyRelay(bool on, bool publish) {
  relayOn = on;
  digitalWrite(RELAY_PIN, on ? LOW : HIGH);
  Serial.printf("relay %s (GPIO26 %s)\n", on ? "ON" : "OFF", on ? "LOW" : "HIGH");
  if (publish && mqtt.connected()) {
    mqtt.publish(TOPIC_STATE, on ? "ON" : "OFF", true);
  }
}

void publishDiscovery() {
  // Home Assistant MQTT discovery (ignored if HA MQTT integration unused)
  const char *payload =
      "{"
      "\"name\":\"Smart Home Relay 1\","
      "\"unique_id\":\"smarthome_relay1\","
      "\"command_topic\":\"smarthome/relay1/set\","
      "\"state_topic\":\"smarthome/relay1/state\","
      "\"availability_topic\":\"smarthome/relay1/availability\","
      "\"payload_on\":\"ON\","
      "\"payload_off\":\"OFF\","
      "\"payload_available\":\"online\","
      "\"payload_not_available\":\"offline\","
      "\"retain\":true,"
      "\"device\":{"
      "\"identifiers\":[\"smarthome_esp32_relay1\"],"
      "\"name\":\"Smart Home ESP32 Relay\","
      "\"model\":\"ESP32 + 5V relay IN1\","
      "\"manufacturer\":\"DIY\""
      "}"
      "}";

  if (mqtt.publish(HA_DISCOVERY, payload, true)) {
    Serial.println("HA discovery published");
    discoveryPublished = true;
  } else {
    Serial.println("HA discovery publish failed");
  }
}

void mqttCallback(char *topic, byte *payload, unsigned int length) {
  char msg[32];
  if (length >= sizeof(msg)) length = sizeof(msg) - 1;
  memcpy(msg, payload, length);
  msg[length] = '\0';

  while (length > 0 &&
         (msg[length - 1] == '\r' || msg[length - 1] == '\n' || msg[length - 1] == ' ')) {
    msg[--length] = '\0';
  }

  Serial.printf("MQTT %s = '%s'\n", topic, msg);
  if (strcmp(topic, TOPIC_SET) != 0) return;

  if (strcasecmp(msg, "ON") == 0 || strcmp(msg, "1") == 0) {
    applyRelay(true, true);
  } else if (strcasecmp(msg, "OFF") == 0 || strcmp(msg, "0") == 0) {
    applyRelay(false, true);
  } else {
    Serial.println("ignored payload (use ON/OFF or 1/0)");
  }
}

bool connectMqtt() {
  if (WiFi.status() != WL_CONNECTED) return false;
  if (mqtt.connected()) return true;

  String clientId = String(MQTT_CLIENT_ID_PREFIX) + String((uint32_t)ESP.getEfuseMac(), HEX);
  Serial.printf("MQTT connect %s:%u as %s ...\n", mqttServer, mqttPort, clientId.c_str());

  mqtt.setServer(mqttServer, mqttPort);
  if (mqtt.connect(clientId.c_str(), TOPIC_AVAIL, 0, true, "offline")) {
    mqtt.publish(TOPIC_AVAIL, "online", true);
    mqtt.subscribe(TOPIC_SET);
    mqtt.publish(TOPIC_STATE, relayOn ? "ON" : "OFF", true);
    if (!discoveryPublished) {
      publishDiscovery();
    }
    Serial.println("MQTT connected");
    return true;
  }
  Serial.printf("MQTT failed, state=%d\n", mqtt.state());
  return false;
}

void saveMqttConfig() {
  prefs.begin("relaymqtt", false);
  prefs.putString("mqtt_host", mqttServer);
  prefs.putUShort("mqtt_port", mqttPort);
  prefs.end();
  Serial.printf("saved MQTT %s:%u\n", mqttServer, mqttPort);
}

void loadMqttConfig() {
  prefs.begin("relaymqtt", true);
  String host = prefs.getString("mqtt_host", mqttServer);
  mqttPort = prefs.getUShort("mqtt_port", mqttPort);
  prefs.end();
  host.toCharArray(mqttServer, sizeof(mqttServer));
  Serial.printf("loaded MQTT %s:%u\n", mqttServer, mqttPort);
}

bool setupWifiFromSecrets() {
#if USE_SECRETS
  WiFi.mode(WIFI_STA);
  strncpy(mqttServer, MQTT_HOST, sizeof(mqttServer) - 1);
  mqttServer[sizeof(mqttServer) - 1] = '\0';
  mqttPort = MQTT_PORT;
  saveMqttConfig();

  Serial.printf("Connecting to WiFi SSID='%s' ...\n", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  const unsigned long deadline = millis() + 45000;
  while (WiFi.status() != WL_CONNECTED && millis() < deadline) {
    delay(250);
    Serial.print('.');
  }
  Serial.println();

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi secrets connect failed");
    return false;
  }

  Serial.print("WiFi OK IP=");
  Serial.println(WiFi.localIP());
  Serial.printf("MQTT target %s:%u\n", mqttServer, mqttPort);
  return true;
#else
  return false;
#endif
}

bool setupWifiPortal() {
  WiFi.mode(WIFI_STA);
  loadMqttConfig();

  WiFiManager wm;
  wm.setConfigPortalTimeout(180);
  wm.setConnectTimeout(20);

  char portStr[8];
  snprintf(portStr, sizeof(portStr), "%u", mqttPort);

  WiFiManagerParameter p_mqtt("mqtt", "MQTT broker IP / hostname", mqttServer, 39);
  WiFiManagerParameter p_port("port", "MQTT port", portStr, 6);
  wm.addParameter(&p_mqtt);
  wm.addParameter(&p_port);

  bool ok = wm.autoConnect(AP_NAME);
  if (!ok) {
    Serial.println("WiFiManager failed / timed out");
    return false;
  }

  strncpy(mqttServer, p_mqtt.getValue(), sizeof(mqttServer) - 1);
  mqttServer[sizeof(mqttServer) - 1] = '\0';
  int port = atoi(p_port.getValue());
  if (port > 0 && port < 65536) mqttPort = (uint16_t)port;
  saveMqttConfig();

  Serial.print("WiFi OK IP=");
  Serial.println(WiFi.localIP());
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(400);
  Serial.println();
  Serial.println("relay_mqtt: GPIO26 active-LOW, WiFiManager + MQTT");

  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);  // OFF on boot — no auto toggle
  relayOn = false;

  mqtt.setBufferSize(768);
  mqtt.setCallback(mqttCallback);
  mqtt.setKeepAlive(30);

  bool wifiOk = false;
#if USE_SECRETS
  Serial.println("using secrets.h for WiFi + MQTT");
  wifiOk = setupWifiFromSecrets();
#else
  wifiOk = setupWifiPortal();
#endif
  if (!wifiOk) {
    Serial.println("reboot in 5s...");
    delay(5000);
    ESP.restart();
  }

  lastMqttAttempt = 0;
  connectMqtt();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    unsigned long now = millis();
    if (now - lastWifiAttempt >= WIFI_RECONNECT_MS) {
      lastWifiAttempt = now;
      Serial.println("WiFi lost — reconnecting");
      WiFi.reconnect();
    }
    delay(50);
    return;
  }

  if (!mqtt.connected()) {
    unsigned long now = millis();
    if (now - lastMqttAttempt >= MQTT_RECONNECT_MS) {
      lastMqttAttempt = now;
      discoveryPublished = false;
      connectMqtt();
    }
  } else {
    mqtt.loop();
  }
}
