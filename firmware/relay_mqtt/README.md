# relay_mqtt — ESP32 Wi-Fi + MQTT relay (GPIO26)

Active-LOW relay on **GPIO26**. Boots **OFF** (pin HIGH). No auto-click.

Configures **2.4 GHz Wi-Fi** and **MQTT broker IP** via **WiFiManager** captive portal (no password in source).

## Flash

```bash
cd "/home/mithul/Desktop/smart home/firmware/relay_mqtt"
# if needed: pkexec chmod 666 /dev/ttyUSB0
arduino-cli compile --fqbn esp32:esp32:esp32 .
arduino-cli upload -p /dev/ttyUSB0 --fqbn esp32:esp32:esp32:UploadSpeed=115200 .
arduino-cli monitor -p /dev/ttyUSB0 -c baudrate=115200
```

Libraries: `WiFiManager`, `PubSubClient` (`arduino-cli lib install "WiFiManager" "PubSubClient"`).

## First boot / Wi-Fi setup

1. ESP opens AP **`SmartHome-Relay1`** (phone join; captive portal, or open `http://192.168.4.1`).
2. Enter your phone hotspot / router **2.4 GHz** SSID + password.
3. Set **MQTT broker IP** to the Raspberry Pi (or PC) running Mosquitto / HA MQTT — and port **1883** if default.
4. Save. ESP joins Wi-Fi and connects to MQTT. Serial prints `WiFi OK` / `MQTT connected`.

To re-open the portal later: erase NVS / hold reset while clearing Wi-Fi, or flash again after `WiFi.disconnect(true)` wipe — simplest: hold **BOOT** and use a wipe sketch, or erase flash:

```bash
esptool.py --port /dev/ttyUSB0 erase_region 0x9000 0x5000   # NVS (approx; or full erase_flash)
```

Or from Serial: power-cycle while joining a missing SSID until portal returns (WiFiManager opens portal if saved network fails within connect timeout — after many fails you may need erase).

## MQTT topics

| Topic | Direction | Payload |
|-------|-----------|---------|
| `smarthome/relay1/set` | subscribe | `ON` / `OFF` or `1` / `0` |
| `smarthome/relay1/state` | publish (retain) | `ON` / `OFF` |
| `smarthome/relay1/availability` | publish (retain) | `online` / `offline` (LWT) |

Optional HA discovery on connect: `homeassistant/switch/smarthome_relay1/config`.

## mosquitto_pub / sub (from any PC on the LAN)

```bash
# replace BROKER with Pi IP
mosquitto_pub -h BROKER -t smarthome/relay1/set -m ON
mosquitto_pub -h BROKER -t smarthome/relay1/set -m OFF
mosquitto_sub -h BROKER -t 'smarthome/relay1/#' -v
```

## Home Assistant MQTT switch (YAML)

Enable **Settings → Devices & Services → MQTT** (Mosquitto broker add-on or external broker). Then either rely on auto-discovery, or add:

```yaml
mqtt:
  switch:
    - name: "Smart Home Relay 1"
      unique_id: smarthome_relay1
      command_topic: "smarthome/relay1/set"
      state_topic: "smarthome/relay1/state"
      availability_topic: "smarthome/relay1/availability"
      payload_on: "ON"
      payload_off: "OFF"
      payload_available: "online"
      payload_not_available: "offline"
      retain: true
```

Restart HA / reload MQTT entities after editing `configuration.yaml`.

## If Pi / Home Assistant / MQTT is not ready yet

1. Flash and configure Wi-Fi anyway (portal). Leave MQTT IP as a guess or your PC’s LAN IP.
2. On a laptop (same 2.4/LAN network), install Mosquitto temporarily:

   ```bash
   sudo apt install mosquitto mosquitto-clients
   # ensure listener 1883 allows LAN (local config); then:
   mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/set -m ON
   ```

3. Point the ESP’s MQTT IP at that laptop until the Pi broker is up.
4. When HA is ready on the Pi: install **Mosquitto broker** add-on (or MQTT integration), set the ESP portal MQTT IP to the **Pi’s IP**, reboot ESP.
