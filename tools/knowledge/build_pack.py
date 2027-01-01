"""
Checked answers: docs/faq/*.md -> backend/app/assistant_data/pack.json (29 Dec 2026)

    py tools/knowledge/build_pack.py            build the file
    py tools/knowledge/build_pack.py --check    only check: exit 1 when the built file is not up to date
    py tools/knowledge/build_pack.py --words    the words the project's documents use -> assistant_data/words.txt: the
                                                typing help must never "correct" one of them ("backend" is not "backed")

The pages in docs/faq are the one place where an answer is written. The portal's image holds only backend/, so it gets
the answers as one built file, without the internal evidence paths: what is not in the file cannot be shown by mistake.
How an entry is written: docs/faq/README.md.
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import sys
from collections import Counter
from typing import Optional

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(REPO, "backend", "app", "assistant_data", "pack.json")
WORDS = os.path.join(os.path.dirname(OUT), "words.txt")

KINDS = {"CURRENT_CODE", "CURRENT_CONFIG", "LIVE_DB", "TESTED", "DOCUMENTED", "HISTORICAL", "OWNER_REPORTED", "PROPOSAL"}
INTENTS = set("""person_current_location person_booking_status person_last_recorded_presence equipment_physical_location
device_current_status device_last_seen inventory_current_estimate inventory_count_method inventory_calibration
environment_current_reading environment_alert_status booking_and_access_workflow door_authentication
offline_and_failure_behavior robot_monitoring maintenance_current_issue maintenance_historical_issue system_architecture
security_and_permissions camera_and_identity_limitations AI_assistant_and_automation test_result_or_metric
project_how_to_or_procedure project_history_or_decision unknown_or_ambiguous""".split())
FIELDS = ("title", "kind", "date", "intent", "about", "role")      # role=staff: never given to a student


def _fields(line: str) -> dict:
    out = {}
    for part in line.split("|"):
        k, _, v = part.partition("=")
        if k.strip() in FIELDS:
            out[k.strip()] = v.strip()
    return out


def parse(path: str, rel: Optional[str] = None) -> list:
    """The entries of one page, in order. "Defaults:" applies to what follows, "Meta:" to its own entry only."""
    rel = rel or os.path.basename(path)
    out, defaults, cur = [], {}, None
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("Defaults:"):
            defaults = _fields(line[len("Defaults:"):])
            cur = None
        elif line.startswith("## "):
            cur = None
            if line.startswith("## Q:"):
                cur = {"q": line[len("## Q:"):].strip(), "also": [], "a": "", "more": [], "source": "", "file": rel, **defaults}
                out.append(cur)
        elif cur is None:
            continue
        elif line.startswith("Also asked:"):
            cur["also"] = [v.strip() for v in line[len("Also asked:"):].split(",") if v.strip()]
        elif line.startswith("**A:**"):
            cur["a"] = line[len("**A:**"):].strip()
        elif line.startswith("More:"):
            cur["more"] = [v.strip() for v in line[len("More:"):].split(" | ") if v.strip()]
        elif line.startswith("Meta:"):
            cur.update(_fields(line[len("Meta:"):]))
        elif line.startswith("Source:"):
            cur["source"] = line[len("Source:"):].strip()
    return [_shape(e) for e in out if e["a"]]


def _shape(e: dict) -> dict:
    lst = lambda k: [x.strip() for x in (e.get(k) or "").split(",") if x.strip()]
    slug = re.sub(r"[^a-z0-9]+", "-", e["q"].lower()).strip("-")
    return {"id": slug, "q": e["q"], "also": e["also"], "a": e["a"], "more": e["more"], "title": e.get("title") or "",
            "kind": e.get("kind") or "", "date": e.get("date") or "", "intent": lst("intent"), "about": lst("about"),
            **({"role": e["role"]} if e.get("role") else {}), "source": e["source"], "file": e["file"]}


def load(repo: str = REPO) -> list:
    """Every entry of every page, with its internal evidence ("source", "file")."""
    out = []
    for p in sorted(glob.glob(os.path.join(repo, "docs", "faq", "*.md"))):
        if os.path.basename(p) != "README.md":
            out += parse(p, "docs/faq/" + os.path.basename(p))
    return out


# What must never stand in an answer or a source name: a path, a command, an address, a key word of the code.
LEAK = re.compile(r"`|\\|(?:\b(?:docs|tools|backend|frontend|firmware|reports|scripts)/)|\b[\w-]+\.(?:py|md|tsx?|ino|json|ya?ml|bat|ps1|h)\b"
                  r"|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:docker|pip|npm|curl|git|py) [a-z-]+ |\bLAB_\d|\b[A-Z]{3,}_[A-Z0-9_]+\b|https?://")


def problems(entries: list, repo: str = REPO) -> list:
    """What is wrong with the entries, in words. Empty = fine."""
    bad, seen = [], {}
    for e in entries:
        w = f"{e['file']}: {e['q']}"
        if e["id"] in seen:
            bad.append(f"{w}: the same question stands twice ({seen[e['id']]})")
        seen[e["id"]] = e["file"]
        if e["kind"] not in KINDS:
            bad.append(f"{w}: unknown kind {e['kind']!r}")
        if e.get("role") not in (None, "staff"):
            bad.append(f"{w}: unknown role {e['role']!r}")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", e["date"]):
            bad.append(f"{w}: no date")
        if not e["title"] or LEAK.search(e["title"]):
            bad.append(f"{w}: no plain source name")
        if not e["intent"] or set(e["intent"]) - INTENTS:
            bad.append(f"{w}: unknown intent {sorted(set(e['intent']) - INTENTS)}")
        for part in (e["a"], *e["more"]):
            if LEAK.search(part):
                bad.append(f"{w}: the answer shows an internal name: {LEAK.search(part).group(0)!r}")
        if len(e["a"].split()) > 70:
            bad.append(f"{w}: {len(e['a'].split())} words, 70 at most")
        paths = re.findall(r"`([^`]+)`", e["source"])
        if not paths:
            bad.append(f"{w}: no evidence named")
        for p in paths:
            if not os.path.exists(os.path.join(repo, p)):
                bad.append(f"{w}: evidence not found: {p}")
    return bad


def build(repo: str = REPO) -> str:
    entries = load(repo)
    bad = problems(entries, repo)
    if bad:
        raise SystemExit("Not built:\n  " + "\n  ".join(bad))
    public = [{k: v for k, v in e.items() if k not in ("source", "file")} for e in entries]
    return json.dumps({"about": "Built from docs/faq by tools/knowledge/build_pack.py - do not edit here",
                       "entries": public}, ensure_ascii=False, indent=1) + "\n"


def document_words(repo: str = REPO) -> list:
    """Plain words of five letters or more that stand at least twice in the tracked documents (no code, paths, links)."""
    n: Counter = Counter()
    for f in subprocess.run(["git", "ls-files", "-z", "*.md"], cwd=repo, capture_output=True, check=True).stdout.decode("utf-8").split("\0"):
        path = os.path.join(repo, f)
        if f and os.path.isfile(path):
            t = re.sub(r"```.*?```", " ", open(path, encoding="utf-8", errors="replace").read(), flags=re.S)
            n.update(re.findall(r"(?<![\w-])[a-z]{5,18}(?![\w-])", re.sub(r"`[^`]*`|https?://\S+|[\w./\\-]+\.\w{2,4}\b", " ", t)))
    return sorted(w for w, c in n.items() if c >= 2)


def main() -> int:
    if "--words" in sys.argv:
        ws = document_words()
        with open(WORDS, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(ws) + "\n")
        print(f"{len(ws)} words -> {os.path.relpath(WORDS, REPO)}")
        return 0
    text = build()
    old = open(OUT, encoding="utf-8").read() if os.path.isfile(OUT) else ""
    if "--check" in sys.argv:
        print("up to date" if old == text else "NOT up to date: run py tools/knowledge/build_pack.py")
        return 0 if old == text else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{len(json.loads(text)['entries'])} answers -> {os.path.relpath(OUT, REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
