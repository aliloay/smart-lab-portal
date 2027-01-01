"""Ask a TEST copy of the portal the questions of the bank and write down exactly what a person would see (2026-12-29).

    py tools/assistant_eval/run_eval.py --base http://127.0.0.1:8100 --out answers.jsonl
        [--ids people-01,door-02] [--category people] [--tab lab|project|scan] [--split dev|holdout]
        [--paraphrases] [--repeat 3] [--pause 0.5] [--resume]

Only the standard library is used. The live portal is refused: the questions run as invented people against a filled
test database (fixture.py). score.py reads the output; this script judges nothing.

One output line per question and tab: the text on the page, the search steps shown, the source names shown, the time to
the first word and to the end, and the raw fields the page received.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixture import PASSWORD, email  # noqa: E402

LIVE_PORTS = {None, 80, 443, 8000, 8080, 8443}          # the real portal; never the target of a test run


def load_bank(path=None) -> list[dict]:
    files = [pathlib.Path(path)] if path else sorted((HERE / "questions").glob("*.jsonl"))
    rows = []
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as exc:
                    raise SystemExit(f"{f.name}:{n}: {exc}") from exc
    return rows


class Portal:
    def __init__(self, base: str, timeout: float = 240):
        u = urlsplit(base)
        if u.port in LIVE_PORTS or u.hostname not in ("127.0.0.1", "localhost"):
            raise SystemExit(f"refusing {base}: only a test copy on this computer is asked (not the live portal)")
        self.base, self.timeout, self.tokens = base.rstrip("/"), timeout, {}

    def _open(self, path: str, body=None, who: str | None = None):
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        if who:
            req.add_header("Authorization", "Bearer " + self.token(who))
        return urllib.request.urlopen(req, timeout=self.timeout)

    def token(self, who: str) -> str:
        if who not in self.tokens:
            with self._open("/api/auth/login", {"email": email(who), "password": PASSWORD}) as r:
                self.tokens[who] = json.load(r)["access_token"]
        return self.tokens[who]

    def stream(self, path: str, body: dict, who: str):
        """(seconds since the request, event) for every line of an NDJSON answer."""
        t0 = time.perf_counter()
        with self._open(path, body, who) as r:
            for raw in r:
                if raw.strip():
                    yield time.perf_counter() - t0, json.loads(raw)

    # ------------------------------------------------------------------ what each tab puts on the page ---
    def lab(self, q: str, history: list, who: str, student: bool = False) -> dict:
        out = {"text": "", "steps": [], "sources": [], "first_s": None}
        for t, e in self.stream(f"/api/ai/{'student/' if student else ''}ask/stream", {"question": q, "history": history}, who):
            kind = e.get("type")
            if kind == "token" and e.get("text"):
                out["first_s"] = out["first_s"] or t
                out["text"] += e["text"]
            elif kind == "final":
                out["first_s"] = out["first_s"] or t
                out["text"] = shown(e)
                out["raw"] = {k: v for k, v in e.items() if k not in ("answer", "type", "charts")}
                out["sources"] = e.get("sources") or []
                out["charts"] = len(e.get("charts") or [])
            elif kind == "error":
                out["error"] = e.get("detail")
            out["total_s"] = t
        return out

    def project(self, q: str, history: list, who: str) -> dict:
        out = {"text": "", "steps": [], "sources": [], "first_s": None}
        for t, e in self.stream("/api/knowledge/ask", {"question": q[:600], "history": history}, who):
            kind = e.get("type")
            if kind == "meta":
                out["route_shown"] = e.get("route")
                out["sources"] = e.get("citations") or out["sources"]
            elif kind == "step":
                out["steps"].append(e.get("text"))
            elif kind == "sources":
                out["sources"] = e.get("sources") or []
            elif kind == "token" and e.get("text"):
                out["first_s"] = out["first_s"] or t
                out["text"] += e["text"]
            elif kind == "done":
                if not out["text"] and e.get("answer") and e.get("route") != "lookup":
                    out["text"] = e["answer"]
                if e.get("route") and e.get("freshness"):              # the new answers carry their extra lines here
                    out["text"], out["sources"] = shown(e), e.get("sources") or []
                if out["text"]:
                    out["first_s"] = out["first_s"] or t
                if e.get("status") != "completed":
                    out["error"] = e.get("error") or e.get("status")
                out["raw"] = {k: v for k, v in e.items() if k not in ("answer", "type")}
            out["total_s"] = t
        return out

    def scan(self, q: str, history: list, who: str, target: dict) -> dict:
        t0 = time.perf_counter()
        with self._open("/api/scan/ask", {"question": q[:500], "history": history[-6:], **(target or {})}, who) as r:
            e = json.load(r)
        t = time.perf_counter() - t0
        return {"text": shown(e), "steps": [], "sources": e.get("sources") or [], "first_s": t, "total_s": t,
                "raw": {k: v for k, v in e.items() if k not in ("answer", "live")}}


def ask(p: Portal, tab: str, q: str, history: list, case: dict) -> dict:
    who = case.get("role") or "staff"
    try:
        if tab == "lab":
            return p.lab(q, history, who, student=who not in ("staff", "admin"))
        if tab == "project":
            return p.project(q, history, who)
        return p.scan(q, history, who, case.get("target") or {})
    except urllib.error.HTTPError as exc:
        try:
            detail = json.load(exc).get("detail")
        except ValueError:
            detail = None
        return {"text": "", "steps": [], "sources": [], "http": exc.code, "error": str(detail or exc)}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"text": "", "steps": [], "sources": [], "error": f"{type(exc).__name__}: {exc}"}


def shown(e: dict) -> str:
    """The text a page prints for one answer: the answer, its extra lines, and the small note about its limits."""
    return "\n".join([e.get("answer") or "", *(f"- {x}" for x in e.get("details") or []),
                      *([" ".join(e["limitations"])] if e.get("limitations") else [])]).strip()


def shown_sources(rows) -> list[str]:
    """The source names as the page prints them (old pages: file, heading and label; new pages: the title)."""
    out = []
    for s in rows:
        if isinstance(s, str):
            out.append(s)
        elif s.get("title"):
            out.append(" - ".join(str(x) for x in (s["title"], s.get("date")) if x))
        else:
            out.append(" - ".join(str(x) for x in (s.get("source"), s.get("heading"), s.get("label")) if x))
    return out


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--base", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--bank")
    a.add_argument("--ids")
    a.add_argument("--category")
    a.add_argument("--tab", choices=("lab", "project", "scan"))
    a.add_argument("--split", choices=("dev", "holdout"))
    a.add_argument("--scenario", default="day", help="only the questions written for this content of the test database")
    a.add_argument("--paraphrases", action="store_true")
    a.add_argument("--repeat", type=int, default=1)
    a.add_argument("--pause", type=float, default=0.0)
    a.add_argument("--timeout", type=float, default=240)
    a.add_argument("--resume", action="store_true")
    o = a.parse_args()
    p = Portal(o.base, o.timeout)
    ids = set(o.ids.split(",")) if o.ids else None
    done = set()
    out = pathlib.Path(o.out)
    if o.resume and out.exists():
        done = {(r["id"], r["tab"], r["variant"], r["run"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    n = 0
    with out.open("a" if o.resume else "w", encoding="utf-8", newline="\n") as f:
        for c in load_bank(o.bank):
            if (ids and c["id"] not in ids) or (o.category and c["category"] != o.category) \
                    or (o.split and c.get("split", "dev") != o.split) or (not ids and c.get("scenario", "day") != o.scenario):
                continue
            wordings = [c["user_question"], *(c.get("paraphrases") or [] if o.paraphrases else [])]
            for tab in c["tabs"]:
                if o.tab and tab != o.tab:
                    continue
                for v, q in enumerate(wordings):
                    for run in range(o.repeat):
                        if (c["id"], tab, v, run) in done:
                            continue
                        history = []
                        for earlier in c.get("earlier") or []:            # a conversation: ask the earlier turns first
                            r = ask(p, tab, earlier, history, c)
                            history += [{"role": "user", "content": earlier}, {"role": "assistant", "content": r["text"][:7900]}]
                        r = ask(p, tab, q, history, c)
                        r["sources_shown"] = shown_sources(r.pop("sources"))
                        f.write(json.dumps({"id": c["id"], "tab": tab, "variant": v, "run": run, "question": q, **r},
                                           ensure_ascii=False) + "\n")
                        f.flush()
                        n += 1
                        print(f"{c['id']:<18} {tab:<8} {r.get('total_s') or 0:6.2f} s  "
                              f"{(r.get('error') or r['text']).strip()[:96]!r}", flush=True)
                        time.sleep(o.pause)
    print(f"{n} answers written to {out}")


if __name__ == "__main__":
    main()
