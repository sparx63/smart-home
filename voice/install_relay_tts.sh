#!/usr/bin/env bash
# Idempotent install of relay-tts on the Pi (run as user pi).
# Uses Piper neural TTS (not Apple Siri).
set -euo pipefail

PI_HOME="$(getent passwd pi | cut -d: -f6)"
DEST="${PI_HOME}/relay-tts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIPER_VERSION="2023.11.14-2"
MODEL="en_US-amy-medium"
MODEL_BASE="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium"
# Min size for medium onnx (~60MB); abort if truncated download
MODEL_MIN_BYTES=50000000

if [[ "$(id -u)" -eq 0 ]]; then
  echo "Run as user pi (not root)."
  exit 1
fi

echo "==> Install dir: ${DEST}"
mkdir -p "${DEST}/bin" "${DEST}/models"
cp -a "${SCRIPT_DIR}/relay_tts.py" "${SCRIPT_DIR}/relay_tts.yaml" "${DEST}/"
chmod +x "${DEST}/relay_tts.py"

echo "==> Packages (alsa-utils, mosquitto-clients; espeak-ng optional fallback)"
sudo apt-get update -qq
sudo apt-get install -y -qq alsa-utils mosquitto-clients python3-yaml || \
  sudo apt-get install -y -qq alsa-utils mosquitto-clients
sudo apt-get install -y -qq espeak-ng 2>/dev/null || true
sudo apt-get install -y -qq libttspico-utils 2>/dev/null || true

ARCH="$(uname -m)"
case "${ARCH}" in
  aarch64|arm64) PIPER_ARCH="aarch64" ;;
  x86_64|amd64) PIPER_ARCH="x86_64" ;;
  armv7l) PIPER_ARCH="armv7l" ;;
  *) echo "Unsupported arch: ${ARCH}"; exit 1 ;;
esac

if [[ ! -x "${DEST}/bin/piper" ]]; then
  echo "==> Piper binary (${PIPER_ARCH})"
  TMP="$(mktemp -d)"
  curl -fSL --retry 3 -o "${TMP}/piper.tar.gz" \
    "https://github.com/rhasspy/piper/releases/download/${PIPER_VERSION}/piper_linux_${PIPER_ARCH}.tar.gz"
  tar -xzf "${TMP}/piper.tar.gz" -C "${TMP}"
  if [[ -d "${TMP}/piper" ]]; then
    cp -a "${TMP}/piper/." "${DEST}/bin/"
  else
    cp -a "${TMP}/." "${DEST}/bin/"
  fi
  chmod +x "${DEST}/bin/piper"
  rm -rf "${TMP}"
fi

download_model() {
  local url="$1" out="$2" min_bytes="${3:-0}"
  rm -f "${out}.part"
  curl -fL --retry 3 --retry-delay 2 \
    -H "Accept: application/octet-stream" \
    -o "${out}.part" \
    "${url}?download=true"
  local sz
  sz="$(stat -c%s "${out}.part")"
  if [[ "${min_bytes}" -gt 0 && "${sz}" -lt "${min_bytes}" ]]; then
    echo "ERROR: ${out} truncated (${sz} < ${min_bytes})"
    rm -f "${out}.part"
    exit 1
  fi
  mv "${out}.part" "${out}"
  echo "OK ${out} (${sz} bytes)"
}

if [[ ! -f "${DEST}/models/${MODEL}.onnx" ]] || \
   [[ "$(stat -c%s "${DEST}/models/${MODEL}.onnx")" -lt "${MODEL_MIN_BYTES}" ]]; then
  echo "==> Piper model ${MODEL}"
  download_model "${MODEL_BASE}/${MODEL}.onnx" \
    "${DEST}/models/${MODEL}.onnx" "${MODEL_MIN_BYTES}"
fi
if [[ ! -f "${DEST}/models/${MODEL}.onnx.json" ]]; then
  download_model "${MODEL_BASE}/${MODEL}.onnx.json" \
    "${DEST}/models/${MODEL}.onnx.json" 1000
fi

# Strip multi-codepoint phonemes for standalone Piper 2023.11
python3 - <<PY
import json
from pathlib import Path
src = Path("${DEST}/models/${MODEL}.onnx.json")
compat = Path("${DEST}/models/${MODEL}.compat.onnx.json")
d = json.loads(src.read_text())
m = d.get("phoneme_id_map") or {}
for k in [k for k in m if len(k) != 1]:
    del m[k]
d["phoneme_id_map"] = m
compat.write_text(json.dumps(d, ensure_ascii=False, indent=2))
print("wrote", compat)
PY

echo "==> HDMI Piper TTS smoke test"
python3 "${DEST}/relay_tts.py" --config "${DEST}/relay_tts.yaml" --test-on || true

echo "==> systemd unit"
sudo cp "${SCRIPT_DIR}/relay-tts.service" /etc/systemd/system/relay-tts.service
sudo systemctl daemon-reload
sudo systemctl enable --now relay-tts.service

echo
echo "Install done (Piper neural TTS — not Apple Siri)."
echo "  Model: ${MODEL}"
echo "  sudo systemctl start|stop|restart|status relay-tts"
echo "  sudo journalctl -u relay-tts -f"
echo "  mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/state -m ON"
echo "  mosquitto_pub -h 127.0.0.1 -t smarthome/relay1/state -m OFF"
echo
echo "Does not modify harshu-voice, Mosquitto, or Home Assistant."
