"""
How fast is each installed language model, on the processor and on the graphics card, and what does it do to the cameras?
(30 Dec 2026)

    bench_models.py messages --out /tmp/bench --limit 8 > messages.json        the assistant's own prompts, made in the test copy
    py tools/assistant_eval/bench_speed.py --ollama http://127.0.0.1:11435 --messages messages.json --out speed.jsonl
       --models qwen2.5:1.5b,qwen3:1.7b --places cpu,gpu [--cams 0,1,2 --detector <yolo26s.onnx> --pictures <folder>]

For every model and place: one cold start (nothing loaded before) and the warm runs, each a different question. Where the model
really is comes from Ollama (/api/ps) and from the card's own memory (nvidia-smi), not from what was asked for. With --cams the
lab's person detector runs beside it at the pace of the cameras (vision_load.py), so both directions can be seen: what the
cameras cost the model, and what the model costs the cameras. A private Ollama is needed; the portal's own is refused.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import subprocess
import sys
import time
import urllib.request

import psutil

HERE = os.path.dirname(os.path.abspath(__file__))


def post(url: str, body: dict, timeout: float = 300):
    return urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout)


def loaded(url: str) -> list[dict]:
    return json.load(urllib.request.urlopen(url + "/api/ps", timeout=10)).get("models") or []


def unload(url: str) -> None:
    for m in loaded(url):
        post(url + "/api/generate", {"model": m["name"], "keep_alive": 0}, 60).read()
    for _ in range(40):
        if not loaded(url):
            break
        time.sleep(0.25)
    time.sleep(1.5)


def card() -> tuple[int, int, int]:
    """(memory in use MB, load %, temperature) of the graphics card"""
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
    return tuple(int(x) for x in out.strip().split("\n")[0].split(","))  # type: ignore[return-value]


def runner_mb(port: int) -> int:
    """Main memory of the model programs that belong to this Ollama (its child processes)."""
    total = 0
    for c in psutil.net_connections("tcp"):
        if c.laddr and c.laddr.port == port and c.status == "LISTEN" and c.pid:
            for p in psutil.Process(c.pid).children(recursive=True):
                try:
                    total += p.memory_info().rss
                except psutil.Error:
                    pass
            break
    return round(total / 2 ** 20)


def ask(url: str, model: str, messages: list, place: str, ctx: int, threads: int) -> dict:
    opts = {"temperature": 0.2, "num_ctx": ctx, "num_predict": 140, "num_thread": threads}
    if place == "cpu":
        opts["num_gpu"] = 0
    body = {"model": model, "messages": messages, "stream": True, "options": opts, "keep_alive": "10m"}
    if model.startswith(("qwen3", "deepseek")):
        body["think"] = False
    psutil.cpu_percent(None)
    t0, first, text, last = time.perf_counter(), None, "", {}
    with post(url + "/api/chat", body) as r:
        for line in r:
            d = json.loads(line)
            piece = (d.get("message") or {}).get("content") or ""
            if piece and first is None:
                first = time.perf_counter() - t0
            text += piece
            if d.get("done"):
                last = d
    return {"first_s": round(first or 0, 3), "total_s": round(time.perf_counter() - t0, 3), "load_s": round((last.get("load_duration") or 0) / 1e9, 3), "prompt_tokens": last.get("prompt_eval_count"),
            "prompt_tps": round((last.get("prompt_eval_count") or 0) / max(1e-9, (last.get("prompt_eval_duration") or 0) / 1e9), 1), "tokens": last.get("eval_count"),
            "tps": round((last.get("eval_count") or 0) / max(1e-9, (last.get("eval_duration") or 1) / 1e9), 1), "cpu_pct": psutil.cpu_percent(None), "text": text[:300]}


def real_place(url: str, model: str) -> tuple[str, int, int]:
    m = next((m for m in loaded(url) if m["name"].startswith(model)), None)
    if m is None:
        return "not loaded", 0, 0
    size, v = m.get("size") or 0, m.get("size_vram") or 0
    return ("cpu" if v < 1e6 else "gpu" if v >= 0.98 * size else "partly"), round(size / 2 ** 20), round(v / 2 ** 20)


class Cameras:
    """The stand-in for the cameras in its own process."""

    def __init__(self, n: int, a):
        self.n, self.path = n, a.out + f".load{n}.tmp"
        if n:
            self.p = subprocess.Popen([sys.executable, "-X", "utf8", os.path.join(HERE, "vision_load.py"), "--model", a.detector, "--pictures", a.pictures, "--cams", str(n), "--out", self.path],
                                      stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(120):
                time.sleep(0.5)
                if os.path.isfile(self.path) and open(self.path, encoding="utf-8").read().count("\n") > 4:
                    break

    def between(self, a: float, b: float) -> dict:
        if not self.n:
            return {}
        rows = [json.loads(x) for x in open(self.path, encoding="utf-8").read().split("\n")[1:] if x.strip()]
        rows = [r for r in rows if a + 1 <= r["t"] <= b + 0.5]
        ms, age = sorted(x for r in rows for x in r["ms"]), sorted(x for r in rows for x in r["age_ms"])
        if not ms:
            return {}
        return {"cam_per_s": round(st.mean(r["per_s_and_camera"] for r in rows), 2), "cam_ms": round(st.median(ms)), "cam_ms95": round(ms[int(0.95 * (len(ms) - 1))]),
                "cam_age": round(st.median(age)), "cam_age95": round(age[int(0.95 * (len(age) - 1))]), "cam_s": len(rows)}

    def close(self) -> None:
        if self.n:
            self.p.stdin.close()
            try:
                self.p.wait(10)
            except subprocess.TimeoutExpired:
                self.p.kill()
            os.remove(self.path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ollama", required=True)
    ap.add_argument("--messages", required=True)
    ap.add_argument("--models", required=True)
    ap.add_argument("--places", default="cpu,gpu")
    ap.add_argument("--cams", default="0")
    ap.add_argument("--detector")
    ap.add_argument("--pictures")
    ap.add_argument("--warm", type=int, default=5)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    url = a.ollama.rstrip("/")
    port = int(url.rsplit(":", 1)[1])
    if port == 11434:
        sys.exit("This is the portal's own model server. Start a private one on another port.")
    qs = json.load(open(a.messages, encoding="utf-8"))
    with open(a.out, "a", encoding="utf-8") as f:
        for n in [int(x) for x in a.cams.split(",")]:
            unload(url)
            cams = Cameras(n, a)
            if n:
                t = time.time()
                time.sleep(8)
                alone = {"what": "cameras alone", "cams": n, **cams.between(t, time.time()), "card_mb": card()[0]}
                f.write(json.dumps(alone) + "\n")
                print(f"{n} camera(s) alone: {alone.get('cam_per_s')} pictures/s each, {alone.get('cam_ms')} ms (95 % {alone.get('cam_ms95')}), age {alone.get('cam_age')} ms, card {alone['card_mb']} MB", flush=True)
            for place in a.places.split(","):
                for model in a.models.split(","):
                    unload(url)
                    before = card()[0]
                    rows, t = [], time.time()
                    for i in range(a.warm + 1):
                        rows.append(ask(url, model, qs[i % len(qs)], place, a.ctx, a.threads))
                        if i == 0:
                            real, size, vram = real_place(url, model)
                            mem, _, _ = card()
                            ram = runner_mb(port)
                    busy = cams.between(t, time.time())
                    temp = card()[2]
                    cold, warm = rows[0], rows[1:]
                    p95 = lambda k: sorted(r[k] for r in warm)[-1] if len(warm) < 20 else sorted(r[k] for r in warm)[int(0.95 * (len(warm) - 1))]  # noqa: E731
                    out = {"what": "model", "model": model, "asked_place": place, "place": real, "cams": n, "cold_first_s": cold["first_s"], "cold_total_s": cold["total_s"], "load_s": cold["load_s"],
                           "first_s": round(st.median(r["first_s"] for r in warm), 2), "first_s_max": round(p95("first_s"), 2), "total_s": round(st.median(r["total_s"] for r in warm), 2),
                           "total_s_max": round(p95("total_s"), 2), "tps": round(st.median(r["tps"] for r in warm), 1), "prompt_tps": round(st.median(r["prompt_tps"] for r in warm)),
                           "prompt_tokens": round(st.median(r["prompt_tokens"] or 0 for r in warm)), "tokens": round(st.median(r["tokens"] or 0 for r in warm)), "cpu_pct": round(st.median(r["cpu_pct"] for r in warm)),
                           "size_mb": size, "vram_mb": vram, "card_mb_more": mem - before, "ram_mb": ram, "temp_c": temp, **busy, "runs": rows}
                    f.write(json.dumps(out, ensure_ascii=False) + "\n")
                    f.flush()
                    print(f"{model:14s} {real:7s} cams {n} | cold {out['cold_total_s']:.1f} s (loading {out['load_s']:.1f}) | first word {out['first_s']:.2f} (max {out['first_s_max']:.2f}), all {out['total_s']:.2f} "
                          f"(max {out['total_s_max']:.2f}) s | {out['tps']:.0f} tokens/s | card +{out['card_mb_more']} MB, RAM {ram} MB, processor {out['cpu_pct']} %"
                          + (f" | cameras {busy.get('cam_per_s')} /s, {busy.get('cam_ms')} ms (95 % {busy.get('cam_ms95')}), age 95 % {busy.get('cam_age95')} ms" if n else ""), flush=True)
            cams.close()
    unload(url)


if __name__ == "__main__":
    main()
