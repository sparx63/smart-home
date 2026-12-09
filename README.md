# Smart Home Dual-Control

Low-voltage prototype only. **No mains. No wall-switch wiring** (deferred — see Next phase).

## Status — software phone/web control COMPLETE

| Piece | State |
|-------|--------|
| ESP32 + relay IN1 (GPIO26, active-LOW) | Working (click / MQTT) |
| Pi Mosquitto | `0.0.0.0:1883`, anonymous LAN |
| Home Assistant (Docker) | Running on Pi, MQTT → relay1 switch |
| Phone / web UI | HA at port **8123**; optional quick toggle at **8080** |

---

## Phone / web — open and toggle (no Pi keyboard)

1. Join the **same Wi‑Fi / hotspot LAN** as the Pi and ESP (ESP needs **2.4 GHz**).
2. On the phone browser open: **http://10.176.53.231:8123**
3. First visit: log in with the owner account created at setup (`admin` — password was set during onboarding; change it in HA **Profile** if you want).
4. Open **Overview** (or **Settings → Devices & services → MQTT → Smart Home ESP32 Relay**) and toggle **Smart Home Relay 1**. You should hear the relay click.
5. Optional no-login quick page: **http://10.176.53.231:8080** (ON/OFF buttons → same MQTT topics).

Official companion apps (iOS/Android) can also point at `http://10.176.53.231:8123` on the LAN.

---

## Working architecture

| Link | How it works |
|------|----------------|
| Phone / laptop ↔ Pi | HTTP to Home Assistant (`:8123`) or quick toggle (`:8080`) |
| Pi ↔ ESP32 | **Wi‑Fi / LAN MQTT only** (Mosquitto `:1883`). **No GPIO cable** Pi↔ESP |
| ESP32 → relay | GPIO26 → `IN1` (active-LOW), shared GND + coil 5V |
| Relay → load | Dry contacts COM/NO — **LV only** this stage |

**Last action wins** (HA UI, quick web page, or `mosquitto_pub`); ESP owns the pin and publishes `smarthome/relay1/state`.

```mermaid
flowchart LR
  subgraph UI["User"]
    Phone["Phone / web<br/>HA :8123"]
  end
  subgraph Hub["Raspberry Pi 4 — 10.176.53.231"]
    HA["Home Assistant<br/>Docker :8123"]
    MQTT["Mosquitto :1883"]
    Quick["Optional web toggle :8080"]
  end
  subgraph Field["Field / ELV"]
    ESP["ESP32 10.176.53.5<br/>relay_mqtt"]
    Relay["4-ch relay IN1"]
  end
  Phone <-->|"Wi-Fi LAN"| HA
  Phone --> Quick
  Quick --> MQTT
  HA <--> MQTT
  MQTT <-->|"smarthome/relay1/*"| ESP
  ESP -->|"GPIO26"| Relay
```

### Hub services (Pi)

| Service | Detail |
|---------|--------|
| SSH | User **`pi`** @ `10.176.53.231` (hostname `raspberrypi2`; do **not** use `raspberrypi2` as the SSH username) |
| Mosquitto | System package; LAN listener kept in `/etc/mosquitto/conf.d/open.conf` |
| Home Assistant | Docker `ghcr.io/home-assistant/home-assistant:stable`, `--network=host`, config `/home/pi/homeassistant`, restart `unless-stopped` |
| Quick toggle | systemd `relay-web-toggle.service` → `scripts/relay_web_toggle.py` |
| TV kiosk | Chromium fullscreen → `http://127.0.0.1:8080/` at login (`kiosk/`; autostart `~/.config/autostart/smart-home-kiosk.desktop`) |
| Voice (harshu) | systemd `harshu-voice.service` → `/home/pi/harshu-voice/` (Vosk offline; needs USB mic) |
| Relay TTS | systemd `relay-tts.service` → `/home/pi/relay-tts/` (HDMI1 “IN 1 is on/off” on state change) |
| Setup helper | `scripts/ha_setup.sh` (onboarding + MQTT flow; already run once) |

### MQTT topics

| Topic | Role |
|-------|------|
| `smarthome/relay1/set` | Command `ON` / `OFF` |
| `smarthome/relay1/state` | Retained state |
| `smarthome/relay1/availability` | `online` / `offline` |
| `homeassistant/switch/smarthome_relay1/config` | HA discovery (auto entity) |

HA entity (discovery): `switch.smart_home_esp32_relay_smart_home_relay_1`

---

## Your hardware (confirmed)

