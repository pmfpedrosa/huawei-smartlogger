"""Isolated UI fixture: product JS, catalogue helpers and a real TCP emulator.

No Home Assistant installation, credentials or user configuration is accessed.
The actual HA websocket backend is covered separately by tests/ha.
"""

import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests/unit"))
from load_core import load  # noqa: E402
from emulator.server import Simulation, serve_client  # noqa: E402

catalog, conf, gateway = (load(name) for name in ("catalog", "configuration", "gateway"))
settings = dict(name="Demo SmartLogger", host="127.0.0.1", unit_id=0, devices="", timeout=1,
                retries=0, request_delay=0, poll_interval=30)
simulation = Simulation()
ready = threading.Event()
tcp_loop = tcp_stop = None
readings = {}
selected = []


async def tcp():
    global tcp_loop, tcp_stop
    tcp_loop, tcp_stop = asyncio.get_running_loop(), asyncio.Event()
    server = await asyncio.start_server(lambda r, w: serve_client(r, w, simulation), "127.0.0.1", 0)
    settings["port"] = server.sockets[0].getsockname()[1]
    ready.set()
    async with server:
        await tcp_stop.wait()


def state():
    enabled, unit = conf.grid_meter_settings(settings)
    return dict(name=settings["name"], grid_meter_enabled=enabled, grid_meter_unit_id=unit,
                selected=selected, rows=conf.configuration_rows(settings, readings))


async def scan():
    reader = gateway.Gateway(settings)
    try:
        return await reader.snapshot(catalog.build_catalog(0, settings["devices"]))
    finally:
        await reader.close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, value, kind="application/json"):
        payload = value.encode() if isinstance(value, str) else json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path.startswith("/configuration.js"):
            self.send((ROOT / "custom_components/huawei_smartlogger/frontend/configuration.js").read_text(encoding="utf-8"), "text/javascript")
        elif self.path == "/stop":
            self.send({"stopped": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        elif self.path == "/saved":
            self.send({"selected": selected, "devices": settings["devices"]})
        else:
            self.send('''<!doctype html><meta charset="utf-8"><title>SmartLogger configuration — QA preview</title>
            <style>body{margin:0;font:15px system-ui;background:#f3f6f7}.demo{padding:9px 24px;background:#fff2cf;color:#705216}</style>
            <div class="demo">Test preview — simulated SmartLogger values</div>
            <huawei-smartlogger-config id="app"></huawei-smartlogger-config>
            <script type="module">import '/configuration.js';document.querySelector('#app').hass={callWS:async message=>{
              const response=await fetch('/rpc',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(message)});
              const data=await response.json();if(data.error)throw new Error(data.error);return data;
            }};</script>''', "text/html")

    def do_POST(self):
        global settings, selected, readings
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if data["action"] == "read":
                enabled, unit = conf.grid_meter_settings(settings)
                settings = conf.with_grid_meter(settings, data.get("grid_meter_enabled", enabled), data.get("grid_meter_unit_id", unit))
                allowed = {v.key for v in catalog.build_catalog(0, settings["devices"]) if v.selectable}
                selected = [k for k in data.get("variables", selected) if k in allowed]
                readings = asyncio.run(scan())
            elif data["action"] == "save":
                selected = data["variables"]
                self.send({"saved": True})
                return
            elif data["action"] == "discard":
                self.send({"discarded": True})
                return
            self.send(state())
        except Exception as error:
            self.send({"error": str(error)})


if __name__ == "__main__":
    thread = threading.Thread(target=lambda: asyncio.run(tcp()), daemon=True)
    thread.start()
    if not ready.wait(5):
        raise SystemExit("TCP fixture did not start")
    readings = asyncio.run(scan())
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    print(json.dumps({"url": f"http://127.0.0.1:{server.server_port}"}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        tcp_loop.call_soon_threadsafe(tcp_stop.set)
        thread.join(3)
