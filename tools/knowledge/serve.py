#!/usr/bin/env python3
"""
Local knowledge service for the portal and n8n - 127.0.0.1 only (never the lab network).

    py tools/knowledge/serve.py            # http://127.0.0.1:5199

The portal backend (Docker) reaches it as http://host.docker.internal:5199; n8n the same way.
Measured 2026-10-14: a 127.0.0.1-bound service is reachable from the containers and NOT from
the LAN address. Every request needs the header X-KB-Key (tools/knowledge/config.json
"service_key", created on first start; the backend reads KB_SERVICE_KEY from .env).

  GET  /status                     index, embeddings, model, last jobs
  GET  /gpu-gate                   camera-first GPU decision for the assistants (gpu_gate.py)
  GET  /gpu-gate/changes           its last changes of state (developers)
  POST /vision-lease {"owner", "ttl"?}  a phone scan is running: the graphics card belongs to live vision for ttl seconds
  POST /ask   {"question", "route"?}  NDJSON stream: meta, step, sources, token, done (command line, older portal)
  POST /evidence {"question", "k"?}  passages for the portal's assistant: plain source names, no paths (evidence.py)
  POST /jobs/build | /jobs/health | /jobs/drift | /jobs/digest
                                   maintenance jobs; one at a time (409 while one runs)
Nothing here writes outside the vault / private data folders, and nothing touches the
database, devices, Docker or n8n.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import agent  # noqa: E402
import evidence  # noqa: E402
import gpu_gate  # noqa: E402
import kb  # noqa: E402

PORT = 5199
JOB_LOCK = threading.Lock()
LLM_LOCK = threading.Semaphore(2)          # at most 2 answers at once (CPU protection)
ANSWER_CACHE: dict = {}                    # (question, route, index version) -> cited answer
CACHE_S = 6 * 3600
STATE = {"jobs": {}}


def service_key(cfg_path=os.path.join(HERE, "config.json")) -> str:
    cfg = json.load(open(cfg_path, encoding="utf-8")) if os.path.isfile(cfg_path) else \
        json.load(open(os.path.join(HERE, "config.example.json"), encoding="utf-8"))
    if not cfg.get("service_key"):
        cfg["service_key"] = secrets.token_urlsafe(32)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=1)
    return cfg["service_key"]


def run_job(name: str) -> dict:
    """Maintenance jobs, each a fixed command of this tool (no arguments from the request)."""
    py = sys.executable
    cmds = {"build": [[py, os.path.join(HERE, "history.py"), "import"], [py, os.path.join(HERE, "history.py"), "pages"],
                      [py, os.path.join(HERE, "kb.py"), "live-export"], [py, os.path.join(HERE, "kb.py"), "build"], [py, os.path.join(HERE, "graph.py"), "build"],
                      [py, "-c", "import sys;sys.path.insert(0,r'%s');import kb;print(kb.build_embeddings(kb.load_config(),log=None))" % HERE],
                      [py, os.path.join(HERE, "agent.py"), "--prepare"]],
            "health": [[py, os.path.join(HERE, "kb.py"), "health"]],
            "drift": [[py, os.path.join(HERE, "kb.py"), "live-export"], [py, os.path.join(HERE, "kb.py"), "drift"]],
            "digest": [[py, os.path.join(HERE, "digest.py")]]}
    t0, outs, ok = time.perf_counter(), [], True
    for c in cmds[name]:
        r = subprocess.run(c, cwd=os.path.abspath(os.path.join(HERE, "..", "..")), capture_output=True,
                           text=True, timeout=1800, encoding="utf-8", errors="ignore")
        outs.append((r.stdout or r.stderr).strip()[-400:])
        if r.returncode != 0:
            ok = False
            break
    return {"job": name, "ok": ok, "seconds": round(time.perf_counter() - t0, 1),
            "finished": datetime.now().astimezone().isoformat(timespec="seconds"), "output": outs[-1] if outs else ""}


class Handler(BaseHTTPRequestHandler):
    server_version = "SmartLabKnowledge/1"
    KEY = ""

    def _auth(self) -> bool:
        if hmac.compare_digest(self.headers.get("X-KB-Key", ""), self.KEY):
            return True
        self._json(401, {"error": "missing or wrong X-KB-Key"})
        return False

    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20000:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/health":
            return self._json(200, {"ok": True, "service": "knowledge"})
        if not self._auth():
            return
        if self.path.split("?")[0] == "/gpu-gate":       # the one camera-first GPU decision both assistants follow
            if "processor=1" not in self.path:           # an assistant that is set to the processor only wants to know
                gpu_gate.wanted()
            return self._json(200, gpu_gate.current(os.path.abspath(os.path.join(HERE, "..", ".."))))
        if self.path == "/gpu-gate/changes":
            return self._json(200, {"changes": gpu_gate.changes()})
        if self.path != "/status":
            return self._json(404, {"error": "not found"})
        cfg = kb.load_config()
        idx_p = os.path.join(cfg["data"], "index.json")
        emb = os.path.join(cfg["data"], "embeddings.npy")
        self._json(200, {"ok": True, "index_built": datetime.fromtimestamp(os.path.getmtime(idx_p)).astimezone().isoformat(timespec="seconds") if os.path.isfile(idx_p) else None,
                         "embeddings": os.path.isfile(emb), "model": kb.answer_model(cfg),
                         "jobs": STATE["jobs"], "job_running": JOB_LOCK.locked()})

    def do_POST(self):
        if not self._auth():
            return
        try:
            body = self._body()
        except ValueError as e:
            return self._json(400, {"error": str(e)})
        if self.path == "/ask":
            return self._ask(body)
        if self.path == "/vision-lease":       # "Scan the lab" sent a picture: live vision, like a camera
            try:
                gpu_gate.scan_started(str(body.get("owner") or "phone scan"), float(body.get("ttl") or gpu_gate.LEASE_S))
            except (TypeError, ValueError):
                return self._json(400, {"error": "ttl must be a number of seconds"})
            return self._json(200, {"ok": True})
        if self.path == "/evidence":           # passages for the portal's assistant: plain source names, no paths
            try:
                return self._json(200, evidence.answer(kb.load_config(), body))
            except (OSError, ValueError, TypeError) as e:      # no index yet, or an unusable request
                return self._json(503, {"error": f"no passages ({e.__class__.__name__})"})
        if self.path.startswith("/jobs/"):
            name = self.path.split("/")[-1]
            if name not in ("build", "health", "drift", "digest"):
                return self._json(404, {"error": "unknown job"})
            if not JOB_LOCK.acquire(blocking=False):
                return self._json(409, {"error": "another job is running - try later"})
            try:
                res = run_job(name)
            finally:
                JOB_LOCK.release()
            STATE["jobs"][name] = res
            return self._json(200 if res["ok"] else 500, res)
        self._json(404, {"error": "not found"})

    def _ask(self, body):
        q = str(body.get("question", "")).strip()[:600]
        if not q:
            return self._json(400, {"error": "empty question"})
        forced = body.get("route") if body.get("route") in ("lookup", "answer", "investigate") else None
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        def emit(e):
            try:
                self.wfile.write((json.dumps(e, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            except OSError:
                raise KeyboardInterrupt            # the browser closed the stream: stop generating
        cfg = kb.load_config()
        cfg["model"] = kb.answer_model(cfg)
        # Answer cache: the same question against the same index gets the same cited answer at once.
        idx = os.path.join(cfg["data"], "index.json")
        version = os.path.getmtime(idx) if os.path.isfile(idx) else 0
        key = (" ".join(q.lower().split()), forced, version, cfg["model"])     # K8: model in key
        hit = ANSWER_CACHE.get(key)
        if hit and time.time() - hit["at"] < CACHE_S:
            emit({"type": "meta", **hit["meta"], "cached": True})
            if hit.get("sources"):            # K6: the citations the answer refers to ([4]..[9] on investigate)
                emit({"type": "sources", **hit["sources"]})
            if hit["done"].get("answer"):
                emit({"type": "token", "text": hit["done"]["answer"]})
            emit({**hit["done"], "cached": True, "total_ms": 0})
            return
        # first sign of life at once (owner 2026-10-27: "no answer??" - the panel stayed blank while the
        # document search waited for the busy AI engine)
        emit({"type": "step", "text": "step: searching the project's documents and code"})
        captured: dict = {}

        def emit_and_keep(e):
            if e.get("type") in ("meta", "sources"):
                captured[e["type"]] = {k: v for k, v in e.items() if k != "type"}   # last one wins (K6)
            emit(e)
        try:
            res = agent.run(cfg, q, forced, out=lambda s: emit({"type": "step", "text": s}) if s.startswith("step:") else None,
                            on_token=lambda t: emit({"type": "token", "text": t}), emit=emit_and_keep,
                            llm_lock=LLM_LOCK)     # K3: only the model call waits for a permit
            done = {"type": "done", **{k: res.get(k) for k in ("status", "route", "error", "note", "total_ms", "retrieval_ms",
                                                                "citations_valid", "answer")}, "llm": res.get("llm")}
            emit(done)
            # never cache failures or cancellations; FAQ / guard answers are instant and may change with the docs (K7)
            if res.get("status") == "completed" and "meta" in captured and res.get("route") not in ("faq", "guard"):
                if len(ANSWER_CACHE) > 200:
                    ANSWER_CACHE.clear()
                ANSWER_CACHE[key] = {"at": time.time(), "meta": captured["meta"], "sources": captured.get("sources"),
                                     "done": done}
        except KeyboardInterrupt:
            pass
        except Exception as e:      # K4: never end a 200 stream without "done" (index missing / rewritten, etc.)
            try:
                emit({"type": "done", "status": "failed", "error": f"answer stopped early ({e.__class__.__name__})"})
            except KeyboardInterrupt:
                pass

    def log_message(self, fmt, *args):         # no request bodies in logs
        sys.stderr.write(f"[kb-service] {self.address_string()} {fmt % args}\n")


def warm_up() -> None:
    """Load the answer model and the embedding model into memory now (CPU, same
    options as real questions so Ollama does not reload), so the first question in
    the portal does not wait ~6 s for a model load. Failures only print a line."""
    t0 = time.time()
    try:
        cfg = kb.load_config()
        cfg["model"] = kb.answer_model(cfg)
        agent.ollama_stream(cfg, "Reply with: ok", lambda _t: None)
        kb.embed(cfg, ["warm up"], "search_query: ")
        print(f"[kb-service] models warm in {time.time() - t0:.1f} s")
    except BaseException as e:                 # Ollama down: questions still work later (slower first one)
        print(f"[kb-service] warm-up skipped: {e.__class__.__name__}")


def main():
    Handler.KEY = service_key()
    # 2026-11-11 (performance mission): opt-in, like the backend's OLLAMA_WARMUP since 2026-11-04. Measured on this
    # laptop: the two models hold ~1.5 GB of RAM for 30 min after every launch (free RAM was 1.9 GB with the lab
    # services up); without the warm-up the first question waits ~8 s once (answer model cold 8.0 s vs 0.4 s warm,
    # embedding model 1.1 s). KB_WARMUP=1 brings the warm-up back.
    if os.environ.get("KB_WARMUP", "0") == "1":
        threading.Thread(target=warm_up, daemon=True).start()
    cfg = kb.load_config()
    gpu_gate.start(cfg["repo"], cfg)           # looks at the cameras every 3 s and frees the graphics card for them
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Smart Lab knowledge service on http://127.0.0.1:{PORT} (this laptop only). Ctrl+C stops.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
