"""
Names for people (29 Dec 2026): what a source is called, what sort of proof it is, and what must not leave this laptop.

The owner: "for sources it should be simple word for the file not real files from our repo". The portal gets the title,
the kind and the date of a source. The path stays here (the command line of agent.py still shows it to the developer).
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from datetime import datetime
from typing import Optional

# First match wins. (pattern on the path, title). A title says what the document is about, never who approved it.
TITLES = [(re.compile(p), t) for p, t in [
    (r"^docs/faq/", "Checked answers"),
    (r"^docs/(ACCESS_FLOW|DOOR_SYSTEM)|^docs/hardware/(door-access|DOOR_)|SmartLab_Master|^docs/hardware/master-node", "Door authentication guide"),
    (r"^docs/software/authentication|routes/auth\.py", "Sign-in guide"),
    (r"^docs/hardware/consumables-node|SmartLab_Consumable|services/inventory\.py|routes/inventory\.py", "Consumables bin guide"),
    (r"^docs/hardware/reusables-node|SmartLab_Reusable|routes/reusable\.py", "Reusable bin guide"),
    (r"^docs/hardware/environment-node|SmartLab_Environment", "Environment node guide"),
    (r"^docs/hardware/NODE_LCD", "Node displays and units"),
    (r"^docs/hardware/(BILL_OF|power|wiring|hardware-validation)|^docs/hardware/", "Hardware guide"),
    (r"^docs/OFFLINE_TEST", "Offline test report"),
    (r"^docs/reports/MEASUREMENTS", "Measurement report of 21 November"),
    (r"^reports/final-giu-lab-evidence|LAB_TEST_2026-11-24", "Laboratory test of 24 November"),
    (r"^docs/testing/", "Software test results"),
    (r"^docs/(LAB_TEST|LAB_DAY|MONDAY_LAB|LAB_READINESS|LAB_GO|BRINGUP|MORNING_REPORT)", "Laboratory test diary"),
    (r"^docs/camera-identity/|REID_GPU|SECURITYCAM_ENGINE", "Camera identity test"),
    (r"^docs/CV_BENCHMARK|^docs/computer-vision/yolo|security_vision/models", "Camera model test"),
    (r"^docs/computer-vision/|tools/security_vision/|routes/security\.py", "Camera guide"),
    (r"^docs/(augmented-reality/|SCAN_THE_LAB)|routes/scan\.py", "Phone scan guide"),
    (r"^docs/(digital-twin/|FANUC_LIVE_TWIN)", "Digital twin guide"),
    (r"^docs/(ROBOTS|ROBOT_CONTROL|ROBOTICS_LAB)|robot_monitor/|ur5e_collector|SmartLab_Robot_Stop|routes/robots?\.py", "Robot monitoring guide"),
    (r"^docs/(LOCAL_MODEL|LOCAL_AI)|benchmarks/LOCAL_MODEL", "Language model test"),
    (r"^docs/(ai/|AI_ASSISTANT|knowledge)|tools/knowledge/|services/(ai|agent)", "Assistant guide"),
    (r"^automation/n8n/json/|^docs/(automation/|AUTOMATION|N8N_)|^automation/", "Automation guide"),
    (r"^docs/(SECURITY|hardware/DEVICE_KEY)", "Security notes"),
    (r"^docs/(DATABASE|software/database)|app/models/", "Database description"),
    (r"^docs/deployment/|NETWORK_CONFIGURATION|tools/relay/|lan_presence", "Network guide"),
    (r"^docs/(ARCHITECTURE|architecture/|SYSTEM_OVERVIEW|project/)|^README\.md$|docker-compose", "Laboratory architecture"),
    (r"PC_DEPLOYMENT|tools/pc_agent/", "Lab PC guide"),
    (r"^docs/(SMART_LAB_TROUBLESHOOTING|MAINTENANCE|OPERATIONS)", "Troubleshooting guide"),
    (r"^docs/(PORTAL_GUIDE|How_To_Run|DEMO|SMART_LAB_FINAL_LAUNCH)|^docs/software/frontend", "Portal guide"),
    (r"^docs/software/", "Portal software guide"),
    (r"^docs/(LATENCY|perf/|SMART_LAB_RESOURCE)|^docs/reports/speed", "Speed measurements"),
    (r"KNOWN_ISSUES", "List of known problems"),
    (r"^docs/(PLAN_|BACKLOG|VISUAL_AI_PLAN)|NEXT_PHASE", "Project plan"),
    (r"^docs/(PROGRESS|STATUS|HANDOFF|AUDIT|FINAL_IMPL|INCIDENT|AGENT_SPEED|SMART_LAB_COMPLETE)|^docs/(reports|reviews|release|defense|thesis)/", "Project diary"),
    (r"^tools/voice/", "Voice guide"),
    (r"^docs/VISUAL_FOUNDATION|^docs/(images|media)/", "Design guide"),
    (r"^firmware/face_server|routes/enrollment", "Face check guide"),
    (r"^firmware/", "Device program"),
    (r"routes/bookings?\.py|services/booking", "Booking rules"),
    (r"^backend/|^frontend/", "Portal program"),
    (r"^tools/opcua", "Factory data link guide"),
    (r"^tools/", "Laboratory tools"),
    (r"^docs/", "Project document"),
]]

HISTORY = re.compile(r"_?20\d\d-?\d\d-?\d\d|BRINGUP_LOG|HANDOFF|PROGRESS_CHECKPOINT|^docs/(reviews|release|defense|thesis)/")
TEST = re.compile(r"^docs/(benchmarks|testing|perf|reports)/|^docs/(LATENCY|OFFLINE_TEST|LAB_TEST|CV_BENCHMARK|LOCAL_AI)|^reports/|EVALUATION")
PLAN = re.compile(r"PLAN|BACKLOG|NEXT_PHASE|OPTIMIZATION_AND_REMAINING")
CONFIG = re.compile(r"config\.(py|h)$|docker-compose|launch\.bat|n8n/json/")


def title(source: str, heading: str = "") -> str:
    if source.startswith("git "):
        return "Change history of the project"
    s = source.split("#")[0].strip()
    return next((t for rx, t in TITLES if rx.search(s)), "Project document")


def kind(source: str, stored: str = "") -> str:
    """The sort of proof: what the portal does now, what was tested, what was only planned ..."""
    if stored == "git-commit":
        return "HISTORICAL"
    if CONFIG.search(source):
        return "CURRENT_CONFIG"
    if stored in ("source-code", "test-code", "n8n-workflow") or re.search(r"\.(py|tsx?|ino|h)$", source):
        return "CURRENT_CODE"
    if TEST.search(source):
        return "TESTED"
    if PLAN.search(source):
        return "PROPOSAL"
    return "HISTORICAL" if HISTORY.search(source) else "DOCUMENTED"


_DAY = re.compile(r"(20\d\d)-?(\d\d)-?(\d\d)")


_changed: dict = {}


def _git_days(repo: str) -> dict:
    """{file: day of its last commit}. A checkout or a merge renews the time stamps of files, so those say nothing about
    the age of a text. One git call (about a second), kept until the next commit; looked at once in five minutes, because
    starting git takes 0.2 s here and a question needs five dates."""
    if _changed.get("repo") == repo and time.monotonic() - _changed["looked"] < 300:
        return _changed.get("days") or {}
    _changed.update(repo=repo, looked=time.monotonic())
    try:
        run = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, encoding="utf-8", errors="replace",  # noqa: E731
                                        timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        head = run("rev-parse", "HEAD").strip()
        if _changed.get("head") != (repo, head):
            days, day = {}, None
            for line in run("log", "--format=@%cs", "--name-only").splitlines():
                if line.startswith("@"):
                    day = line[1:]
                elif line:
                    days.setdefault(line, day)
            _changed.update(head=(repo, head), days=days)
        return _changed["days"]
    except (OSError, subprocess.SubprocessError, KeyError):
        return {}


def date(repo: str, source: str, heading: str = "") -> Optional[str]:
    """The day in the name of a dated report, else the day of the file's last change."""
    for text in (source, heading if source.startswith("git ") else ""):
        m = _DAY.search(text)
        if m and "01" <= m.group(2) <= "12" and "01" <= m.group(3) <= "31":
            return "-".join(m.groups())
    name = source.split("#")[0].replace("\\", "/")
    if name in (days := _git_days(repo)):
        return days[name]
    try:
        p = os.path.join(repo, name)
        return datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d") if os.path.isfile(p) else None
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------ the text ---
_HIDE = [(re.compile(p, f), r) for p, f, r in [
    (r"\b(?:10|127|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2,3}(?::\d+)?\b", 0, "a lab address"),
    (r"\b(?:[0-9A-F]{2}[:\- ]){3,6}[0-9A-F]{2}\b", 0, "a hidden number"),                       # card numbers, network cards
    (r"[\w.+-]+@[\w-]+\.[\w.]+", 0, "a hidden e-mail address"),
    (r"(?:rtsp|https?)://\S+", re.I, "a link"),
    (r"\[REDACTED:[^\]]*\]", 0, "hidden"),
]]
_MD = [(re.compile(p, f), r) for p, f, r in [
    (r"```.*?(?:```|\Z)", re.S, " "), (r"!\[[^\]]*\]\([^)]*\)", 0, " "), (r"\[([^\]]+)\]\([^)]*\)", 0, r"\1"),
    (r"^\s*\|?[\s:|-]{6,}\|?\s*$", re.M, " "), (r"\s*\|\s*", 0, " ; "), (r"[*_]{2,}|(?<!\w)[*_]|[*_](?!\w)|`", 0, ""), (r"^#{1,6}\s*", re.M, ""),
    (r"^\s*[-•]\s+", re.M, ""), (r"\s*\n+\s*", 0, " "), (r"(?:\s*;\s*){2,}", 0, " ; "), (r"\s{2,}", 0, " "),
]]


