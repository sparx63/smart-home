#!/usr/bin/env python3
"""
Offline wake-word + command voice control for the smart-home relay.

Wake: listen for "harry" (and phonetic variants) via Vosk.
Then: HDMI beep → short mic capture → ON/OFF → MQTT publish.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger("harshu-voice")

DEFAULT_CONFIG = ROOT / "config.yaml"

# ON / OFF phrase heuristics (substring match on lowercased STT)
ON_PATTERNS = (
    r"\bturn\s+on\b",
    r"\bswitch\s+on\b",
    r"\blight\s+on\b",
    r"\brelay\s+on\b",
    r"\bpower\s+on\b",
    r"\bon\b",
)
OFF_PATTERNS = (
    r"\bturn\s+off\b",
    r"\bswitch\s+off\b",
    r"\blight\s+off\b",
    r"\brelay\s+off\b",
    r"\bpower\s+off\b",
    r"\boff\b",
)


def load_config(path: Path) -> dict[str, Any]:
    try:
        import yaml  # type: ignore
    except ImportError:
        yaml = None

    if not path.is_file():
        raise SystemExit(f"Config not found: {path}")

    text = path.read_text(encoding="utf-8")
    if yaml is not None:
        data = yaml.safe_load(text) or {}
    else:
        # Minimal fallback: only JSON-compatible configs
        data = json.loads(text)

    if not isinstance(data, dict):
        raise SystemExit("Config root must be a mapping")
    return data


def ensure_beep_wav(path: Path, sample_rate: int = 16000, freq: float = 880.0, ms: int = 180) -> Path:
    """Write a short mono sine WAV if missing."""
    if path.is_file() and path.stat().st_size > 44:
        return path
    import math
    import struct

    n = int(sample_rate * (ms / 1000.0))
    amp = 0.35
    frames = bytearray()
    for i in range(n):
        # short attack/decay to avoid click
        env = 1.0
        if i < sample_rate * 0.01:
            env = i / (sample_rate * 0.01)
        elif i > n - sample_rate * 0.02:
            env = max(0.0, (n - i) / (sample_rate * 0.02))
        sample = int(32767 * amp * env * math.sin(2 * math.pi * freq * i / sample_rate))
        frames.extend(struct.pack("<h", sample))

    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    LOG.info("Generated beep: %s", path)
    return path


def play_beep(wav: Path, device: str, count: int = 1, gap_s: float = 0.12) -> bool:
    """Play beep on ALSA device (HDMI). Returns True if aplay succeeded."""
    if not shutil.which("aplay"):
        LOG.error("aplay not found")
        return False
    ok = True
    for i in range(count):
        cmd = ["aplay", "-q", "-D", device, str(wav)]
        LOG.debug("exec: %s", " ".join(cmd))
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            LOG.error("aplay failed (%s): %s", r.returncode, (r.stderr or r.stdout).strip())
            ok = False
            break
        if i + 1 < count:
            time.sleep(gap_s)
    return ok


def mqtt_publish(host: str, port: int, topic: str, payload: str) -> bool:
    if not shutil.which("mosquitto_pub"):
        LOG.error("mosquitto_pub not found")
        return False
    cmd = [
        "mosquitto_pub",
        "-h",
        host,
        "-p",
        str(port),
        "-t",
        topic,
        "-m",
        payload,
    ]
    LOG.info("MQTT publish %s → %s", topic, payload)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        LOG.error("mosquitto_pub failed: %s", (r.stderr or r.stdout).strip())
        return False
    return True


def list_capture_devices() -> str:
    r = subprocess.run(["arecord", "-l"], capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")


def first_capture_plughw() -> Optional[str]:
    """Parse `arecord -l` for first card/device → plughw:CARD=…,DEV=…"""
    out = list_capture_devices()
    # card 1: Device [USB Audio Device], device 0: USB Audio [USB Audio]
    m = re.search(
        r"card\s+(\d+):\s+(\S+)\s+\[([^\]]+)\],\s+device\s+(\d+):",
        out,
    )
    if not m:
        return None
    card_id, card_name, _desc, dev = m.group(1), m.group(2), m.group(3), m.group(4)
    # Prefer CARD=name form (stable across reorder less often than index, still ok)
    return f"plughw:CARD={card_name},DEV={dev}"


def resolve_capture_device(cfg: dict[str, Any]) -> Optional[str]:
    configured = (cfg.get("capture_device") or "").strip()
    if configured:
        return configured
    return first_capture_plughw()


def map_command(text: str) -> Optional[str]:
    t = text.lower().strip()
    if not t:
        return None
    # Prefer off before on so "turn off" is not matched by bare "on" inside other words —
    # patterns use word boundaries.
    off_hit = any(re.search(p, t) for p in OFF_PATTERNS)
    on_hit = any(re.search(p, t) for p in ON_PATTERNS)
    if off_hit and on_hit:
        # Ambiguous: take the last matching keyword position
        off_pos = max((m.start() for p in OFF_PATTERNS if (m := re.search(p, t))), default=-1)
        on_pos = max((m.start() for p in ON_PATTERNS if (m := re.search(p, t))), default=-1)
        return "OFF" if off_pos >= on_pos else "ON"
    if off_hit:
        return "OFF"
    if on_hit:
        return "ON"
    return None


def wake_hit(text: str, phrases: list[str]) -> bool:
    t = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    t = re.sub(r"\s+", " ", t).strip()
    for p in phrases:
        needle = re.sub(r"\s+", " ", p.lower().strip())
        if needle and needle in t:
            return True
    # Compact form: harry without spaces
    compact = t.replace(" ", "")
    for p in phrases:
        needle = p.lower().replace(" ", "")
        if needle and needle in compact:
            return True
    return False


def load_vosk_model(model_dir: Path):
    from vosk import Model  # type: ignore

    if not model_dir.is_dir():
        raise SystemExit(
            f"Vosk model missing at {model_dir}. "
            "Download vosk-model-small-en-us-0.15 and unpack as that directory."
        )
    return Model(str(model_dir))


class AlsaMicStream:
    """16-bit mono PCM from arecord → queue of bytes blocks."""

    def __init__(self, device: str, sample_rate: int, block_ms: int = 100):
        self.device = device
        self.sample_rate = sample_rate
        self.block_frames = max(1, int(sample_rate * block_ms / 1000))
        self.q: queue.Queue[Optional[bytes]] = queue.Queue(maxsize=50)
        self._proc: Optional[subprocess.Popen] = None
        self._reader = None

    def start(self) -> None:
        cmd = [
            "arecord",
            "-q",
            "-D",
            self.device,
            "-f",
            "S16_LE",
            "-c",
            "1",
            "-r",
            str(self.sample_rate),
            "-t",
            "raw",
        ]
        LOG.info("Opening mic: %s", " ".join(cmd))
        self._proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        assert self._proc.stdout is not None

        def _read() -> None:
            assert self._proc is not None and self._proc.stdout is not None
            need = self.block_frames * 2
            try:
                while True:
                    buf = self._proc.stdout.read(need)
                    if not buf:
                        break
                    try:
                        self.q.put(buf, timeout=1.0)
                    except queue.Full:
                        pass
            finally:
                try:
                    self.q.put_nowait(None)
                except queue.Full:
                    pass

        import threading

        self._reader = threading.Thread(target=_read, name="arecord-reader", daemon=True)
        self._reader.start()

    def read(self, timeout: float = 1.0) -> Optional[bytes]:
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return b""

    def stop(self) -> None:
        if self._proc is None:
            return
        self._proc.terminate()
        try:
            self._proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._proc.kill()
        err = ""
        if self._proc.stderr:
            err = self._proc.stderr.read().decode("utf-8", errors="replace").strip()
        if err:
            LOG.warning("arecord stderr: %s", err)
        self._proc = None


def recognize_seconds(model, device: str, sample_rate: int, seconds: float) -> str:
    """Capture mic for N seconds and return final Vosk text."""
    from vosk import KaldiRecognizer  # type: ignore

    rec = KaldiRecognizer(model, sample_rate)
    rec.SetWords(False)
    stream = AlsaMicStream(device, sample_rate)
    stream.start()
    deadline = time.monotonic() + seconds
    texts: list[str] = []
    try:
        while time.monotonic() < deadline:
            data = stream.read(timeout=0.5)
            if data is None:
                break
            if not data:
                continue
            if rec.AcceptWaveform(data):
                j = json.loads(rec.Result())
                t = (j.get("text") or "").strip()
                if t:
                    texts.append(t)
                    LOG.info("STT final: %s", t)
            else:
                j = json.loads(rec.PartialResult())
                p = (j.get("partial") or "").strip()
                if p:
                    LOG.debug("STT partial: %s", p)
        j = json.loads(rec.FinalResult())
        t = (j.get("text") or "").strip()
        if t:
            texts.append(t)
            LOG.info("STT end: %s", t)
    finally:
        stream.stop()
    # Prefer last non-empty utterance
    for t in reversed(texts):
        if t:
            return t
    return ""


def run_listen_loop(cfg: dict[str, Any], model) -> None:
    from vosk import KaldiRecognizer  # type: ignore

    sample_rate = int(cfg.get("sample_rate") or 16000)
    phrases = [str(p) for p in (cfg.get("wake_phrases") or ["harry"])]
    min_chars = int(cfg.get("wake_partial_min_chars") or 4)
    listen_s = float(cfg.get("command_listen_seconds") or 4.0)
    playback = str(cfg.get("playback_device") or "plughw:CARD=vc4hdmi0,DEV=0")
    beep = ensure_beep_wav(ROOT / str(cfg.get("beep_wav") or "beep.wav"), sample_rate)
    mqtt = cfg.get("mqtt") or {}
    host = str(mqtt.get("host") or "127.0.0.1")
    port = int(mqtt.get("port") or 1883)
    topic = str(mqtt.get("topic") or "smarthome/relay1/set")
    confirm = bool(cfg.get("confirm_beeps", True))

    LOG.info("Playback (beep) device: %s", playback)
    LOG.info("Wake phrases: %s", phrases)

    # Wait for USB mic instead of exiting — Pi 4 has no onboard mic jack.
    while True:
        capture = resolve_capture_device(cfg)
        if capture:
            break
        LOG.error(
            "No capture (mic) device found. Pi 4 has NO mic on 3.5mm TRRS — "
            "plug a USB headset / USB sound card. Retrying in 15s.\n"
            "arecord -l:\n%s",
            list_capture_devices() or "(empty — no CAPTURE devices)",
        )
        time.sleep(15)

    LOG.info("Mic device: %s", capture)

    stream: Optional[AlsaMicStream] = None
    rec = None
    cooldown_until = 0.0
    try:
        while True:
            if stream is None:
                assert capture is not None
                stream = AlsaMicStream(capture, sample_rate)
                stream.start()
                rec = KaldiRecognizer(model, sample_rate)
                rec.SetWords(False)

            data = stream.read(timeout=1.0)
            if data is None:
                LOG.error("Mic stream ended — will reopen in 5s")
                stream.stop()
                stream = None
                time.sleep(5)
                capture = resolve_capture_device(cfg) or capture
                continue
            if not data:
                continue
            assert rec is not None
            if time.monotonic() < cooldown_until:
                if rec.AcceptWaveform(data):
                    rec.Result()
                continue

            hit = False
            if rec.AcceptWaveform(data):
                j = json.loads(rec.Result())
                text = (j.get("text") or "").strip()
                if text:
                    LOG.debug("wake final: %s", text)
                if text and wake_hit(text, phrases):
                    hit = True
            else:
                j = json.loads(rec.PartialResult())
                partial = (j.get("partial") or "").strip()
                if len(partial) >= min_chars and wake_hit(partial, phrases):
                    hit = True
                    LOG.info("Wake (partial): %s", partial)

            if not hit:
                continue

            LOG.info("Wake word detected — beep + listen for command")
            stream.stop()
            stream = None
            rec = None

            play_beep(beep, playback, count=1)
            cmd_text = recognize_seconds(model, capture, sample_rate, listen_s)
            LOG.info("Command heard: %r", cmd_text)
            action = map_command(cmd_text)
            if action:
                if mqtt_publish(host, port, topic, action):
                    if confirm:
                        play_beep(beep, playback, count=1 if action == "ON" else 2)
            else:
                LOG.warning("No ON/OFF mapped from %r", cmd_text)

            cooldown_until = time.monotonic() + 1.0
    except KeyboardInterrupt:
        LOG.info("Stopped by user")
    finally:
        if stream is not None:
            stream.stop()


def cmd_diagnose(cfg: dict[str, Any]) -> int:
    print("=== arecord -l (CAPTURE) ===")
    print(list_capture_devices() or "(no output)")
    print("=== aplay -l (PLAYBACK) ===")
    r = subprocess.run(["aplay", "-l"], capture_output=True, text=True)
    print((r.stdout or "") + (r.stderr or ""))
    cap = resolve_capture_device(cfg)
    print(f"Resolved capture_device: {cap or '(NONE — plug USB mic/headset)'}")
    print(f"Configured playback_device: {cfg.get('playback_device')}")
    if not cap:
        print(
            "\nHARDWARE: Raspberry Pi 4 has no mic input on the 3.5mm headphone jack.\n"
            "Connect a USB headset or USB audio adapter with mic, then re-run diagnose\n"
            "and set capture_device in config.yaml if auto-detect is wrong."
        )
        return 2
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="harshu voice → MQTT relay control")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--diagnose", action="store_true", help="List audio devices and exit")
    parser.add_argument("--test-beep", action="store_true", help="Play wake beep on HDMI and exit")
    parser.add_argument("--test-on", action="store_true", help="Publish MQTT ON and exit")
    parser.add_argument("--test-off", action="store_true", help="Publish MQTT OFF and exit")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    cfg = load_config(args.config)
    # Allow relative paths from config dir
    os.chdir(args.config.resolve().parent)

    mqtt = cfg.get("mqtt") or {}
    host = str(mqtt.get("host") or "127.0.0.1")
    port = int(mqtt.get("port") or 1883)
    topic = str(mqtt.get("topic") or "smarthome/relay1/set")
    playback = str(cfg.get("playback_device") or "plughw:CARD=vc4hdmi0,DEV=0")
    sample_rate = int(cfg.get("sample_rate") or 16000)
    beep = ensure_beep_wav(Path(str(cfg.get("beep_wav") or "beep.wav")), sample_rate)

    if args.diagnose:
        return cmd_diagnose(cfg)

    if args.test_beep:
        ok = play_beep(beep, playback, count=1)
        print("beep:", "OK" if ok else "FAILED", "device=", playback)
        return 0 if ok else 1

    if args.test_on:
        ok = mqtt_publish(host, port, topic, "ON")
        if ok and bool(cfg.get("confirm_beeps", True)):
            play_beep(beep, playback, count=1)
        return 0 if ok else 1

    if args.test_off:
        ok = mqtt_publish(host, port, topic, "OFF")
        if ok and bool(cfg.get("confirm_beeps", True)):
            play_beep(beep, playback, count=2)
        return 0 if ok else 1

    model_dir = Path(str(cfg.get("vosk_model") or "model"))
    if not model_dir.is_absolute():
        model_dir = (args.config.resolve().parent / model_dir).resolve()
    model = load_vosk_model(model_dir)
    run_listen_loop(cfg, model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
