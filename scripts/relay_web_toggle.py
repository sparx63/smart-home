#!/usr/bin/env python3
"""Minimal LAN web UI to toggle smarthome/relay1 via MQTT (stdlib only)."""
from __future__ import annotations

import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BROKER = os.environ.get("MQTT_HOST", "127.0.0.1")
PORT = int(os.environ.get("MQTT_PORT", "1883"))
HTTP_PORT = int(os.environ.get("HTTP_PORT", "8080"))
TOPIC_SET = "smarthome/relay1/set"
TOPIC_STATE = "smarthome/relay1/state"

_state = {"value": "UNKNOWN", "updated": 0.0}
_lock = threading.Lock()


def mqtt_publish(topic: str, payload: str, retain: bool = False) -> None:
    # Minimal MQTT PUBLISH (QoS0) — enough for Mosquitto anonymous LAN
    client_id = b"relay-web-toggle"
    pkt = bytearray()
    # CONNECT
    proto = b"\x00\x04MQTT\x04\x02\x00\x3c"  # MQTT 3.1.1, clean, keepalive 60
    rem = proto + bytes([0, len(client_id)]) + client_id
    pkt.append(0x10)
    # encode remaining length
    x = len(rem)
    while True:
        digit = x % 128
        x //= 128
        if x:
            digit |= 0x80
        pkt.append(digit)
        if not x:
            break
    pkt.extend(rem)
    s = socket.create_connection((BROKER, PORT), timeout=5)
    s.sendall(pkt)
    _ = s.recv(4)  # CONNACK
    # PUBLISH
    topic_b = topic.encode()
    body = bytes([0, len(topic_b)]) + topic_b + payload.encode()
    flags = 0x30 | (0x01 if retain else 0)
    pub = bytearray([flags])
    x = len(body)
    while True:
        digit = x % 128
        x //= 128
        if x:
            digit |= 0x80
        pub.append(digit)
        if not x:
            break
    pub.extend(body)
    s.sendall(pub)
    # DISCONNECT
    s.sendall(b"\xe0\x00")
    s.close()


def mqtt_get_state(timeout: float = 2.0) -> str:
    client_id = b"relay-web-sub"
    s = socket.create_connection((BROKER, PORT), timeout=5)
    proto = b"\x00\x04MQTT\x04\x02\x00\x3c"
    rem = proto + bytes([0, len(client_id)]) + client_id
    pkt = bytearray([0x10])
    x = len(rem)
    while True:
        digit = x % 128
        x //= 128
        if x:
            digit |= 0x80
        pkt.append(digit)
        if not x:
            break
    pkt.extend(rem)
    s.sendall(pkt)
    _ = s.recv(4)
    topic_b = TOPIC_STATE.encode()
    # SUBSCRIBE qos0
    msg_id = b"\x00\x01"
    payload = msg_id + bytes([0, len(topic_b)]) + topic_b + b"\x00"
    sub = bytearray([0x82])
    x = len(payload)
    while True:
        digit = x % 128
        x //= 128
        if x:
            digit |= 0x80
        sub.append(digit)
        if not x:
            break
    sub.extend(payload)
    s.sendall(sub)
    s.settimeout(timeout)
    deadline = time.time() + timeout
    value = "UNKNOWN"
    try:
        while time.time() < deadline:
            data = s.recv(1024)
            if not data:
                break
            # crude: look for ON/OFF after topic
            if TOPIC_STATE.encode() in data:
                idx = data.find(TOPIC_STATE.encode()) + len(TOPIC_STATE)
                rest = data[idx:].decode(errors="ignore").strip("\x00")
                if "ON" in rest:
                    value = "ON"
                    break
                if "OFF" in rest:
                    value = "OFF"
                    break
    except socket.timeout:
        pass
    try:
        s.sendall(b"\xe0\x00")
        s.close()
    except OSError:
        pass
    return value


def state_watcher() -> None:
    while True:
        try:
            val = mqtt_get_state(3.0)
            if val != "UNKNOWN":
                with _lock:
                    _state["value"] = val
                    _state["updated"] = time.time()
        except Exception:
            pass
        time.sleep(2)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta name="theme-color" content="#0d1a1c"/>
