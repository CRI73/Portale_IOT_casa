#!/usr/bin/env python3
import json
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Empty, Queue


HOST = "127.0.0.1"
PORT = 8088
MQTT_HOST = "127.0.0.1"
MQTT_TOPIC = "thermocode/#"
MOSQUITTO_SUB = "/usr/local/opt/mosquitto/bin/mosquitto_sub"
MOSQUITTO_PUB = "/usr/local/opt/mosquitto/bin/mosquitto_pub"
ROOT = Path(__file__).resolve().parent
events = Queue()
latest = {}


def mqtt_reader():
    while True:
        proc = subprocess.Popen(
            [MOSQUITTO_SUB, "-h", MQTT_HOST, "-t", MQTT_TOPIC, "-v"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            topic, _, payload = line.partition(" ")
            latest[topic] = payload
            events.put({"topic": topic, "payload": payload, "ts": time.time()})
        time.sleep(1)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            content = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if self.path == "/latest":
            content = json.dumps(latest).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if self.path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            while True:
                try:
                    event = events.get(timeout=2)
                except Empty:
                    event = {"topic": "__heartbeat__", "payload": "{}", "ts": time.time()}
                data = json.dumps(event)
                try:
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except BrokenPipeError:
                    return

        self.send_error(404)

    def do_POST(self):
        if self.path != "/command":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = self.rfile.read(length).decode("utf-8")
            command = json.loads(body)
            topic, payload = build_command(command)
            payload_text = json.dumps(payload, separators=(",", ":"))
            subprocess.run(
                [MOSQUITTO_PUB, "-h", MQTT_HOST, "-t", topic, "-m",
                 payload_text, "-r"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except (ValueError, KeyError, subprocess.CalledProcessError) as exc:
            content = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        latest[topic] = payload_text
        events.put({"topic": topic, "payload": payload_text, "ts": time.time()})
        content = json.dumps({"ok": True, "topic": topic,
                              "payload": payload}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *args):
        return


def build_command(command):
    action = command["action"]
    cmd_id = int(time.time() * 1000)
    if action == "system":
        return "thermocode/2101/cmd/system", {
            "cmd_id": cmd_id,
            "enabled": bool(command["enabled"]),
        }

    if action == "mode":
        zone = int(command["zone"])
        mode = str(command["mode"])
        if zone < 0 or zone > 7:
            raise ValueError("zone fuori range")
        if mode not in ("AUTO", "MAN", "MAN ON", "MAN OFF"):
            raise ValueError("mode non valido")
        return f"thermocode/2101/cmd/zone/{zone}/mode", {
            "cmd_id": cmd_id,
            "mode": mode,
        }

    if action == "setpoint":
        zone = int(command["zone"])
        setpoint = float(command["setpoint"])
        if zone < 0 or zone > 7:
            raise ValueError("zone fuori range")
        setpoint = max(5.0, min(30.0, setpoint))
        return f"thermocode/2101/cmd/zone/{zone}/setpoint", {
            "cmd_id": cmd_id,
            "setpoint": round(setpoint, 1),
        }

    raise ValueError("azione non valida")


if __name__ == "__main__":
    threading.Thread(target=mqtt_reader, daemon=True).start()
    print(f"thermOCode MQTT viewer: http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
