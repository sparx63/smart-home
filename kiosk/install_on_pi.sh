#!/usr/bin/env bash
# Install Smart Home TV kiosk on this Pi (run as user pi).
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${HOME}/smart-home-kiosk"
AUTOSTART="${HOME}/.config/autostart"

mkdir -p "${DEST}" "${AUTOSTART}"
install -m 0755 "${SRC}/start-kiosk.sh" "${DEST}/start-kiosk.sh"
install -m 0644 "${SRC}/smart-home-kiosk.desktop" "${AUTOSTART}/smart-home-kiosk.desktop"
# Keep a copy of the desktop file next to the script for reference.
install -m 0644 "${SRC}/smart-home-kiosk.desktop" "${DEST}/smart-home-kiosk.desktop"
install -m 0644 "${SRC}/README.md" "${DEST}/README.md" 2>/dev/null || true

# Sync polished UI into the live relay web toggle if present (skip no-op copy).
UI_SRC="$(cd "${SRC}/.." && pwd)/scripts/relay_web_toggle.py"
UI_DST="${HOME}/scripts/relay_web_toggle.py"
if [[ -f "${UI_SRC}" ]]; then
  mkdir -p "${HOME}/scripts"
  if [[ "$(realpath -m "${UI_SRC}")" != "$(realpath -m "${UI_DST}")" ]]; then
    install -m 0755 "${UI_SRC}" "${UI_DST}"
  fi
  if systemctl is-active --quiet relay-web-toggle.service 2>/dev/null; then
    if command -v sudo >/dev/null 2>&1; then
      sudo -n systemctl restart relay-web-toggle.service 2>/dev/null \
        || echo "Restart relay-web-toggle manually: sudo systemctl restart relay-web-toggle"
    fi
  fi
fi

echo "Installed kiosk -> ${DEST}"
echo "Autostart -> ${AUTOSTART}/smart-home-kiosk.desktop"
echo "URL: http://127.0.0.1:8080/"
echo "Disable: rm ${AUTOSTART}/smart-home-kiosk.desktop && pkill -f 'chromium.*127.0.0.1:8080' || true"