<title>Smart Home</title>
<style>
  :root {
    --ink: #e7f2f0;
    --muted: #9bb5b0;
    --on: #5ecf9a;
    --panel: rgba(8, 22, 24, 0.48);
    --line: rgba(231, 242, 240, 0.12);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    color: var(--ink);
    font-family: Piboto, "Liberation Sans", "Segoe UI", sans-serif;
    cursor: none;
    overflow: hidden;
    background:
      radial-gradient(ellipse 85% 65% at 15% 8%, rgba(70, 150, 130, 0.34), transparent 55%),
      radial-gradient(ellipse 70% 55% at 90% 85%, rgba(40, 90, 110, 0.32), transparent 52%),
      linear-gradient(160deg, #143038 0%, #0b171a 48%, #081214 100%);
    display: grid;
    place-items: center;
    padding: clamp(16px, 4vw, 48px);
  }
  body::before {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    opacity: 0.5;
    mix-blend-mode: soft-light;
    background:
      url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='160' height='160' filter='url(%23n)' opacity='0.045'/%3E%3C/svg%3E");
  }
  .glow {
    position: fixed;
    width: min(52vw, 640px);
    height: min(52vw, 640px);
    border-radius: 50%;
    left: 50%;
    top: 42%;
    transform: translate(-50%, -50%);
    background: radial-gradient(circle, rgba(94,207,154,0.18), transparent 68%);
    filter: blur(10px);
    transition: background 0.6s ease, opacity 0.6s ease;
    pointer-events: none;
    z-index: 0;
  }
  body.is-on .glow {
    background: radial-gradient(circle, rgba(94,207,154,0.36), transparent 68%);
  }
  body.is-off .glow {
    background: radial-gradient(circle, rgba(70,110,120,0.18), transparent 68%);
    opacity: 0.75;
  }
  .stage {
    position: relative;
    z-index: 1;
    width: min(920px, 100%);
    text-align: center;
    padding: clamp(28px, 5vw, 56px) clamp(20px, 4vw, 40px);
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 28px;
    backdrop-filter: blur(18px);
    box-shadow: 0 30px 80px rgba(0,0,0,0.4);
    animation: rise 0.7s ease both;
  }
  @keyframes rise {
    from { opacity: 0; transform: translateY(18px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .brand {
    font-family: Piboto, "Liberation Sans", sans-serif;
    font-size: clamp(2.5rem, 7vw, 4.8rem);
    font-weight: 700;
    letter-spacing: 0.02em;
    margin: 0;
    line-height: 1.05;
  }
  .tag {
    margin: 10px 0 0;
    color: var(--muted);
    font-size: clamp(1rem, 2.2vw, 1.35rem);
    font-weight: 400;
  }
  .state-wrap { margin: clamp(28px, 5vw, 48px) 0 clamp(24px, 4vw, 40px); }
  .label {
    display: block;
    text-transform: uppercase;
    letter-spacing: 0.22em;
    font-size: 0.85rem;
    color: var(--muted);
    margin-bottom: 10px;
  }
  .state {
    font-size: clamp(3.2rem, 10vw, 6.5rem);
    font-weight: 700;
    line-height: 1;
    letter-spacing: 0.04em;
    transition: color 0.35s ease;
  }
  .state.on { color: var(--on); text-shadow: 0 0 36px rgba(94,207,154,0.35); }
  .state.off { color: #d5e4e1; }
  .state.unknown { color: var(--muted); }
  .row {
    display: flex;
    gap: clamp(14px, 2.5vw, 24px);
    justify-content: center;
    flex-wrap: wrap;
  }
  button {
    flex: 1 1 220px;
    max-width: 360px;
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: clamp(22px, 3.5vw, 34px) 20px;
    font-family: inherit;
    font-size: clamp(1.4rem, 3.5vw, 2.1rem);
    font-weight: 700;
    letter-spacing: 0.1em;
    cursor: none;
    transition: transform 0.12s ease, background 0.2s ease, box-shadow 0.2s ease;
  }
  button:active { transform: scale(0.98); }
  .on-btn {
    background: linear-gradient(180deg, #6fdba8, #3fad7a);
    color: #052216;
    box-shadow: 0 12px 30px rgba(63, 173, 122, 0.28);
  }
  .off-btn {
    background: rgba(231,242,240,0.08);
    color: var(--ink);
  }
  .hint {
    margin: clamp(22px, 3vw, 34px) 0 0;
    color: var(--muted);
    font-size: clamp(0.85rem, 1.6vw, 1rem);
  }
  .dot {
    display: inline-block;
    width: 0.55em;
    height: 0.55em;
    border-radius: 50%;
    margin-right: 0.45em;
    vertical-align: 0.08em;
    background: currentColor;
    box-shadow: 0 0 16px currentColor;
    animation: pulse 2.4s ease-in-out infinite;
  }
  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.45; }
  }
</style>
</head>
<body>
<div class="glow" aria-hidden="true"></div>
<div class="stage">
  <h1 class="brand">Smart Home</h1>
  <p class="tag">Relay 1 · living room control</p>
  <div class="state-wrap">
    <span class="label">Status</span>
    <div class="state unknown" id="state"><span class="dot"></span>…</div>
  </div>
  <div class="row">
    <button class="on-btn" onclick="set('ON')">ON</button>
    <button class="off-btn" onclick="set('OFF')">OFF</button>
  </div>
  <p class="hint">TV kiosk · same LAN · live MQTT</p>
</div>
<script>
function paint(v){
  const el = document.getElementById('state');
  const body = document.body;
  const val = (v || 'UNKNOWN').toUpperCase();
  el.className = 'state ' + (val === 'ON' ? 'on' : val === 'OFF' ? 'off' : 'unknown');
  el.innerHTML = '<span class="dot"></span>' + val;
  body.classList.toggle('is-on', val === 'ON');
  body.classList.toggle('is-off', val === 'OFF');
}
async function refresh(){
  try{
    const r = await fetch('/api/state');
    const j = await r.json();
    paint(j.state || 'UNKNOWN');
  }catch(e){ paint('ERR'); }
}
async function set(v){
  paint(v);
  await fetch('/api/set?state='+encodeURIComponent(v), {method:'POST'});
  setTimeout(refresh, 400);
}
refresh();
setInterval(refresh, 2000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:  # quieter
        pass

    def _json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/state":
            with _lock:
                self._json(200, {"state": _state["value"], "updated": _state["updated"]})
            return
        if path in ("/", "/index.html"):
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/set":
            self.send_error(404)
            return
        qs = parse_qs(parsed.query)
        state = (qs.get("state") or ["OFF"])[0].upper()
        if state not in ("ON", "OFF"):
            self._json(400, {"error": "state must be ON or OFF"})
            return
        mqtt_publish(TOPIC_SET, state, retain=False)
        with _lock:
            _state["value"] = state
            _state["updated"] = time.time()
        self._json(200, {"ok": True, "state": state})


def main() -> None:
    threading.Thread(target=state_watcher, daemon=True).start()
    # Bind all interfaces for phone access (Render-style 0.0.0.0)
    httpd = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler)
    print(f"relay web toggle on http://0.0.0.0:{HTTP_PORT} mqtt={BROKER}:{PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