def plain(text: str) -> str:
    """A passage without addresses, card numbers, links and Markdown."""
    for rx, r in [*_HIDE, *_MD]:
        text = rx.sub(r, text)
    return text.strip(" ;")


# What a person can read in program text: the explanations, and the settings as words. The rest of the code helps nobody.
_DOC = re.compile(r'("""|\'\'\')(.*?)(?:\1|\Z)|/\*(.*?)(?:\*/|\Z)', re.S)
_SET = re.compile(r"^\s*(?:#define\s+|(?:static |const |constexpr |unsigned |long |int |float |double |uint\d+_t )*)([A-Z][A-Z0-9_]{3,})\s*(?::\s*[\w\[\]., ]+)?\s*(?:=|\s)\s*(\"[^\"]{1,60}\"|-?\d[\w.]*)\s*;?\s*(?:(?:#|//)\s*(.*))?$")
_REM = re.compile(r"(?:^|\s)(?:#|//)\s?(.*)$")


def prose(text: str) -> str:
    """The comments, the descriptions and the settings of a piece of program text: 'DEVICE_STALE_SECONDS = 90' -> 'device stale seconds: 90.'"""
    out = [(m.start(), (m.group(2) or m.group(3) or "").strip()) for m in _DOC.finditer(text)]
    left = _DOC.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    at, run = 0, []

    def close():
        if run:
            out.append((run[0][0], " ".join(x for _, x in run)))
            run.clear()
    for line in left.split("\n"):
        if m := _SET.match(line):
            close()
            out.append((at, f"{m.group(1).replace('_', ' ').lower()}: {m.group(2).strip(chr(34))}." + (f" {m.group(3)}" if m.group(3) else "")))
        elif (m := _REM.search(line)) and re.search(r"[A-Za-z]{3}", m.group(1)):
            run.append((at, re.sub(r"[-=#*]{3,}", " ", m.group(1)).strip()))
        else:
            close()
        at += len(line) + 1
    close()
    return "\n".join(x for _, x in sorted(out) if re.search(r"[A-Za-z]{3}.*[A-Za-z]{3}", x))
