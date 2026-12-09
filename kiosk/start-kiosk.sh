#!/usr/bin/env bash
# Full-screen Chromium kiosk for the Smart Home TV (HDMI / labwc Wayland).
# TTS keeps using ALSA plughw:CARD=vc4hdmi1 — this only opens a visual UI.
set -euo pipefail

URL="${SMART_HOME_KIOSK_URL:-http://127.0.0.1:8080/}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
export DISPLAY="${DISPLAY:-:0}"

log() { printf '[smart-home-kiosk] %s\n' "$*" >&2; }

# Wait for graphical session + relay web UI (boot can race both).
for _ in $(seq 1 90); do
  if [[ -S "${XDG_RUNTIME_DIR}/${WAYLAND_DISPLAY}" ]] || [[ -S /tmp/.X11-unix/X0 ]]; then
    if curl -sf --max-time 1 "${URL}" >/dev/null 2>&1; then
      break
    fi
  fi
  sleep 1
done

# Prefer HDMI1 sink in PipeWire when present (does not affect aplay TTS device).
if command -v wpctl >/dev/null 2>&1; then
  sink_id="$(wpctl status 2>/dev/null | awk '
    /Sinks:/ {in_sinks=1; next}
    /Sources:/ {in_sinks=0}
    in_sinks && /hdmi|HDMI|vc4/ && /1|hdmi1|HDMI 1/ {gsub(/[^0-9]/,"",$1); if($1!=""){print $1; exit}}
  ' || true)"
  # Fallback: any Built-in Audio that is not Headphones if we can find HDMI by inspect
  if [[ -z "${sink_id}" ]]; then
    for id in $(wpctl status 2>/dev/null | awk '/Sinks:/,/Sources:/ {if ($1 ~ /^[.*]*[0-9]+/){gsub(/[^0-9]/,"",$1); print $1}}'); do
      info="$(wpctl inspect "$id" 2>/dev/null || true)"
      if printf '%s' "$info" | grep -qiE 'vc4hdmi1|hdmi-1|HDMI 1'; then
        sink_id="$id"
        break
      fi
    done
  fi
  if [[ -n "${sink_id}" ]]; then
    wpctl set-default "$sink_id" 2>/dev/null || true
    wpctl set-mute "$sink_id" 0 2>/dev/null || true
    wpctl set-volume "$sink_id" 0.7 2>/dev/null || true
    log "PipeWire default sink -> ${sink_id}"
  fi
fi

CHROMIUM="$(command -v chromium || command -v chromium-browser || true)"
if [[ -z "${CHROMIUM}" ]]; then
  log "chromium not found"
  exit 1
fi

# Ozone: Wayland when available (Raspberry Pi OS labwc), else X11.
ozone=(--ozone-platform=wayland)
if [[ ! -S "${XDG_RUNTIME_DIR}/${WAYLAND_DISPLAY}" ]]; then
  ozone=(--ozone-platform=x11)
fi

log "opening ${URL}"
exec "${CHROMIUM}" \
  "${ozone[@]}" \
  --kiosk \
  --app="${URL}" \
  --start-fullscreen \
  --noerrdialogs \
  --disable-infobars \
  --disable-session-crashed-bubble \
  --disable-restore-session-state \
  --disable-features=TranslateUI \
  --check-for-update-interval=31536000 \
  --autoplay-policy=no-user-gesture-required \
  --no-first-run \
  --no-default-browser-check \
  "${URL}"