| Item | Detail |
|------|--------|
| Hub | Raspberry Pi 4 + Home Assistant (TV as HDMI display) |
| Field MCU | **ESP32 DevKit** (USB–UART: **Silicon Labs CP2102** → `/dev/ttyUSB0` on the PC). Old **NodeMCU V3 (ESP8266)** retired after power/boot failure. |
| Relay | **4-channel 5V** module, **Tongling JQC-3FF-S-Z** coils (5VDC, 10A/250VAC rated — we use LV only) |
| Isolation | Optocouplers (**817C**) per channel; status LEDs D1–D4 |
| Headers | Control: **GND, IN1–IN4, VCC**. Power: **JD-VCC / VCC / GND** with yellow jumper |
| Jumper now | Yellow cap shorts **VCC ↔ JD-VCC** = common-power mode — **remove** for the preferred isolated wiring below |

**Stage 1 uses IN1 only.** Leave IN2–IN4 unconnected.

---

## Recommended Stage-1 wiring (YOUR board) — **ESP32**

NodeMCU **D1 (GPIO5)** is **not** the right silk for ESP32. Use a safe ESP32 GPIO below.

### Prefer: isolated coil supply (remove yellow jumper)

```
  [Separate 5V USB adapter / bench supply]
        │
        ├──► JD-VCC   (coil +)
        └──► GND      (coil −) ──┐
                                 │  common GND
  [ESP32 DevKit]                 │
     USB (5V via onboard regulator) │
     GND ────────────────────────┤──► relay GND (logic header)
     3V3 ───────────────────────────► relay VCC  (logic / opto side)
     GPIO26 (or GPIO18) ────────────► relay IN1
```

1. **Remove** the yellow jumper between **VCC** and **JD-VCC**.  
2. **JD-VCC** → external **5V** (coil supply).  
3. **VCC** (6-pin header) → ESP32 **3V3** (logic / opto side only — light current).  
4. **GND** (control header) → ESP32 **GND** (and share with the 5V adapter GND).  
5. **IN1** → ESP32 **GPIO26** (preferred) or **GPIO18**.  
6. Leave **IN2–IN4** open.

**Do not** power the four relay coils from ESP32 **3V3**. Coils need ~5V and can brown out or reset the MCU.

### Alternate: shared 5V (jumper ON) — OK for a quick click test only

**Current working click-test wiring (confirmed):**

| Connection | Wire |
|------------|------|
| Yellow jumper | **ON** (VCC ↔ JD-VCC) |
| Relay IN-header **VCC** | external / rail **5V** (not ESP 3V3) |
| Relay **GND** | ESP32 **GND** (common) |
| Relay **IN1** | ESP32 **GPIO26** |
| ESP32 power | USB only — **do not** tie ESP **3V3** to relay VCC in this mode |

Keep the yellow **VCC↔JD-VCC** jumper. Feed **one** decent **5V** into relay **VCC**, share **GND**, **GPIO26→IN1**.

**Caveats:** coil inrush can reset the ESP if everything hangs off a weak laptop USB port. Prefer the isolated setup above for anything beyond a click test.

### Load side (COM / NO) — never through the ESP

```
  [12V PSU +] ──► motor / LED strip +
  [12V PSU −] ──► motor / LED strip −  (via relay if switching −, or:)

  Typical low-side or high-side dry-contact switch:
    PSU+ → load+ → load− → relay COM
    relay NO → PSU−
  (or switch the + side the same way — either is fine for DC LV)
```

- Motor / strip power is **only** on relay **COM/NO**.  
- **Never** route 12V through NodeMCU pins.  
- DC motor: put a **flyback diode** across the motor terminals (cathode to +, anode to −) to kill back-EMF.  
- Motors have **inrush** — for first success, skip the motor (see First load below).

---

## Old NodeMCU (ESP8266) blue blink then off — retired

The previous NodeMCU failed to stay powered (blue blink then off). **Use the ESP32 going forward.** Keep the triage below only if you resurrect the 8266:

1. Different data USB cable / port; bare board (no GPIO/relay).  
2. External 5V USB wall adapter.  
3. Hold **FLASH** on plug/reset (GPIO0 low) → download mode.  
4. Serial at **115200** — any boot text = alive.  
5. Else mark board suspect; stick with ESP32.

---

## First load (safer than the 12V motor)

| Priority | Load | Why |
|----------|------|-----|
| **Best first** | **No load** — listen for relay **click**, watch channel LED | Proves IN1 + coil power with zero electrical risk |
| **Next** | Small **5–12V LED strip** or **12V lamp** on COM/NO with its own PSU | Visible proof; low inrush |
| **Later** | **12V motor** on COM/NO + **separate 12V PSU** + **flyback diode** | OK only after click + LED work |

Motor is fine as a switched load **only** on the relay contacts with its own supply — never through the ESP. Defer it until the click test passes.

---

