# Smart Home TV kiosk

Opens the no-login relay UI (`http://127.0.0.1:8080/`) fullscreen on the Pi HDMI TV at graphical login.

## Detected environment

| Item | Value |
|------|--------|
| Desktop | **labwc** (Wayland) via LightDM |
| Autostart | `~/.config/autostart/smart-home-kiosk.desktop` (via `lxsession-xdg-autostart`) |
| Browser | Chromium `--kiosk --app=…` |
| Crash restart | `lwrespawn` |
| TTS audio | Unchanged — `aplay -D plughw:CARD=vc4hdmi1,DEV=0` |

## What shows on the TV

Chromium kiosk → **Smart Home** page with large status + ON/OFF for Relay 1.

## Install / update on Pi

```bash
# from this repo folder synced to the Pi, or after scp/rsync of kiosk/
bash /home/pi/smart-home-kiosk-src/install_on_pi.sh
# or:
bash kiosk/install_on_pi.sh
```

Then log out/in, or start once:

```bash
/usr/bin/lwrespawn /home/pi/smart-home-kiosk/start-kiosk.sh &
```

## Disable

```bash
rm -f ~/.config/autostart/smart-home-kiosk.desktop
pkill -f 'chromium.*127.0.0.1:8080' || true
```

## Notes

- Prefers `:8080` (no HA login). HA remains at `:8123` for phones.
- Cursor is hidden via CSS on the page.
- Do not commit Pi passwords; SSH credentials stay out of git.
