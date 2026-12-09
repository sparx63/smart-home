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
<title>Smart Home Relay 1</title>
<style>
  :root { color-scheme: light; --bg:#0f1c17; --panel:#1a2e26; --text:#e8f2ec; --accent:#3dba7a; --muted:#8aa899; }
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; font-family: "Segoe UI", system-ui, sans-serif;
    background: radial-gradient(1200px 600px at 20% -10%, #234836 0%, var(--bg) 55%);
    color: var(--text); display:grid; place-items:center; padding:24px; }
  main { width:min(420px,100%); background:color-mix(in srgb, var(--panel) 92%, black);
    border:1px solid #2f4a3d; border-radius:20px; padding:28px 24px 24px; text-align:center;
    box-shadow: 0 20px 50px rgba(0,0,0,.35); }
  h1 { margin:0 0 8px; font-size:1.45rem; letter-spacing:.02em; }
  p { margin:0 0 22px; color:var(--muted); font-size:.95rem; }
  .state { font-size:2rem; font-weight:700; margin: 8px 0 22px; color:var(--accent); }
  .row { display:flex; gap:12px; }
  button { flex:1; border:0; border-radius:14px; padding:16px 12px; font-size:1.05rem;
    font-weight:650; cursor:pointer; transition: transform .12s ease, opacity .12s ease; }
  button:active { transform: scale(.98); }
  .on { background: var(--accent); color:#062214; }
  .off { background:#31483d; color:var(--text); }
  .hint { margin-top:18px; font-size:.8rem; color:var(--muted); }
</style>
</head>
<body>
<main>
  <h1>Smart Home Relay 1</h1>
  <p>Phone / web MQTT toggle (Pi Mosquitto)</p>
  <div class="state" id="state">…</div>
  <div class="row">
    <button class="on" onclick="set('ON')">ON</button>
    <button class="off" onclick="set('OFF')">OFF</button>
  </div>
  <p class="hint">Same LAN as Pi · refreshes every 2s</p>
</main>
<script>
async function refresh(){
  try{
    const r = await fetch('/api/state');
    const j = await r.json();
    document.getElementById('state').textContent = j.state || 'UNKNOWN';
  }catch(e){ document.getElementById('state').textContent = 'ERR'; }
}
async function set(v){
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
