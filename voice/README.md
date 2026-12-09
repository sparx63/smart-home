# harshu-voice (offline)

Wake word **“harry”** → beep on **TV HDMI** → speak **turn on / turn off** into the earphone mic → MQTT `smarthome/relay1/set`.

Runs on the Pi at `/home/pi/harshu-voice/` with systemd `harshu-voice.service`. Uses **Vosk** small English model (no cloud).

## Hardware caveat (important)

`arecord -l` on this Pi showed **no capture devices**. The Raspberry Pi **4 has no microphone on the 3.5 mm jack** (headphones-only).  

You need a **USB headset** or **USB audio adapter with mic** plugged into the Pi. After that:

```bash
arecord -l
# set capture_device in config.yaml if auto-detect is wrong
```

Playback beep uses HDMI: `plughw:CARD=vc4hdmi0,DEV=0` (edit `playback_device` in `config.yaml`).

## Service

```bash
sudo systemctl enable --now harshu-voice
sudo systemctl start harshu-voice
sudo systemctl stop harshu-voice
sudo systemctl status harshu-voice
sudo journalctl -u harshu-voice -f
```

Without a USB mic the service stays running and retries every 15s (check the journal). After plugging a headset, wake listening starts automatically.

## Manual / test CLI

```bash
cd /home/pi/harshu-voice
./venv/bin/python harshu_voice.py --diagnose
./venv/bin/python harshu_voice.py --test-beep   # HDMI beep
./venv/bin/python harshu_voice.py --test-on     # MQTT ON (+ 1 confirm beep)
./venv/bin/python harshu_voice.py --test-off    # MQTT OFF (+ 2 confirm beeps)
./venv/bin/python harshu_voice.py               # live listen loop
```

## Example phrases

| Stage | Say |
|-------|-----|
| Wake | “harry” (also try “hairy” / “hari” if STT drifts) |
| On | “turn on”, “switch on”, “on” |
| Off | “turn off”, “switch off”, “off” |

Confirm beeps on HDMI: **1** = ON, **2** = OFF.

## Accuracy limits

Vosk small English does not know a proper-name wake word. Matching uses substring / phonetic variants in `config.yaml` → `wake_phrases`. Add whatever the logs show when you say “harry”. Quiet room + headset mic works best; expect occasional false/missed wakes.

## Config

Edit `/home/pi/harshu-voice/config.yaml` (mirrored in this folder) for ALSA device names, MQTT host/topic, listen window, and wake phrases — no code edit required.

## Install (on Pi)

From this repo folder copied to the Pi, or after `rsync`:

```bash
bash /home/pi/harshu-voice-src/install_on_pi.sh
# or from workspace sync target
```

Does **not** modify Mosquitto, Home Assistant, or Docker.

---

## Relay TTS (`relay-tts`)

When the relay state changes (HA UI, `:8080` page, voice, or `mosquitto_pub`), the Pi speaks on **TV HDMI**:

| State | Phrase |
|-------|--------|
| ON | “IN 1 is on” |
| OFF | “IN 1 is off” |

- **Service:** `relay-tts.service` → `/home/pi/relay-tts/`
- **MQTT:** prefers `smarthome/relay1/state`; also watches `smarthome/relay1/set` if state is missing
- **Audio:** **Piper** neural TTS (`en_US-amy-medium` + compat config, `length_scale=1.2`) → `aplay -D plughw:CARD=vc4hdmi0,DEV=0`
- **Not Apple Siri** — Siri is proprietary Apple software and cannot run on the Pi; Piper is the free neural female-English alternative
- **Debounce:** ignores unchanged / rapid duplicates (~1.5s); no overlap while speaking
- Independent of `harshu-voice` (does not replace wake-word control)

```bash
sudo systemctl enable --now relay-tts
sudo systemctl restart relay-tts
sudo systemctl status relay-tts
sudo journalctl -u relay-tts -f

# Manual TTS check (HDMI)
cd /home/pi/relay-tts
python3 relay_tts.py --test-on
python3 relay_tts.py --test-off

# Trigger via MQTT (after baseline, toggling state speaks)
mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/state -m ON
mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/state -m OFF
```

Install:

```bash
bash /path/to/voice/install_relay_tts.sh
```
