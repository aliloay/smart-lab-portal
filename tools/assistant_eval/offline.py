"""Ask the answer engine directly, without web server and language model (2026-12-29).

Runs inside a backend container against the filled test database (fixture.py) and writes the same lines as run_eval.py,
so score.py can judge them. For the daily work on the rules: all questions take about a minute.

    docker exec -w /app <container> python /eval/offline.py /tmp/out.jsonl [--split dev] [--ids a,b] [--category people]
        [--scenario day] [--paraphrases]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, "/app")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out")
    a.add_argument("--split", default="dev")
    a.add_argument("--ids")
    a.add_argument("--category")
    a.add_argument("--scenario", default="day")
    a.add_argument("--paraphrases", action="store_true")
    a.add_argument("--tab")
    a.add_argument("--meaning", action="store_true", help="also compare by meaning (needs the embedding model)")
    o = a.parse_args()
    from sqlalchemy import select

    from app.core.config import settings
    from app.db.session import SessionLocal
    from app.models import User
    from app.services.assistant import engine, meaning, scene
    from app.services.assistant.base import utcnow
    from app.services.assistant.router import Ctx
    from fixture import email
    from run_eval import load_bank, shown, shown_sources
    if not settings.DATABASE_URL.rsplit("/", 1)[-1].split("?")[0].endswith("_test"):
        raise SystemExit("only a test database")
    if o.meaning:
        meaning.prepare(wait=True)
    else:
        meaning.prepare = lambda wait=False: None
    ids = set(o.ids.split(",")) if o.ids else None
    n = 0
    with pathlib.Path(o.out).open("w", encoding="utf-8", newline="\n") as f, SessionLocal() as db:
        for c in load_bank():
            if (ids and c["id"] not in ids) or (o.category and c["category"] != o.category) \
                    or (not ids and (c.get("split", "dev") != o.split or c.get("scenario", "day") != o.scenario)):
                continue
            user = db.scalar(select(User).where(User.email == email(c.get("role") or "staff")))
            for tab in c["tabs"]:
                if o.tab and tab != o.tab:
                    continue
                for v, q in enumerate([c["user_question"], *((c.get("paraphrases") or []) if o.paraphrases else [])]):
                    history = []

                    def ask(text):
                        t0, http = time.perf_counter(), None
                        try:
                            target = scene.target(db, c.get("target") or {}, None) if tab == "scan" else None
                            r = engine.think(Ctx(db, user, utcnow(), tab, list(history), target), text)
                            d = r.out()
                            if r.open:
                                d["open"] = [x[1].text for x in r.open]
                        except scene.Unknown as exc:
                            d, http = {"answer": "", "error": str(exc)}, 404
                        return d, time.perf_counter() - t0, http
                    for e in c.get("earlier") or []:
                        d, _, _ = ask(e)
                        history += [{"role": "user", "content": e}, {"role": "assistant", "content": d["answer"]}]
                    d, s, http = ask(q)
                    f.write(json.dumps({"id": c["id"], "tab": tab, "variant": v, "run": 0, "question": q, "text": shown(d), "steps": [],
                                        "sources_shown": shown_sources(d.get("sources") or []), "first_s": s, "total_s": s, "http": http,
                                        "error": d.get("error"), "raw": {k: x for k, x in d.items() if k not in ("answer", "charts")}},
                                       ensure_ascii=False, default=str) + "\n")
                    n += 1
    print(n, "answers")


if __name__ == "__main__":
    main()
