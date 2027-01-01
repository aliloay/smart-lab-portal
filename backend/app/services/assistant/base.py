"""One piece of an answer, and how times and numbers are written in it."""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from app.core.config import settings

# routes (the internal contract, see router.py)
LIVE, PROJECT = "LIVE_ONLY", "PROJECT_ONLY"
LIVE_FIRST, PROJECT_FIRST = "HYBRID_LIVE_THEN_PROJECT", "HYBRID_PROJECT_THEN_LIVE"
SCENE, CLARIFY, CANNOT = "AR_SCENE_QUERY", "CLARIFY", "CANNOT_CONFIRM"

# Is the person who asks lab staff? Set at the start of every question (engine.think); unset means no, so a forgotten
# call shows less, never more.
STAFF: ContextVar[bool] = ContextVar("assistant_staff", default=False)

HIGH, MEDIUM, LOW = "high", "medium", "low"
_RANK = {HIGH: 2, MEDIUM: 1, LOW: 0}


@dataclass
class Part:
    """An answer to one question. `text` answers it in one to three sentences, `details` are extra lines."""
    text: str
    intent: str
    domain: str = "live"                       # live | project | none (refusal, small talk, question back)
    details: list = field(default_factory=list)
    sources: list = field(default_factory=list)    # {"title", "kind", "date"} - titles for people, never a path
    state: str = "current"                     # current | stale | historical | unknown
    as_of: Optional[datetime] = None
    confidence: str = HIGH
    limits: list = field(default_factory=list)
    route: Optional[str] = None                # CLARIFY / CANNOT_CONFIRM when this part decides it
    link: Optional[dict] = None
    charts: Optional[list] = None
    actions: Optional[list] = None
    followup: Optional[str] = None
    offers: list = field(default_factory=list)       # "Did you mean ...": up to three questions that have an answer
    subject: Optional[str] = None              # entity id, for the next question ("is it online?")
    model: Optional[str] = None                # set when a language model wrote the text
    tag: Optional[str] = None                  # diagnostics only (which rule answered), never shown


def lower(a: str, b: str) -> str:
    """The lower of two certainties."""
    return a if _RANK.get(a, 0) <= _RANK.get(b, 0) else b


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def tz() -> ZoneInfo:
    try:
        return ZoneInfo(settings.LOCAL_TIMEZONE)
    except Exception:  # noqa: BLE001 - a missing or wrong name must not stop an answer
        return ZoneInfo("Africa/Cairo")


def local(dt: datetime) -> datetime:
    return utc(dt).astimezone(tz())


def hm(dt: datetime) -> str:
    return f"{local(dt):%H:%M}"


def day(dt: datetime, now: datetime) -> str:
    """today / yesterday / tomorrow / Tuesday 24 November (with the year when it is another one)"""
    d, n = local(dt).date(), local(now).date()
    gap = (d - n).days
    if gap in (0, -1, 1):
        return {0: "today", -1: "yesterday", 1: "tomorrow"}[gap]
    return f"{d:%A} {d.day} {d:%B}" + (f" {d.year}" if d.year != n.year else "")


def on(dt: datetime, now: datetime) -> str:
    """'today', 'tomorrow', 'on Tuesday 24 November'"""
    d = day(dt, now)
    return d if d in ("today", "yesterday", "tomorrow") else "on " + d


def at(dt: datetime, now: datetime) -> str:
    """'today at 20:34', 'on Tuesday 24 November at 20:05'"""
    return f"{on(dt, now)} at {hm(dt)}"


def plural(n, word: str, many: Optional[str] = None) -> str:
    return f"{n} {word if n == 1 else many or word + 's'}"


def ago(dt: Optional[datetime], now: datetime) -> str:
    if dt is None:
        return "never"
    s = max(0, (utc(now) - utc(dt)).total_seconds())
    if s < 10:
        return "just now"
    if s < 90:
        return f"{int(round(s))} seconds ago"
    if s < 90 * 60:
        return f"{plural(int(round(s / 60)), 'minute')} ago"
    if s < 36 * 3600:
        return f"{plural(int(round(s / 3600)), 'hour')} ago"
    return f"{plural(int(round(s / 86400)), 'day')} ago"


def num(v: float, digits: int = 1) -> str:
    """24.6 / 48 / 0.5225 without zeros at the end"""
    s = f"{v:.{digits}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def grams(v: float) -> str:
    """The weight of one piece needs four places, a container two."""
    return num(v, 4 if abs(v) < 10 else 2) + " g"


def join(names: list, last: str = "and") -> str:
    names = [str(n) for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {last} " + names[-1] if names else ""


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]
