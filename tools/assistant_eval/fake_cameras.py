"""
Invented camera programs for tests: they answer /metrics like tools/security_vision does, and nothing else. No picture, no
graphics card, no real camera. Never on the real ports.

    py tools/assistant_eval/fake_cameras.py 5190 5191 --set 1=live --set 2=idle       runs until it is stopped
    POST http://127.0.0.1:5190/set  {"state": "live"|"idle"|"odd"|"slow", "fps": 6.9, "engine": "..."}
"""
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REAL = {5100, 5101}


class Camera:
    def __init__(self, port: int, state: str = "idle", fps: float = 6.9, engine: str = "onnxruntime-directml", free_mb: float = 3300.0):
        if port in REAL:
            raise SystemExit("5100 and 5101 belong to the real cameras")
        self.port, self.state, self.fps, self.engine, self.free_mb, self.asked = port, state, fps, engine, free_mb, 0
        self.srv: ThreadingHTTPServer | None = None

    def body(self) -> dict:
        live = self.state == "live"
        return {"stream": {"state": "LIVE" if live else "NO_SIGNAL"}, "analysis": {"fps": self.fps if live else 0.0}, "engines": {"detector": self.engine},
                "settings": {"det_fps": 7.0}, "gpu": {"mem_total_mb": 4096.0, "mem_used_mb": 4096.0 - self.free_mb}}

    def start(self) -> "Camera":
        cam = self

        class H(BaseHTTPRequestHandler):
            def _out(self, code: int, obj) -> None:
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                cam.asked += 1
                if cam.state == "slow":
                    time.sleep(3)
                if cam.state == "odd":
                    return self._out(500, {"error": "invented fault"})
                self._out(200, cam.body())

            def do_POST(self):
                new = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                for k in ("state", "fps", "engine", "free_mb"):
                    if k in new:
                        setattr(cam, k, new[k])
                self._out(200, cam.body())

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:                       # the program crashed: connection refused from now on
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
            self.srv = None


if __name__ == "__main__":
    ports = [int(x) for x in sys.argv[1:] if x.isdigit()] or [5190, 5191]
    want = dict(x.split("=") for i, x in enumerate(sys.argv) if i and sys.argv[i - 1] == "--set")
    for i, p in enumerate(ports):
        Camera(p, want.get(str(i + 1), "idle")).start()
        print(f"invented camera {i + 1} on {p}: {want.get(str(i + 1), 'idle')}", flush=True)
    while True:
        time.sleep(3600)
