"""
Who may use the graphics card - ONE decision for the whole laptop (owner, 2026-10-20; states, phone scan and unloading
29 Dec 2026).

The GTX 1650 belongs to live vision. Measured 2026-10-19 13:38 with both cameras live: an assistant answering on the GPU
cut camera 1 from 7.0 to ~5 analyses/s, while on the CPU both cameras stayed at 7.0. Order of importance:

  P0  security cameras, then a running phone scan ("Scan the lab")    the graphics card, always
  P1  the assistants' language model                                  only while nothing of P0 is active
  P2  embeddings, indexing, warm-up                                   the processor
  P3  training, benchmarks                                            by hand, never while P0 is active

The rule is simple and careful:
  * a camera is ANALYSING (stream LIVE or > 0.5 pictures/s) or a phone scan is running  -> CPU, at once
  * a camera program answers with something unexpected, or times out                     -> CPU (unknown = not safe)
  * everything idle, or the camera programs not running, for IDLE_S in a row, and enough free GPU memory -> GPU
  * back to the GPU at most once per MIN_GPU_GAP_S after a switch to the CPU (no reload storms when a camera flaps:
    every switch makes Ollama load the model again)

The knowledge service (serve.py, 127.0.0.1:5199) owns the decision. A watcher looks every WATCH_S seconds, so a camera
that starts is noticed without anybody asking a question. When the decision is CPU and Ollama still holds a model on the
graphics card, the watcher asks Ollama to unload it (keep_alive 0: an answer that is being written finishes first, about
3 s on the GPU) and looks again until the memory is really free. The other way round Ollama does not move a model by
itself either: a model that was loaded on the processor keeps answering there. So when the card becomes free, the watcher
loads that model on the card itself (found 30 Dec 2026 by looking at the real place of the model). Normally this takes 3 s;
the very first time after a start of the computer it took 55 s, which nobody should have to wait for with a question. If a
camera starts meanwhile, the model is taken off again. States and times go to gpu_transitions.jsonl.

What is NOT done: nothing is killed. If the model does not leave the card within STUCK_S, the state says so
(GPU_TRANSITION_TO_VISION, "stuck") and the request is repeated.

The portal backend asks /gpu-gate, so both assistants always pick the same device. If the portal cannot reach it, it
uses the CPU. Nobody else may decide.

    py tools/knowledge/gpu_gate.py              the decision now, measured once (reads only)
    py tools/knowledge/gpu_gate.py simulate     the rules played through with invented cameras and a fast clock
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

CAMERA_PORTS = (5100, 5101)          # tools/security_vision: camera 1, camera 2 (127.0.0.1 only); config "camera_ports"
IDLE_S = 120                         # cameras idle this long before the GPU is offered
MIN_GPU_GAP_S = 300                  # after a switch to the CPU, wait at least this long to go back
NEED_FREE_MB = 1800                  # qwen2.5:1.5b on the GPU ~1.3 GB + margin
LIVE_FPS = 0.5
CACHE_S = 2.5
WATCH_S = 3.0                        # the watcher's pace: a camera that starts is noticed within this time
LEASE_S = 20                         # a phone scan counts as running this long after its last picture
STUCK_S = 20                         # a model still on the card after this long is reported
RETRY_S = 5
SETTLE_S = 20                        # after the card became free: this long a model on the processor is moved to it
WANTED_S, LOOK_AGAIN_S, MOVE_GAP_S = 60.0, 30.0, 300.0     # a later look: only while the assistant is used; a real move at most every 5 minutes
KEEP = "15m"                         # a model moved to the card leaves it after this time without a question
HELD_MB = 30                         # less than this is no model
ON_CPU = ("cpu",)

VISION_GPU_ACTIVE = "VISION_GPU_ACTIVE"                  # live vision runs on the card, the language model on the processor
VISION_CPU_FALLBACK = "VISION_CPU_FALLBACK"              # live vision runs, but not on the card; the model stays off it too
LLM_GPU_ALLOWED = "LLM_GPU_ALLOWED"                      # no live vision: the model may use the card
GPU_TRANSITION_TO_VISION = "GPU_TRANSITION_TO_VISION"    # live vision started, a model has not left the card yet
GPU_TRANSITION_TO_LLM = "GPU_TRANSITION_TO_LLM"          # no live vision, waiting until it stays quiet
GPU_UNAVAILABLE = "GPU_UNAVAILABLE"                      # no graphics card found: everything on the processor
SAFE_CPU_ONLY = "SAFE_CPU_ONLY"                          # something is unknown or the memory is too small
STATES = (VISION_GPU_ACTIVE, VISION_CPU_FALLBACK, LLM_GPU_ALLOWED, GPU_TRANSITION_TO_VISION, GPU_TRANSITION_TO_LLM, GPU_UNAVAILABLE, SAFE_CPU_ONLY)


# ------------------------------------------------------------------------------------------------- measuring ---
def device_key(repo: str) -> str:
    """The cameras' /metrics need the device key: DEVICE_API_KEY from the environment or the repo .env."""
    k = os.environ.get("DEVICE_API_KEY", "")
    if k:
        return k
    try:
        for line in open(os.path.join(repo, ".env"), encoding="utf-8"):
            if line.startswith("DEVICE_API_KEY="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def camera_state(port: int, key: str, timeout: float = 2.6) -> dict:
    """{"port", "state": "live"|"idle"|"down"|"unknown", "fps", "gpu_free_mb", "engine", "want_fps"}; never raises.
    29 Dec 2026: Windows needs 2.0 s to refuse a connection to a closed port. With the old limit of 1.5 s a camera program
    that was simply not running read as "unknown", so the graphics card was never offered while both programs were off."""
    out = {"port": port, "state": "unknown", "fps": None, "gpu_free_mb": None}
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/metrics", headers={"X-Device-Key": key})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            m = json.loads(r.read())
    except urllib.error.URLError as e:
        refused = isinstance(e.reason, ConnectionRefusedError) or "refused" in str(e.reason).lower()
        out["state"] = "down" if refused else "unknown"          # not running = not using the GPU
        return out
    except (OSError, ValueError, socket.timeout):
        return out
    fps = float((m.get("analysis") or {}).get("fps") or 0.0)
    live = (m.get("stream") or {}).get("state") in ("STREAMING", "LIVE") or fps > LIVE_FPS
    g = m.get("gpu") or {}
    free = (g["mem_total_mb"] - g["mem_used_mb"]) if g.get("mem_total_mb") and g.get("mem_used_mb") is not None else None
    out.update(state="live" if live else "idle", fps=round(fps, 2), gpu_free_mb=free,
               engine=str((m.get("engines") or {}).get("detector") or "") or None, want_fps=(m.get("settings") or {}).get("det_fps"),
               frame_age_ms=(m.get("analysis") or {}).get("frame_age_ms"))
    return out


def ollama_models(url: str = "http://127.0.0.1:11434", timeout: float = 1.0) -> list[dict]:
    """The models Ollama has loaded and where they really are: [{"name", "vram_mb", "size_mb", "place": gpu|cpu|partly}]."""
    try:
        with urllib.request.urlopen(url + "/api/ps", timeout=timeout) as r:
            rows = json.loads(r.read()).get("models") or []
    except (OSError, ValueError, socket.timeout):
        return []
    out = []
    for m in rows:
        size, vram = float(m.get("size") or 0) / 2**20, float(m.get("size_vram") or 0) / 2**20
        out.append({"name": str(m.get("name") or m.get("model") or "?"), "vram_mb": round(vram, 1), "size_mb": round(size, 1), "ctx": m.get("context_length"),
                    "place": "cpu" if vram < 1 else "gpu" if vram >= 0.98 * size else "partly"})
    return out


def ollama_vram_mb(url: str = "http://127.0.0.1:11434", timeout: float = 1.0) -> float:
    """GPU memory (MB) held by the models Ollama has loaded right now; 0 when Ollama is not reachable."""
    return round(sum(m["vram_mb"] for m in ollama_models(url, timeout)), 1)


_GPU_SEEN: dict = {"at": -1e9, "info": None}


def gpu_info(max_age: float = 10.0) -> dict | None:
    """{"name", "total_mb", "used_mb", "free_mb", "load", "temp_c"} from nvidia-smi, or None: no NVIDIA card or driver."""
    t = time.monotonic()
    if t - _GPU_SEEN["at"] < max_age:
        return _GPU_SEEN["info"]
    info = None
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        name, total, used, load, temp = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        num = lambda v: float(v) if v.replace(".", "", 1).isdigit() else None  # noqa: E731
        info = {"name": name, "total_mb": float(total), "used_mb": float(used), "free_mb": float(total) - float(used), "load": num(load), "temp_c": num(temp)}
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    _GPU_SEEN.update(at=t, info=info)
    return info


def unload(url: str, name: str, timeout: float = 10.0) -> bool:
    """Ask Ollama to drop one model. An answer that is being written with it finishes first (Ollama counts its users)."""
    try:
        req = urllib.request.Request(url + "/api/generate", data=json.dumps({"model": name, "keep_alive": 0}).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except (OSError, ValueError, socket.timeout):
        return False


# --------------------------------------------------------------------------------------------- the phone scan ---
_LEASES: dict = {}                    # who -> until when


def load(url: str, name: str, ctx: int | None = None, timeout: float = 180.0) -> bool:
    """Loads a model without a question. Ollama puts it on the card when there is room. `ctx` as it was loaded before,
    otherwise the next question would load it once more."""
    try:
        body = {"model": name, "keep_alive": KEEP, **({"options": {"num_ctx": int(ctx)}} if ctx else {})}
        req = urllib.request.Request(url + "/api/generate", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except (OSError, ValueError, socket.timeout):
        return False


def lease(owner: str, ttl: float = LEASE_S, now: float | None = None) -> None:
    """A phone scan sent a picture: the card belongs to live vision until `ttl` seconds after its last one."""
    t = time.time() if now is None else now
    _LEASES[str(owner)[:40]] = t + max(1.0, min(float(ttl), 60.0))


def leased(now: float | None = None) -> list[str]:
    t = time.time() if now is None else now
    for k in [k for k, until in _LEASES.items() if until <= t]:
        _LEASES.pop(k, None)
    return sorted(_LEASES)


# -------------------------------------------------------------------------------------------------- deciding ---
class Gate:
    """The decision with its memory (hysteresis). `decide` is pure given `now` and what was measured."""

    def __init__(self) -> None:
        self.mode = "cpu"
        self.idle_since: float | None = None
        self.last_cpu_switch = -1e9
        self.reason = "start: CPU until the cameras are seen idle"
        self.changed_at = 0.0
        self.why = "start"            # start | vision | unknown | memory | none | wait | idle

    def _cpu(self, now: float, why: str, reason: str) -> str:
        if self.mode != "cpu":
            self.mode, self.last_cpu_switch, self.changed_at = "cpu", now, now
        self.why, self.reason = why, reason
        return self.mode

    def decide(self, now: float, cams: list[dict], scans: list[str] | None = None, card: bool = True, free_mb: float | None = None) -> str:
        """scans: running phone scans; card: is there a graphics card at all; free_mb: measured here (nvidia-smi), next to
        what the camera programs report - the smaller number counts."""
        if not card:
            self.idle_since = None
            return self._cpu(now, "none", "no graphics card found - everything runs on the processor")
        live, odd = [c for c in cams if c["state"] == "live"], [c for c in cams if c["state"] not in ("live", "idle", "down")]
        if live or odd or scans:
            self.idle_since = None
            parts = [f"camera {', '.join(str(c['port']) + ' ' + c['state'] for c in live + odd)}"] if live or odd else []
            return self._cpu(now, "vision" if live or scans else "unknown", " and ".join(parts + (["phone scan running"] if scans else [])) + " - cameras first")
        if self.idle_since is None:
            self.idle_since = now
        frees = [c["gpu_free_mb"] for c in cams if c.get("gpu_free_mb") is not None] + ([free_mb] if free_mb is not None else [])
        if frees and min(frees) < NEED_FREE_MB:
            return self._cpu(now, "memory", f"cameras idle, but only {min(frees):.0f} MB GPU memory free")
        if self.mode == "gpu":
            self.why, self.reason = "idle", "cameras idle"
            return self.mode
        idle_for, gap = now - self.idle_since, now - self.last_cpu_switch
        if idle_for >= IDLE_S and gap >= MIN_GPU_GAP_S:
            self.mode, self.changed_at, self.why, self.reason = "gpu", now, "idle", f"cameras idle for {idle_for:.0f} s"
        else:
            wait = max(IDLE_S - idle_for, MIN_GPU_GAP_S - gap)
            self.why, self.reason = "wait", f"cameras idle; GPU offered in {wait:.0f} s if they stay idle"
        return self.mode

    def state(self, cams: list[dict], held_mb: float = 0.0) -> str:
        """The name of the situation after `decide`. `held_mb`: what language models hold on the card at this moment."""
        if self.why == "none":
            return GPU_UNAVAILABLE
        if self.mode == "gpu":
            return LLM_GPU_ALLOWED
        if self.why == "vision":
            if held_mb > HELD_MB:
                return GPU_TRANSITION_TO_VISION
            at_work = [c for c in cams if c["state"] == "live"] or [c for c in cams if c["state"] == "idle"]
            named = [str(c.get("engine") or "").lower() for c in at_work]
            return VISION_CPU_FALLBACK if not at_work or all(n and any(w in n for w in ON_CPU) for n in named) else VISION_GPU_ACTIVE
        return GPU_TRANSITION_TO_LLM if self.why == "wait" else SAFE_CPU_ONLY


# --------------------------------------------------------------------------------------- the running service ---
_GATE, _LOCK = Gate(), threading.Lock()
_LAST: dict = {"at": 0.0, "body": None}
_SET: dict = {"ollama": "http://127.0.0.1:11434", "ports": None, "log": None, "release": False}      # start() fills it
_HISTORY: list[dict] = []             # the last changes, newest last
_RELEASE: dict = {"since": None, "asked": -1e9, "mb": 0.0, "busy": False, "last": None}
_MOVE: dict = {"asked": -1e9, "busy": False, "wanted": -1e9, "next": -1e9}
_WAKE = threading.Event()             # look now, do not wait for the next round
OLD_S = 10.0                          # a measurement older than this is not used while a new one is being made


def _cameras(repo: str) -> list[dict]:
    key, ports = device_key(repo), tuple(_SET["ports"] or CAMERA_PORTS)
    if len(ports) < 2:
        return [camera_state(p, key) for p in ports]
    with ThreadPoolExecutor(max_workers=len(ports)) as ex:        # one slow program must not delay the other's takeover
        return list(ex.map(lambda p: camera_state(p, key), ports))


def current(repo: str, now: float | None = None, fresh: bool = False) -> dict:
    """The shared decision (kept for CACHE_S): {"device": "gpu"|"cpu", "state", "reason", "cameras", "ar", "memory", ...}."""
    t = time.time() if now is None else now
    if _LAST["body"] is not None and _LAST["body"]["device"] == "gpu" and leased(t):
        fresh = True                                      # a phone scan has just started: the old "yes" is over
    waits = fresh or _LAST["body"] is None or t - _LAST["at"] >= OLD_S
    if not waits and t - _LAST["at"] < CACHE_S:
        return _LAST["body"]
    if not _LOCK.acquire(blocking=waits):                 # the watcher is measuring: its last result is a few seconds old
        return _LAST["body"]
    try:
        if not fresh and _LAST["body"] is not None and t - _LAST["at"] < CACHE_S:
            return _LAST["body"]
        cams = _cameras(repo)
        for i, c in enumerate(cams):
            c["camera"] = i + 1
        # 2026-11-21 audit F-05: the GPU memory the assistants' OWN models already hold counted against them. A model
        # loaded on the GPU (~1.4 GB) left "1673 MB free" < NEED_FREE_MB, the gate flipped to CPU, Ollama reloaded on
        # the CPU, and the assistants stayed there. Memory held by Ollama is the assistants' own, so add it back.
        held = ollama_vram_mb(_SET["ollama"])
        for c in cams:
            if c.get("gpu_free_mb") is not None:
                c["gpu_free_raw_mb"] = c["gpu_free_mb"]
                c["gpu_free_mb"] = round(c["gpu_free_mb"] + held, 1)
        seen = any(c.get("gpu_free_mb") is not None for c in cams)      # a camera program measured the card itself
        moved = abs(held - (_LAST["body"] or {}).get("ollama_vram_mb", 0.0)) > HELD_MB       # a model came or left: measure again
        info = gpu_info(0.0 if moved else 10.0) if _SET["release"] or not seen else None
        scans = leased(t)
        mode = _GATE.decide(t, cams, scans, card=seen or info is not None, free_mb=None if info is None else round(info["free_mb"] + held, 1))
        state = _GATE.state(cams, HELD_MB + 1 if _MOVE["busy"] and held <= HELD_MB else held)     # being loaded = not off the card yet
        until = max(_LEASES.values(), default=None)
        body = {"device": mode, "state": state, "why": _GATE.why, "reason": _GATE.reason, "cameras": cams, "ollama_vram_mb": held,
                "ar": {"active": bool(scans), "seconds_left": round(until - t) if scans and until else 0},
                "memory": {"free_mb": info["free_mb"], "total_mb": info["total_mb"]} if info else
                          {"free_mb": min(c["gpu_free_raw_mb"] for c in cams if c.get("gpu_free_raw_mb") is not None), "total_mb": None} if seen else {},
                "card": {k: info[k] for k in ("name", "load", "temp_c")} if info else None,
                "stuck": bool(_RELEASE["since"] and t - _RELEASE["since"] > STUCK_S), "released": _RELEASE["last"],
                "since": _GATE.changed_at or None, "checked_at": t}
        old = (_LAST["body"] or {}).get("state")
        if state != old:
            _note({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t)), "from": old, "to": state, "device": mode, "reason": _GATE.reason,
                   "held_mb": held, "card_used_mb": info["used_mb"] if info else None, "scan": bool(scans)})
        _LAST.update(at=t, body=body)
    finally:
        _LOCK.release()
    if _SET["release"]:
        _give_back(mode, held, t)
        _move_up(mode, t)
    return body


def changes(n: int = 20) -> list[dict]:
    """The last changes of the state, newest last (developers only)."""
    return _HISTORY[-n:]


def _note(row: dict) -> None:
    """Every change, for the developer: in memory and as a line in the private data folder. Never a reason to fail."""
    _HISTORY.append(row)
    del _HISTORY[:-50]
    if _SET["log"]:
        try:
            with open(_SET["log"], "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass


def _give_back(mode: str, held: float, now: float) -> None:
    """The decision is CPU and a model still sits on the card: ask Ollama to drop it, until it is really gone."""
    r = _RELEASE
    if mode != "cpu" or held <= HELD_MB:
        if r["since"] is not None:
            r["last"] = {"took_s": round(now - r["since"], 1), "mb": r["mb"], "at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(now))}
            _note({"at": r["last"]["at"], "event": "language model left the graphics card" if held <= HELD_MB else "kept: the card is free again",
                   "took_s": r["last"]["took_s"], "mb": r["mb"]})
        r.update(since=None, mb=0.0)
        return
    if r["since"] is None:
        r.update(since=now, mb=held, asked=-1e9)
    if r["busy"] or now - r["asked"] < RETRY_S:
        return
    r.update(asked=now, busy=True)

    def work() -> None:
        try:
            for m in ollama_models(_SET["ollama"]):
                if m["vram_mb"] > HELD_MB:
                    unload(_SET["ollama"], m["name"])
        finally:
            r["busy"] = False
    threading.Thread(target=work, daemon=True, name="gpu-release").start()


def wanted() -> None:
    """An assistant asks for the card (and is not set to the processor by its own settings)."""
    _MOVE["wanted"] = time.time()


def _move_up(mode: str, now: float) -> None:
    """A language model that sits on the processor is loaded on the card: at once when the card has just become free, and later
    when an assistant asks for the card and the model is still on the processor (one slow moment of the laptop is enough to
    put it there, and Ollama leaves a loaded model where it is). Embedding models stay on the processor."""
    r = _MOVE
    new, later = 0 <= now - _GATE.changed_at <= SETTLE_S, now - r["wanted"] <= WANTED_S and now >= r["next"]
    if mode != "gpu" or not (new or later) or r["busy"] or now - r["asked"] < RETRY_S:
        return
    r.update(asked=now, busy=True, next=now + LOOK_AGAIN_S)

    def work() -> None:
        try:
            url = _SET["ollama"]
            for m in ollama_models(url):
                if m["place"] != "cpu" or "embed" in m["name"].lower() or not unload(url, m["name"]):
                    continue
                t0 = time.time()
                ok = _GATE.mode == "gpu" and load(url, m["name"], m["ctx"])
                if ok and _GATE.mode != "gpu":                    # a camera started while it was loading
                    unload(url, m["name"])
                r["next"] = time.time() + MOVE_GAP_S              # Ollama may have no room for it: not again and again
                _note({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": "language model moved from the processor to the graphics card" if ok and _GATE.mode == "gpu"
                       else "language model taken off the processor, not loaded on the card", "model": m["name"], "took_s": round(time.time() - t0, 1)})
                break                                             # one model on the card, never two
        finally:
            r["busy"] = False
    threading.Thread(target=work, daemon=True, name="gpu-move").start()


def scan_started(owner: str, ttl: float = LEASE_S) -> None:
    """A picture of the phone scan arrived: remember it and look at once."""
    first = not leased()
    lease(owner, ttl)
    if first:
        _WAKE.set()


def _watch(repo: str) -> None:
    while True:
        _WAKE.clear()
        try:
            current(repo, fresh=True)
        except Exception as e:  # noqa: BLE001 - whatever goes wrong here, the answer must be "processor"
            with _LOCK:
                _GATE._cpu(time.time(), "unknown", f"the check failed ({e.__class__.__name__}) - CPU to be safe")
                _LAST.update(at=time.time(), body={"device": "cpu", "state": SAFE_CPU_ONLY, "reason": _GATE.reason, "cameras": [], "ollama_vram_mb": 0.0,
                                                   "ar": {"active": False}, "memory": {}, "since": None, "checked_at": time.time()})
        _WAKE.wait(WATCH_S)


def start(repo: str, cfg: dict) -> None:
    """Called once by the knowledge service. Models are only unloaded when this gate decides for them (policy "auto")."""
    _SET.update(ollama=str(cfg.get("ollama") or _SET["ollama"]).rstrip("/"), ports=tuple(int(p) for p in cfg.get("camera_ports") or ()) or None,
                release=cfg.get("llm_gpu_policy") == "auto", log=os.path.join(cfg["data"], "gpu_transitions.jsonl") if cfg.get("data") and os.path.isdir(cfg["data"]) else None)
    threading.Thread(target=_watch, args=(repo,), daemon=True, name="gpu-watch").start()


def use_gpu(cfg: dict) -> bool:
    """For this service's own LLM calls. llm_gpu_policy: "cpu" (default, as before) | "auto" (this gate)."""
    if cfg.get("llm_gpu_policy", "cpu") != "auto":
        return not cfg.get("llm_on_cpu", True)
    return current(os.path.abspath(cfg.get("repo_abs") or os.path.join(os.path.dirname(__file__), "..", "..")))["device"] == "gpu"


# ------------------------------------------------------------------------------------------------ simulation ---
def simulate(plan: list, step: float = 3.0) -> list[dict]:
    """Play a plan [(seconds, {"cams": ["idle", "live"], "scan": bool, "card": bool, "held": MB, "engine": "cpu"})] with a fast clock.
    Every change of state is one row. Nothing real is touched: no camera, no graphics card, no model."""
    g, t, rows = Gate(), 0.0, []
    for seconds, w in plan:
        end = t + seconds
        while t < end:
            cams = [{"port": CAMERA_PORTS[0] + i, "state": s, "fps": 6.9 if s == "live" else 0.0, "gpu_free_mb": w.get("free", 3300.0), "engine": w.get("engine", "directml")}
                    for i, s in enumerate(w["cams"])]
            g.decide(t, cams, ["phone"] if w.get("scan") else [], card=w.get("card", True))
            s = g.state(cams, w.get("held", 0.0))
            if not rows or rows[-1]["state"] != s:
                rows.append({"t": round(t), "state": s, "device": g.mode, "reason": g.reason})
            t += step
    return rows


if __name__ == "__main__":
    if sys.argv[1:2] == ["simulate"]:
        for title, plan in [("both cameras, then off, then camera 2 again", [(60, {"cams": ["live", "live"]}), (400, {"cams": ["idle", "idle"]}), (6, {"cams": ["idle", "live"], "held": 1400}), (30, {"cams": ["idle", "live"]})]),
                            ("a camera that connects and disconnects every 30 s", [(400, {"cams": ["idle", "idle"]})] + [(30, {"cams": [s, "idle"]}) for s in ("live", "idle") * 6] + [(400, {"cams": ["idle", "idle"]})]),
                            ("phone scan alone", [(400, {"cams": ["idle", "idle"]}), (60, {"cams": ["idle", "idle"], "scan": True}), (400, {"cams": ["idle", "idle"]})]),
                            ("no graphics card", [(400, {"cams": ["down", "down"], "card": False})])]:
            print(f"\n{title}")
            for r in simulate(plan):
                print(f"  {r['t']:>5} s  {r['state']:<26} assistant on {r['device']}  {r['reason']}")
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, here)
        import kb
        c = kb.load_config()
        _SET.update(ollama=c["ollama"], ports=tuple(c.get("camera_ports") or ()) or None)
        print(json.dumps({**current(c["repo"]), "models": ollama_models(c["ollama"]), "card_now": gpu_info()}, indent=1, default=str))
