#!/usr/bin/env bash
# Run ON the Pi as user pi (or via SSH). Idempotent install of harshu-voice.
set -euo pipefail

# Always install under the pi user home (never /root when invoked via sudo).
PI_HOME="$(getent passwd pi | cut -d: -f6)"
DEST="${PI_HOME}/harshu-voice"
MODEL_URL="https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
MODEL_ZIP="/tmp/vosk-model-small-en-us-0.15.zip"
MODEL_NAME="vosk-model-small-en-us-0.15"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$(id -u)" -eq 0 ]]; then
  echo "Run this script as user pi (not root). Example: bash install_on_pi.sh"
  exit 1
fi

echo "==> Install dir: ${DEST}"
mkdir -p "${DEST}"
cp -a "${SCRIPT_DIR}/harshu_voice.py" "${SCRIPT_DIR}/config.yaml" "${SCRIPT_DIR}/requirements.txt" "${DEST}/"
chmod +x "${DEST}/harshu_voice.py"

echo "==> System packages (alsa-utils, python venv, unzip)"
sudo apt-get update -qq
sudo apt-get install -y -qq alsa-utils python3-venv python3-pip unzip wget

echo "==> Python venv + vosk"
python3 -m venv "${DEST}/venv"
# shellcheck disable=SC1091
source "${DEST}/venv/bin/activate"
pip install -U pip wheel
# Prefer PyPI if piwheels SSL flakes
pip install --retries 5 -r "${DEST}/requirements.txt"

if [[ ! -d "${DEST}/model" ]]; then
  echo "==> Download Vosk small English model (~40MB)"
  wget -q --show-progress -O "${MODEL_ZIP}" "${MODEL_URL}"
  unzip -qo "${MODEL_ZIP}" -d /tmp
  rm -rf "${DEST}/model"
  mv "/tmp/${MODEL_NAME}" "${DEST}/model"
  rm -f "${MODEL_ZIP}"
else
  echo "==> Vosk model already present"
fi

echo "==> Generate beep wav"
"${DEST}/venv/bin/python" "${DEST}/harshu_voice.py" --config "${DEST}/config.yaml" --test-beep || true

echo "==> systemd unit"
sudo cp "${SCRIPT_DIR}/harshu-voice.service" /etc/systemd/system/harshu-voice.service
sudo systemctl daemon-reload
sudo systemctl enable --now harshu-voice.service

echo
echo "Install done. Useful commands:"
echo "  ${DEST}/venv/bin/python ${DEST}/harshu_voice.py --diagnose"
echo "  ${DEST}/venv/bin/python ${DEST}/harshu_voice.py --test-beep"
echo "  ${DEST}/venv/bin/python ${DEST}/harshu_voice.py --test-on"
echo "  ${DEST}/venv/bin/python ${DEST}/harshu_voice.py --test-off"
echo "  sudo systemctl start|stop|status harshu-voice"
echo "  sudo journalctl -u harshu-voice -f"
echo
echo "NOTE: Needs a USB mic/headset (Pi 4 has no 3.5mm mic). Service retries until one appears."
