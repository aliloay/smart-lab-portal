"""
The camera-first rule with real model placement: invented cameras (ports 5190/5191), the real gate (tools/knowledge/
gpu_gate.py) and a private Ollama. After every step the place of the model is read from Ollama (/api/ps) and the memory
of the graphics card from nvidia-smi - not from the gate's own variables.

    py tools/assistant_eval/gpu_switch_test.py --ollama http://127.0.0.1:11435 --model qwen2.5:1.5b [--gpu] [--out file.json]

Without --gpu only the processor cases run (nothing is put on the graphics card). With --gpu the card must have room for the
model: when it has not, the case is reported as NOT RUN, never as passed. The quiet times are shortened (6 s and 8 s).
It refuses the live Ollama (11434): the test unloads models.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "knowledge"), HERE]
import gpu_gate as G  # noqa: E402
from fake_cameras import Camera  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--ollama", default="http://127.0.0.1:11435")
ap.add_argument("--model", default="qwen2.5:1.5b")
ap.add_argument("--gpu", action="store_true")
ap.add_argument("--out")
A = ap.parse_args()
if ":11434" in A.ollama:
    raise SystemExit("this test unloads models - use a private Ollama, not the live one")
EMBED = "embed" in A.model
G.IDLE_S, G.MIN_GPU_GAP_S, G.CACHE_S, G.RETRY_S, G.STUCK_S, G.LEASE_S = 6, 8, 0.3, 2, 8, 4
G._SET.update(ollama=A.ollama, ports=(5190, 5191), release=True, log=None)
rows: list[dict] = []


def post(path: str, body: dict, timeout: float = 120.0) -> dict:
    r = urllib.request.Request(A.ollama + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.loads(f.read())


def ask(words: int = 24) -> dict:
    """One question the way the portal asks it: first the gate, then the model with or without the graphics card."""
    cpu = G.current(".", fresh=True)["device"] != "gpu"
    t = time.time()
    opt = {"num_ctx": 2048, **({"num_gpu": 0} if cpu else {})}
    if EMBED:
        post("/api/embed", {"model": A.model, "input": "Where is the UR5e?", "keep_alive": "5m", "options": opt})
        return {"asked_on": "cpu" if cpu else "gpu", "s": round(time.time() - t, 1)}
    out = post("/api/generate", {"model": A.model, "prompt": "Say in one sentence what a laboratory is.", "stream": False, "think": False, "keep_alive": "5m", "options": {**opt, "num_predict": words}})
    n, s = out.get("eval_count") or 0, (out.get("eval_duration") or 1) / 1e9
    return {"asked_on": "cpu" if cpu else "gpu", "s": round(time.time() - t, 1), "words_ok": bool(out.get("response", "").strip()), "tokens_per_s": round(n / s, 1)}


def place() -> str:
    m = [x for x in G.ollama_models(A.ollama, 3) if x["name"].startswith(A.model.split(":")[0])]
    return "not loaded" if not m else m[0]["place"] if m[0]["place"] != "partly" else f"partly ({m[0]['vram_mb']:.0f} of {m[0]['size_mb']:.0f} MB on the card)"


def used() -> float | None:
    i = G.gpu_info(0)
    return i["used_mb"] if i else None


def check(no: str, title: str, ok: bool | None, **more) -> None:
    b = G.current(".", fresh=True)
    rows.append({"case": no, "title": title, "result": "NOT RUN" if ok is None else "pass" if ok else "FAIL", "state": b["state"], "device": b["device"], "model_place": place(), "card_used_mb": used(), **more})
    print(f"{rows[-1]['result']:<8}{no:<4}{title:<66} {b['state']:<26} model: {rows[-1]['model_place']:<14} {more if more else ''}", flush=True)


def until(what, limit: float) -> float | None:
    """Look like the watcher does (every half second here) until it is true; the seconds it took."""
    t = time.time()
    while time.time() - t < limit:
        G.current(".", fresh=True)
        if what():
            return round(time.time() - t, 1)
        time.sleep(0.5)
    return None


def state() -> str:
    return G.current(".", fresh=True)["state"]


one, two = Camera(5190, "live").start(), Camera(5191, "live").start()
real_info = G.gpu_info
if not A.gpu:                                  # the rules only: a card with room, invented
    G.gpu_info = lambda max_age=10.0: {"name": "invented card", "total_mb": 4096.0, "used_mb": 700.0, "free_mb": 3396.0, "load": 0.0, "temp_c": 40.0}
shown_info = G.gpu_info
t_all = time.time()

a = ask()
check("1", "both cameras analyse: the model works on the processor", state() == G.VISION_GPU_ACTIVE and a["asked_on"] == "cpu" and place() == "cpu", **a)
two.state = "idle"
a = ask()
check("2", "only camera 1", state() == G.VISION_GPU_ACTIVE and a["asked_on"] == "cpu" and place() == "cpu", **a)
one.state, two.state = "idle", "live"
a = ask()
check("3", "only camera 2", state() == G.VISION_GPU_ACTIVE and a["asked_on"] == "cpu" and place() == "cpu", **a)
one.engine = two.engine = "openvino-cpu"
check("3b", "camera analyses on the processor: the model still stays off the card", state() == G.VISION_CPU_FALLBACK and G.current(".")["device"] == "cpu")
one.engine = two.engine = "directml-gpu0 (28 ms)"
G.lease("phone scan")
check("7", "camera and phone scan together", state() == G.VISION_GPU_ACTIVE and ask()["asked_on"] == "cpu" and place() == "cpu")
two.state = "idle"
G.lease("phone scan")
a = ask()
check("6", "phone scan alone", state() == G.VISION_GPU_ACTIVE and a["asked_on"] == "cpu" and place() == "cpu", **a)
G._LEASES.clear()                              # the phone scan ended
one.state = "odd"
check("8b", "a camera program answers with an error: processor to be safe", until(lambda: state() == G.SAFE_CPU_ONLY, 8) is not None and ask()["asked_on"] == "cpu")
one.state = "live"
one.stop()                                     # crashed while it was analysing
check("8c", "a camera program crashes: no jump to the card, first the quiet time", state() == G.GPU_TRANSITION_TO_LLM and G.current(".")["device"] == "cpu")
one = Camera(5190, "idle").start()
G.gpu_info = lambda max_age=10.0: None
keep, one.free_mb = Camera.body, 3300.0
Camera.body = lambda self: {k: v for k, v in keep(self).items() if k != "gpu"}
a = ask()
check("8", "no graphics card: everything on the processor, answers still come", state() == G.GPU_UNAVAILABLE and a["asked_on"] == "cpu" and place() == "cpu", **a)
Camera.body, G.gpu_info = keep, shown_info

two.state = "idle"
waited = until(lambda: state() == G.LLM_GPU_ALLOWED, 40)
free = (real_info(0) or {}).get("free_mb") or 0
full = waited is None and A.gpu and free < G.NEED_FREE_MB
check("4a", "all cameras off, no phone scan: the card is offered after the quiet time", None if full else waited is not None, waited_s=waited, **({"why": f"only {free:.0f} MB free"} if full else {}))
one.stop(), two.stop()
G._GATE, G._LAST["body"] = G.Gate(), None
waited = until(lambda: state() == G.LLM_GPU_ALLOWED, 40) if not full else None
check("4b", "both camera programs switched off: the same", None if full else waited is not None, waited_s=waited)
one, two = Camera(5190, "idle").start(), Camera(5191, "idle").start()
if not A.gpu:
    for no, title in [("4", "the model really moves to the card"), ("5", "a camera starts: the model leaves the card"), ("5b", "a camera starts while an answer is written"), ("9", "restart of the gate with a model on the card")]:
        check(no, title, None, why="started without --gpu")
else:
    before = used()
    ask() if not G.ollama_models(A.ollama, 3) else None
    moved = until(lambda: any(m["vram_mb"] > G.HELD_MB for m in G.ollama_models(A.ollama, 3)) and not G._MOVE["busy"], 90)
    try:
        a = {"moved_after_s": moved, **ask()}
    except OSError as e:
        a = {"error": str(e)[:80]}
    on_card = [m for m in G.ollama_models(A.ollama, 3) if m["vram_mb"] > G.HELD_MB]
    if not on_card and free >= G.NEED_FREE_MB and not a.get("error"):          # there was room, so this is a fault and not a missing test
        check("4", "the model really moves to the card", False, card_before_mb=before, free_mb=free, **a)
    elif not on_card:
        for no, title in [("4", "the model really moves to the card"), ("5", "a camera starts: the model leaves the card"), ("5b", "a camera starts while an answer is written"), ("9", "restart of the gate with a model on the card")]:
            check(no, title, None, why=f"no room: {free:.0f} MB free before", **a)
    else:
        check("4", "the model really moves to the card", a["asked_on"] == "gpu", card_before_mb=before, **a)
        two.state = "live"
        took = until(lambda: G.ollama_vram_mb(A.ollama) <= G.HELD_MB, 30)
        time.sleep(1)
        after = used()
        check("5", "a camera starts: the model leaves the card", took is not None, left_after_s=took, card_after_mb=after)
        a = ask()
        check("5a", "the next answer comes from the processor", a["asked_on"] == "cpu" and place() == "cpu", **a)
        two.state = "idle"
        until(lambda: state() == G.LLM_GPU_ALLOWED, 40)
        ask()
        if not EMBED:
            got: dict = {}
            th = threading.Thread(target=lambda: got.update(ask(120)))
            th.start()
            time.sleep(0.8)
            one.state = "live"
            took = until(lambda: G.ollama_vram_mb(A.ollama) <= G.HELD_MB, 40)
            th.join(60)
            check("5b", "a camera starts while an answer is written: it is finished, then the model leaves", bool(got.get("words_ok")) and took is not None, left_after_s=took, **got)
            one.state = "idle"
            until(lambda: state() == G.LLM_GPU_ALLOWED, 40)
            ask()
        G._GATE, G._LAST["body"] = G.Gate(), None                                             # the service was restarted
        G._RELEASE.update(since=None, asked=-1e9, busy=False)
        two.state = "live"
        first = state()
        took = until(lambda: G.ollama_vram_mb(A.ollama) <= G.HELD_MB, 30)
        check("9", "restart of the gate with a model on the card", first == G.GPU_TRANSITION_TO_VISION and took is not None, first_state=first, left_after_s=took)
        two.state = "idle"
        until(lambda: state() == G.LLM_GPU_ALLOWED, 40)
        ask()
        real_unload, G.unload = G.unload, lambda *a, **k: False
        one.state = "live"
        until(lambda: G.current(".", fresh=True)["stuck"], 20)
        b = G.current(".", fresh=True)
        check("11", "a model that does not leave is reported, new answers use the processor", b["stuck"] and b["device"] == "cpu" and b["state"] == G.GPU_TRANSITION_TO_VISION)
        G.unload = real_unload
        until(lambda: G.ollama_vram_mb(A.ollama) <= G.HELD_MB, 30)
one.state = two.state = "idle"
G._GATE = G.Gate()
flips = 0
last = None
for i in range(24):                            # connects and disconnects every second
    one.state = "live" if i % 2 else "idle"
    d = G.current(".", fresh=True)["device"]
    flips += last is not None and d != last
    last = d
    time.sleep(0.5)
check("12", "a flapping camera: no change of the device", flips == 0, changes=flips)
one.state = "live"
a = ask()
check("10", "questions are answered while a camera works", a["s"] < 60 and (EMBED or a["words_ok"]), **a)
one.stop(), two.stop()
bad = [r for r in rows if r["result"] == "FAIL"]
print(f"\n{sum(r['result'] == 'pass' for r in rows)} passed, {len(bad)} failed, {sum(r['result'] == 'NOT RUN' for r in rows)} not run, {time.time() - t_all:.0f} s; model {A.model}")
if A.out:
    json.dump({"model": A.model, "at": time.strftime("%Y-%m-%d %H:%M"), "card": real_info(0), "history": G._HISTORY, "rows": rows}, open(A.out, "w", encoding="utf-8"), indent=1, default=str)
raise SystemExit(bool(bad))