## Raspberry Pi power

**Yes — change the PSU before long Home Assistant sessions.**

Phone chargers are often 5V / 1–2A and soft under HDMI + Wi-Fi + HA load. Use an **official Raspberry Pi 5V / 3A USB-C** supply (or equivalent quality). Keep the TV as display; fix **power**, not the HDMI cable.

---

## Phone hotspot — ESP32 needs 2.4 GHz

Typical ESP32 modules have **no 5 GHz Wi‑Fi**. If the hotspot is dual-band:

- Prefer a phone setting that **separates** bands (e.g. “2.4 GHz” / “5 GHz” SSIDs, or “compatibility / maximize compatibility”).  
- Connect phones/laptops to 5 GHz if you want; put the **ESP32 on the 2.4 GHz SSID** only.  
- If the phone merges bands into one SSID, some ESPs fail to join — enable **2.4-only** hotspot or a separate 2.4 name when available.  
- Keep the ESP near the phone for the first join; avoid 5 GHz-only guest modes.

Pi and phone can use either band; only the ESP is stuck on 2.4.

---

## Recommended ESP32 pins (current board)

| Function | Pin label (DevKit) | GPIO | Notes |
|----------|--------------------|------|--------|
| Relay `IN1` | **GPIO26** (or **D26**) | **GPIO26** | **Use this for Stage 1** |
| Alternate `IN1` | **GPIO18** | **GPIO18** | Fine if 26 is awkward to reach |
| Common ground | **GND** | — | Must share with relay + external 5V GND |
| Logic to relay `VCC` | **3V3** | — | Opto/logic side only after jumper removed |
| ESP power | USB (onboard 5V→3V3) | — | Never put 5V onto **3V3** pin |

**Avoid for relay IN (strapping / special):** GPIO0, GPIO2, GPIO12, GPIO15 (boot straps); GPIO1/GPIO3 (USB serial TX/RX); GPIO6–11 (flash). Prefer **GPIO26** or **GPIO18**.

### PC serial note (this machine)

- USB: **Silicon Labs CP2102** (`10c4:ea60`)  
- Port: **`/dev/ttyUSB0`** (also `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0`)  
- Monitor baud: **115200**  
- If `Permission denied`: user is not in `dialout` until re-login after `sudo usermod -aG dialout $USER`. Temporary: `sudo chmod 666 /dev/ttyUSB0` or prefix upload/monitor with `sudo`.

### Flash MQTT control firmware (recommended)

Sketch: `firmware/relay_mqtt/` — **active-LOW** GPIO26, boots **OFF**, **no auto-toggle**. **WiFiManager** captive portal for 2.4 GHz Wi‑Fi + MQTT broker IP. Full detail: [`firmware/relay_mqtt/README.md`](firmware/relay_mqtt/README.md).

```bash
cd "/home/mithul/Desktop/smart home/firmware/relay_mqtt"
# If Permission denied: pkexec chmod 666 /dev/ttyUSB0
arduino-cli lib install "WiFiManager" "PubSubClient"   # once
arduino-cli compile --fqbn esp32:esp32:esp32 .
arduino-cli upload -p /dev/ttyUSB0 --fqbn esp32:esp32:esp32:UploadSpeed=115200 .
arduino-cli monitor -p /dev/ttyUSB0 -c baudrate=115200
```

After flash: join AP **`SmartHome-Relay1`**, enter **2.4 GHz** SSID/password + Pi/MQTT IP (port 1883). Control via HA or:

```bash
mosquitto_pub -h BROKER_IP -t smarthome/relay1/set -m ON
mosquitto_pub -h BROKER_IP -t smarthome/relay1/set -m OFF
```

**MQTT topics:** `smarthome/relay1/set` (ON/OFF), `smarthome/relay1/state` (retain), optional HA discovery.

**HA:** MQTT integration points at localhost Mosquitto; relay entity comes from **auto-discovery** (already live). Manual YAML is optional fallback only — see `firmware/relay_mqtt/README.md`.

### Legacy: flash click-test firmware (GPIO26 toggle)

Sketch: `firmware/relay_click_test/` — toggles every **2 s** (bench only).

```bash
cd "/home/mithul/Desktop/smart home/firmware/relay_click_test"
arduino-cli compile --fqbn esp32:esp32:esp32 ./relay_click_test
# If Permission denied on /dev/ttyUSB0:
pkexec chmod 666 /dev/ttyUSB0
arduino-cli upload -p /dev/ttyUSB0 --fqbn esp32:esp32:esp32:UploadSpeed=115200 ./relay_click_test
arduino-cli monitor -p /dev/ttyUSB0 -c baudrate=115200
```

