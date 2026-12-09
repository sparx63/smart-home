#!/usr/bin/env python3
"""
Speak relay ON/OFF on HDMI when MQTT state (or set) changes.

Subscribes to smarthome/relay1/state (preferred) and smarthome/relay1/set
(fallback). Speaks "IN 1 is on" / "IN 1 is off" via Piper neural TTS → aplay
on HDMI. (Not Apple Siri — Piper is the free natural-voice alternative.)
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

LOG = logging.getLogger("relay-tts")

DEFAULT_DEVICE = "plughw:CARD=vc4hdmi0,DEV=0"
DEFAULT_STATE_TOPIC = "smarthome/relay1/state"
DEFAULT_SET_TOPIC = "smarthome/relay1/set"
DEFAULT_ENGINE = "piper"
DEFAULT_PIPER_BIN = "/home/pi/relay-tts/bin/piper"
DEFAULT_PIPER_MODEL = "/home/pi/relay-tts/models/en_US-amy-medium.onnx"
# Compat JSON strips multi-codepoint phonemes for Piper 2023.11 binary
DEFAULT_PIPER_CONFIG = "/home/pi/relay-tts/models/en_US-amy-medium.compat.onnx.json"
DEFAULT_LENGTH_SCALE = 1.2
# Legacy espeak defaults (fallback only)
DEFAULT_VOICE = "en+f3"
DEFAULT_SPEED = 130
DEFAULT_PITCH = 55
PHRASE_ON = "IN 1 is on"
PHRASE_OFF = "IN 1 is off"


def load_config(path: Optional[Path]) -> dict:
    cfg: dict = {}
    if path and path.is_file() and yaml is not None:
        with path.open() as f:
            cfg = yaml.safe_load(f) or {}
    return cfg


def normalize_payload(raw: str) -> Optional[str]:
    s = (raw or "").strip().upper()
    if s in ("ON", "1", "TRUE"):
        return "ON"
    if s in ("OFF", "0", "FALSE"):
        return "OFF"
    return None


def _resolve_piper_bin(piper_bin: str) -> Optional[str]:
    candidate = Path(piper_bin).expanduser()
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    which = shutil.which("piper")
    return which


def _ensure_piper_compat_config(model_path: Path, config_path: Optional[Path]) -> Path:
    """
    Standalone Piper 2023.11 rejects multi-codepoint phoneme keys in 1.5 configs.
    Prefer an explicit compat config; otherwise strip those keys into *.compat.onnx.json.
    """
    import json

    default_json = Path(str(model_path) + ".json")
    if config_path and config_path.is_file():
        return config_path

    src = default_json if default_json.is_file() else None
    if src is None:
        return default_json

    try:
        data = json.loads(src.read_text())
    except (OSError, json.JSONDecodeError):
        return src

    phoneme_map = data.get("phoneme_id_map") or {}
    multi = [k for k in phoneme_map if len(k) != 1]
    if not multi:
        return src

    compat = model_path.with_name(model_path.stem + ".compat.onnx.json")
    if not compat.is_file():
        for k in multi:
            phoneme_map.pop(k, None)
        data["phoneme_id_map"] = phoneme_map
        compat.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        LOG.info("wrote piper compat config %s (stripped %s)", compat.name, multi)
    return compat


def speak(
    text: str,
    device: str,
    engine: str = DEFAULT_ENGINE,
    *,
    piper_bin: str = DEFAULT_PIPER_BIN,
    piper_model: str = DEFAULT_PIPER_MODEL,
    piper_config: str = DEFAULT_PIPER_CONFIG,
    length_scale: float = DEFAULT_LENGTH_SCALE,
    voice: str = DEFAULT_VOICE,
    speed: int = DEFAULT_SPEED,
    pitch: int = DEFAULT_PITCH,
) -> bool:
    """Offline TTS to HDMI via aplay. Returns True if aplay succeeded."""
    if not shutil.which("aplay"):
        LOG.error("aplay not found")
        return False

    wav_path: Optional[Path] = None
    try:
        fd, name = tempfile.mkstemp(suffix=".wav", prefix="relay-tts-")
        os.close(fd)
        wav_path = Path(name)

        use_engine = (engine or DEFAULT_ENGINE).strip().lower()
        if use_engine == "piper":
            bin_path = _resolve_piper_bin(piper_bin)
            model_path = Path(piper_model).expanduser()
            if not bin_path:
                LOG.error("piper binary not found at %s (and not on PATH)", piper_bin)
                return False
            if not model_path.is_file():
                LOG.error("piper model not found: %s", model_path)
                return False
            cfg_arg = Path(piper_config).expanduser() if piper_config else None
            cfg_path = _ensure_piper_compat_config(model_path, cfg_arg if cfg_arg and cfg_arg.is_file() else None)
            # Piper loads bundled libs from its install dir
            env = os.environ.copy()
            lib_dir = str(Path(bin_path).resolve().parent)
            env["LD_LIBRARY_PATH"] = lib_dir + (
                (":" + env["LD_LIBRARY_PATH"]) if env.get("LD_LIBRARY_PATH") else ""
            )
            espeak_data = Path(lib_dir) / "espeak-ng-data"
            cmd = [
                bin_path,
                "--model",
                str(model_path),
                "--config",
                str(cfg_path),
                "--output_file",
                str(wav_path),
                "--length_scale",
                str(length_scale),
                "--quiet",
            ]
            if espeak_data.is_dir():
                cmd.extend(["--espeak_data", str(espeak_data)])
            r = subprocess.run(
                cmd,
                input=text + "\n",
                capture_output=True,
                text=True,
                env=env,
            )
            if r.returncode != 0:
                LOG.error("piper failed: %s", (r.stderr or r.stdout).strip())
                return False
            LOG.info(
                "speak %r → %s (piper model=%s length_scale=%s)",
                text,
                device,
                model_path.name,
                length_scale,
            )
        elif use_engine == "pico2wave" and shutil.which("pico2wave"):
            r = subprocess.run(
                ["pico2wave", "-w", str(wav_path), "-l", "en-US", text],
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                LOG.error("pico2wave failed: %s", (r.stderr or r.stdout).strip())
                return False
            LOG.info("speak %r → %s (pico2wave)", text, device)
        else:
            # Explicit espeak fallback only when configured
            if not shutil.which("espeak-ng") and not shutil.which("espeak"):
                LOG.error("espeak-ng/espeak not found")
                return False
            bin_name = "espeak-ng" if shutil.which("espeak-ng") else "espeak"
            r = subprocess.run(
                [
                    bin_name,
                    "-v",
                    voice,
                    "-s",
                    str(speed),
                    "-p",
                    str(pitch),
                    "-w",
                    str(wav_path),
                    text,
                ],
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                LOG.error("%s failed: %s", bin_name, (r.stderr or r.stdout).strip())
                return False
            LOG.info(
                "speak %r → %s (voice=%s speed=%s pitch=%s)",
                text,
                device,
                voice,
                speed,
                pitch,
            )

        cmd = ["aplay", "-q", "-D", device, str(wav_path)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            LOG.error("aplay failed (%s): %s", r.returncode, (r.stderr or r.stdout).strip())
            return False
        return True
    finally:
        if wav_path is not None:
            try:
                wav_path.unlink(missing_ok=True)
            except OSError:
                pass


class RelayTts:
    def __init__(
        self,
        host: str,
        port: int,
        state_topic: str,
        set_topic: str,
        device: str,
        debounce_s: float,
        engine: str,
        *,
        piper_bin: str = DEFAULT_PIPER_BIN,
        piper_model: str = DEFAULT_PIPER_MODEL,
        piper_config: str = DEFAULT_PIPER_CONFIG,
        length_scale: float = DEFAULT_LENGTH_SCALE,
        voice: str = DEFAULT_VOICE,
        speed: int = DEFAULT_SPEED,
        pitch: int = DEFAULT_PITCH,
    ) -> None:
        self.host = host
        self.port = port
        self.state_topic = state_topic
        self.set_topic = set_topic
        self.device = device
        self.debounce_s = debounce_s
        self.engine = engine
        self.piper_bin = piper_bin
        self.piper_model = piper_model
        self.piper_config = piper_config
        self.length_scale = length_scale
        self.voice = voice
        self.speed = speed
        self.pitch = pitch
        self._lock = threading.Lock()
        self._last_spoken: Optional[str] = None
        self._last_speak_at = 0.0
        self._speaking = False
        self._queued: Optional[str] = None
        self._baseline_set = False
        self._pending_set: Optional[str] = None
        self._pending_set_at = 0.0

    def handle(self, topic: str, payload: str) -> None:
        state = normalize_payload(payload)
        if state is None:
            LOG.debug("ignore non ON/OFF on %s: %r", topic, payload)
            return

        is_state = topic == self.state_topic
        is_set = topic == self.set_topic

        with self._lock:
            # First message after connect is usually retained state — baseline only.
            if not self._baseline_set:
                self._baseline_set = True
                self._last_spoken = state
                self._last_speak_at = time.monotonic()
                LOG.info("baseline state=%s (no speak)", state)
                return

            now = time.monotonic()

            if is_set and not is_state:
                # Prefer waiting briefly for ESP state publish before speaking on set.
                self._pending_set = state
                self._pending_set_at = now
                return

            if is_state:
                self._pending_set = None
                self._speak_locked(state, now)

    def flush_pending_set(self) -> None:
        """If set arrived but no matching state within grace, speak from set."""
        with self._lock:
            now = time.monotonic()
            if self._pending_set is not None and (now - self._pending_set_at) >= 0.8:
                state = self._pending_set
                self._pending_set = None
                self._speak_locked(state, now)
                return
            # Drain debounce-queued state once the quiet window passes.
            if (
                self._queued is not None
                and not self._speaking
                and (now - self._last_speak_at) >= self.debounce_s
            ):
                nxt = self._queued
                self._queued = None
                self._speak_locked(nxt, now)

    def _speak_locked(self, state: str, now: float) -> None:
        # Only announce real transitions (also covers duplicate set+state).
        if state == self._last_spoken and not self._speaking:
            LOG.debug("unchanged skip %s", state)
            return
        if self._speaking:
            # Keep latest desired phrase; play after current utterance ends.
            if state != self._last_spoken:
                self._queued = state
                LOG.debug("queue %s (busy)", state)
            return
        if (now - self._last_speak_at) < self.debounce_s and self._last_spoken is not None:
            # Too soon after last announce — still queue the new state.
            self._queued = state
            LOG.debug("queue %s (debounce)", state)
            return

        phrase = PHRASE_ON if state == "ON" else PHRASE_OFF
        self._speaking = True
        self._queued = None
        self._last_spoken = state
        self._last_speak_at = now

        def _run() -> None:
            try:
                speak(
                    phrase,
                    self.device,
                    self.engine,
                    piper_bin=self.piper_bin,
                    piper_model=self.piper_model,
                    piper_config=self.piper_config,
                    length_scale=self.length_scale,
                    voice=self.voice,
                    speed=self.speed,
                    pitch=self.pitch,
                )
            finally:
                with self._lock:
                    self._speaking = False
                    nxt = self._queued
                    self._queued = None
                    if nxt and nxt != self._last_spoken:
                        # Small gap then announce final state
                        def _follow() -> None:
                            time.sleep(0.15)
                            with self._lock:
                                self._speak_locked(nxt, time.monotonic())

                        threading.Thread(target=_follow, name="tts-follow", daemon=True).start()

        threading.Thread(target=_run, name="tts-speak", daemon=True).start()


def subscribe_loop(svc: RelayTts) -> None:
    """Block on mosquitto_sub for state + set topics."""
    if not shutil.which("mosquitto_sub"):
        LOG.error("mosquitto_sub not found")
        sys.exit(1)

    topics = [svc.state_topic, svc.set_topic]
    cmd = [
        "mosquitto_sub",
        "-h",
        svc.host,
        "-p",
        str(svc.port),
        "-v",
    ]
    for t in topics:
        cmd.extend(["-t", t])

    LOG.info("subscribing %s @ %s:%s", topics, svc.host, svc.port)
    while True:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            while True:
                # Non-blocking-ish: check pending set between lines via timeout select
                line = proc.stdout.readline()
                if line == "" and proc.poll() is not None:
                    err = (proc.stderr.read() if proc.stderr else "") or ""
                    LOG.warning("mosquitto_sub exited %s: %s", proc.returncode, err.strip())
                    break
                if line:
                    line = line.strip()
                    # format: topic payload (payload may contain spaces — ours won't)
                    parts = line.split(" ", 1)
                    if len(parts) != 2:
                        continue
                    topic, payload = parts
                    svc.handle(topic, payload)
                svc.flush_pending_set()
        except Exception:
            LOG.exception("subscribe loop error")
        time.sleep(2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Relay MQTT → HDMI TTS")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent / "relay_tts.yaml",
    )
    parser.add_argument("--test-on", action="store_true", help="Speak ON phrase and exit")
    parser.add_argument("--test-off", action="store_true", help="Speak OFF phrase and exit")
    parser.add_argument("--test-aplay", action="store_true", help="Generate+play ON phrase and exit")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    cfg = load_config(args.config if args.config.is_file() else None)
    mqtt = cfg.get("mqtt") or {}
    host = str(mqtt.get("host") or "127.0.0.1")
    port = int(mqtt.get("port") or 1883)
    state_topic = str(mqtt.get("state_topic") or DEFAULT_STATE_TOPIC)
    set_topic = str(mqtt.get("set_topic") or DEFAULT_SET_TOPIC)
    device = str(cfg.get("playback_device") or DEFAULT_DEVICE)
    debounce_s = float(cfg.get("debounce_seconds") or 1.5)
    engine = str(cfg.get("tts_engine") or DEFAULT_ENGINE)
    piper_bin = str(cfg.get("piper_bin") or DEFAULT_PIPER_BIN)
    piper_model = str(cfg.get("piper_model") or DEFAULT_PIPER_MODEL)
    piper_config = str(cfg.get("piper_config") or DEFAULT_PIPER_CONFIG)
    length_scale = float(cfg.get("piper_length_scale") or DEFAULT_LENGTH_SCALE)
    voice = str(cfg.get("espeak_voice") or DEFAULT_VOICE)
    speed = int(cfg.get("espeak_speed") or DEFAULT_SPEED)
    pitch = int(cfg.get("espeak_pitch") or DEFAULT_PITCH)

    speak_kwargs = dict(
        piper_bin=piper_bin,
        piper_model=piper_model,
        piper_config=piper_config,
        length_scale=length_scale,
        voice=voice,
        speed=speed,
        pitch=pitch,
    )

    if args.test_on or args.test_off or args.test_aplay:
        phrase = PHRASE_OFF if args.test_off else PHRASE_ON
        ok = speak(phrase, device, engine, **speak_kwargs)
        return 0 if ok else 1

    svc = RelayTts(
        host,
        port,
        state_topic,
        set_topic,
        device,
        debounce_s,
        engine,
        **speak_kwargs,
    )
    # Background ticker so pending set flushes even without new MQTT lines
    def _ticker() -> None:
        while True:
            time.sleep(0.25)
            svc.flush_pending_set()

    threading.Thread(target=_ticker, name="tts-ticker", daemon=True).start()
    subscribe_loop(svc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