### Legacy NodeMCU V3 (ESP8266) — do not mix with ESP32 silk

| Function | Pin | GPIO | Notes |
|----------|-----|------|--------|
| Relay `IN1` | **D1** | **GPIO5** | Old Stage 1 only |
| Alternate | **D2** | **GPIO4** | — |

**ESP32 GPIO5 ≠ NodeMCU “D1” silk.** If docs say “D1→IN1”, that was for the old 8266.

---

## First power-on checklist

1. [ ] Pi on **5V/3A USB-C** (not phone charger for long HA use).  
2. [ ] Hotspot or router: **2.4 GHz** SSID for the ESP.  
3. [ ] ESP32 alone enumerates on PC USB (**CP2102** / `/dev/ttyUSB0`) and stays powered.  
4. [ ] Relay: yellow jumper **removed**; JD-VCC = external 5V; VCC = ESP **3V3**; GND common; **GPIO26 → IN1**.  
5. [ ] First test: **no load** on COM/NO — confirm click / channel LED.  
6. [ ] Then optional LED strip / lamp; motor last (+ flyback diode).  
7. [ ] **No** Pi↔ESP GPIO jumper for control (Wi-Fi only).  
8. [ ] **No** mains / wall-switch work this stage.

---

## Explicit exclusions / deferred (next phase)

Out of scope for this **COMPLETE** software milestone:

- **Wall-switch wiring** / 2-way or dual-control physical switch loops  
- **Household mains** on ESP GPIO, breadboard rails, or relay logic side  
- **Motor / heavy load** on COM/NO until LV click + LED path is trusted  

Stage wiring remains LV-only. Software path (phone → HA/MQTT → ESP → relay click) is done.

---

## Voice control (harshu → relay)

Offline wake word **“harshu”** on the Pi → beep on **TV HDMI** → “turn on” / “turn off” on the headset mic → same MQTT topic as HA. Docs & code: [`voice/`](voice/).

| Item | Detail |
|------|--------|
| Runtime | `/home/pi/harshu-voice/` |
| Service | `sudo systemctl start\|stop\|status harshu-voice` (enabled on boot) |
| Playback | HDMI0 `plughw:CARD=vc4hdmi0,DEV=0` — **beep verified** |
| MQTT path | `--test-on` / `--test-off` — **verified** (`smarthome/relay1/set`) |
| Mic | **USB headset required** — Pi 4 has no mic on 3.5 mm TRRS; service retries every 15s until one appears |
| Phrases | Wake: “harshu”; On: “turn on” / “on”; Off: “turn off” / “off” (confirm: 1 beep = ON, 2 = OFF) |

```bash
# On Pi
cd /home/pi/harshu-voice
./venv/bin/python harshu_voice.py --diagnose
./venv/bin/python harshu_voice.py --test-beep
./venv/bin/python harshu_voice.py --test-on
./venv/bin/python harshu_voice.py --test-off
sudo journalctl -u harshu-voice -f
```

### Relay state TTS (HDMI announce)

Independent service: on `smarthome/relay1/state` change → speaks **“IN 1 is on”** / **“IN 1 is off”** on the TV. Also watches `set` if state is missing. See [`voice/README.md`](voice/README.md).

| Item | Detail |
|------|--------|
| Service | `relay-tts` (`sudo systemctl restart\|status relay-tts`) |
| Runtime | `/home/pi/relay-tts/` |
| Phrases | ON → “IN 1 is on”; OFF → “IN 1 is off” |
| Audio | Piper `en_US-amy-medium` + `aplay` on `plughw:CARD=vc4hdmi1,DEV=0` |

### TV kiosk (visual UI on HDMI)

At graphical login (labwc / Wayland), Chromium opens fullscreen on the TV with the polished **Smart Home** page (no HA login). Docs: [`kiosk/README.md`](kiosk/).

| Item | Detail |
|------|--------|
| URL shown | `http://127.0.0.1:8080/` |
| Autostart | `~/.config/autostart/smart-home-kiosk.desktop` → `lwrespawn` + `~/smart-home-kiosk/start-kiosk.sh` |
| Disable | `rm ~/.config/autostart/smart-home-kiosk.desktop` then `pkill -f 'chromium.*127.0.0.1:8080'` |

---

## Ops cheatsheet

```bash
# SSH (from laptop) — user is pi, not the hostname
ssh pi@10.176.53.231

# HA container
sudo docker ps --filter name=homeassistant
sudo docker logs -f homeassistant

# MQTT smoke test
mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/set -m ON
mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/set -m OFF
```

Prefer isolated coil supply (yellow jumper off) for longer runs; keep Pi on a solid **5V/3A** USB‑C supply for HA + Wi‑Fi + HDMI.
