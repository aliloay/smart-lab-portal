"""
What is asked, about what, and which source can answer it (29 Dec 2026). Rules only, no language model.

    clauses(question)          "Where is the FANUC and is it online?" -> two questions
    resolve(question, ...)     "Is it online?" after "Where is the UR5e?" -> "Is the UR5e online?"
    Ask                        one question with its things, people, lab and kind of question
    live(ctx, ask)             the answer from the records, or None when it is not a question about the present

The records answer "where / who / how many / is it online / what is the temperature"; the checked answers of the project
answer "how / why / what happens / what does it mean". A question can need both. A live rule only fires when the question
has no other content word left: "Where is the UR5e?" is about its place, "Where is the emergency stop of the UR5e?" is not.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Asset, Lab, User
from app.services.assistant import base, entities, live as L, pack, people as P
from app.services.assistant.base import CANNOT, Part
from app.services.assistant.entities import Thing
from app.services.assistant.matching import _STOP, kind, normalise, words

EXPLAIN = {"how", "why", "happens", "howoften", "howfast", "howgood", "howlong"}
NOW = re.compile(r"\b(?:now|currently|current|today|at the moment|at this moment|this (?:minute|moment)|live|latest|still)\b")
_COND = re.compile(r"(?<=\s)when\b|\b(?:if|while|without|after(?! tomorrow\b)|before(?! yesterday\b)|during|whenever|unless|in case)\b")    # "When ...?" itself is a question


@dataclass
class Ctx:
    """Everything one question may need. Lives for one request."""
    db: Session
    user: User
    now: datetime
    mode: str = "lab"                              # lab | project | scan
    history: list = field(default_factory=list)
    target: Optional[Thing] = None                 # the phone scan: what is in view
    voice: bool = False

    @property
    def staff(self) -> bool:
        return P.is_staff(self.user)

    @property
    def only(self):
        """Whose name may be looked up: None = everybody's (lab staff), else only the own account. A registered person and an invented
        name then take the same way through the program, so no answer tells a student who is registered."""
        return None if self.staff else self.user.id


@dataclass
class Ask:
    text: str                                      # as asked, small words resolved
    n: str                                         # normalised
    kind: str
    things: list
    who: list
    lab: Optional[Lab]
    labs: list
    assets: list
    compared: Optional[tuple] = None               # the comparison by meaning, kept for the next step (meaning.py)

    @property
    def thing(self) -> Optional[Thing]:
        return self.things[0] if self.things else None

    @property
    def now_word(self) -> bool:
        return bool(NOW.search(self.n))


# --------------------------------------------------------------------------------------------- vocabulary ---
_EXTRA = """rings ringing alarm siren bell smell smells burns burnt injured bleeding ambulance arduino screenshot hacked hacker copied copies stolen steals whatsapp
temperature humidity resistor resistors screw screws online offline available inside booking bookings booked calibration
calibrate calibrated oscilloscope printer battery breadboard borrowed laboratory equipment currently broken repaired maintenance recently
entered yesterday today tomorrow somebody anybody everybody measured measure sensor sensors environment consumables reusable fingerprint
detected smoke flame motion moving firmware address version stock remaining quantity inventory reorder container percent degrees current
present working running connected reachable responding reporting location located position building entrance window engineer
compare compares comparison usage trend trends summary statistics capacity average highest lowest minimum maximum busiest popular unusual strange
anomaly anomalies priority priorities urgent attention booked reserved vacant finished cancelled started stopped weekly monthly daily tonight
monday tuesday wednesday thursday friday saturday sunday morning afternoon evening""".split()


@lru_cache(maxsize=1)
def _vocab() -> tuple:
    vs = set(_EXTRA)
    for e in pack.matcher().entries:
        for t in (e["q"], *e.get("also", []), e["a"]):
            vs |= {w for w in re.findall(r"[a-z]{4,}", t.lower())}
    for e in entities.catalogue().values():
        vs |= {w for w in re.findall(r"[a-z]{4,}", (e["name"] + " " + e["what"]).lower())}
    return frozenset(vs), sorted(vs)


def known(w: str) -> bool:
    """A word the lab's own texts use (so it is not taken for a person's name)."""
    w = w.lower()
    return w not in P.GIVEN and (w in _vocab()[0] or w in _STOP or (w.endswith("s") and w[:-1] in _vocab()[0]))      # "the camera shows Sara" is in a text


_SHORTS = [(re.compile(p, re.I), r) for p, r in [
    (r"\brn\b", "right now"), (r"\b(?:tmrw|tmr|tmw|2moro|tomm?orr?ow)\b", "tomorrow"), (r"\b(?:pls|plz)\b", "please"), (r"\bu\b", "you"),
    (r"\bur\b(?!\s*-?\d)", "your"), (r"\br (?=you\b|we\b|they\b|the\b|there\b)", "are "), (r"\b(?:cuz|coz)\b", "because"), (r"\bwanna\b", "want to"),
    (r"\bgonna\b", "going to"), (r"\bgotta\b", "have to"), (r"\b(?:gimme)\b", "give me"), (r"\bprogramme(s?)\b", r"program\1"), (r"\bwether\b|(?<=\bthe )whether\b", "weather"), (r"\blemme\b", "let me"), (r"\babt\b", "about"), (r"\bsend me\b", "show me"),
    (r"\b(is|are|was|were|do|does|did|has|have|had|could|would|should)nt\b", r"\1 not"), (r"\bcant\b", "can not"), (r"\bwont\b", "will not"),
    (r"\bwhos\b", "who is"), (r"\bwhats\b", "what is"), (r"\bwheres\b", "where is"), (r"\bhows\b", "how is"),
    # letters typed in the wrong order: spell() leaves words this short alone
    (r"\b(?:teh|hte)\b", "the"), (r"\b(?:cna|acn)\b", "can"), (r"\b(?:adn|nad)\b", "and"), (r"\byuo\b", "you"), (r"\btaht\b", "that"), (r"\bthier\b", "their"), (r"\b(?:tehre|theer|ther)\b", "there"),
    (r"\bhwo(?= (?:is|are|was|were) (?:in|inside|here|there|at|on)\b)", "who"), (r"\bhwo\b", "how"), (r"\b(?:waht|whta|wath)\b", "what"), (r"\b(?:wehre|whree|wher)\b", "where"),
    (r"\b(?:wehn|whne)\b", "when"), (r"\b(?:wich|whcih|whihc)\b", "which"), (r"\bdose(?= (?:the|it|this|that|a|an)\b)", "does"), (r"\b(?:opne|oepn)\b", "open"), (r"\b(?:doro|dorr)\b", "door"),
    (r"\b(?:becuase|becasue)\b", "because"), (r"\b(?:abuot|aobut)\b", "about"), (r"\bshoudl\b", "should"), (r"\bcoudl\b", "could"), (r"\bwoudl\b", "would"),
]]


def plain(question: str) -> str:
    """Chat shorthand in full words: "whos in the lab rn" -> "who is in the lab right now"."""
    for rx, r in _SHORTS:
        question = rx.sub(r, question)
    return question


_OPPOSITE = re.compile(r"^(?:un|in|dis|non|mis|re)")          # "unsolved" is not a misspelt "solved"


@lru_cache(maxsize=1)
def _swapped() -> dict:
    """{"onlien": "online", "sensro": "sensor"}: every lab word with two neighbouring letters the wrong way round, when only one word fits"""
    out: dict = {}
    for w in _vocab()[1]:
        if len(w) >= 5:
            for i in range(1, len(w) - 1):
                x = w[:i] + w[i + 1] + w[i] + w[i + 2:]
                if x != w:
                    out[x] = w if out.get(x, w) == w else None
    return out


def spell(question: str, names: set) -> str:
    """Typing mistakes in lab words ("tempreture", "resisters"). Names and short words are left alone."""
    vs, rows = _vocab()

    def fix(m):
        w = m.group(0)
        low = w.lower()
        if len(low) < 5 or low in vs or low in names or low in P.GIVEN or known(low) or low in pack.real_words() or low in pack.english() or (w[:1].isupper() and m.start() > 0):
            return w                                          # "erase", "trapped", "weather" are right, whatever word of the lab is close
        if (one := _swapped().get(low)) is not None:
            return one
        hit = difflib.get_close_matches(low, rows, n=1, cutoff=0.84)
        if hit and len(hit[0]) < len(low) and re.search(r"(?i)\bwho(?:'s| is| was)\s+$", question[:m.start()]):
            return w                                          # "who is messi" is a name, no misspelt "mess"
        return w if not hit or _OPPOSITE.sub("", low) == hit[0] else hit[0]
    return re.sub(r"[A-Za-z]{5,}", fix, question)


# ------------------------------------------------------------------------------------------------ clauses ---
_QW = (r"(?:how|what(?:'?s)?|why|when|where(?:'?s)?|who(?:'?s)?|whom|whose|which|is|are|was|were|am|can|could|does|do|did|has|have|had|will|would|"
       r"should|may|tell me|show me|explain|describe|give me|list|compare)")
_CUT = re.compile(rf"\s*[?!;]+\s*|(?<!\bdr)(?<!\beng)(?<!\bprof)(?<!\bmr)(?<!\bmrs)(?<!\bms)(?<!\bno)\s*\.\s+(?=[A-Z\"“])|\s*,?\s+(?:and|but|or|so|then|also|and also|and then)\s+(?={_QW}\b)|\s*,\s*(?={_QW}\b)"
                  rf"|\s*,?\s+and\s+(?:please\s+)?(?={_QW}\b)", re.I)
_IS_Q = re.compile(rf"^\s*(?:please\s+|and\s+|so\s+|but\s+|also\s+|ok\s+|hey\s+|hi\s+)*{_QW}\b", re.I)
# "If someone has booked, are they in the lab?" is one question; "The laptop lost its connection, what now?" too
_IF = re.compile(r"^\s*(?:and |but |so )?(?:if|once|unless|while|after|before|as soon as|when(?! (?:is|are|was|were|did|does|do|will|can|should|has|have|must|may)\b))\b", re.I)
_SHORT = re.compile(r"^\s*(?:(?:and |so )?(?:what now|what next|now what|what (?:do|should|can|must) (?:i|we) do(?: now| then| next| first| right now| about it)?|what to do(?: now| next| first)?|what then|what happens(?: then| now)?|what does (?:it|this|that) mean|"
                    r"why(?: is that)?|how come|is (?:that|this|it) (?:ok|okay|normal|bad|dangerous|a problem)|how (?:do|can) (?:i|we) (?:fix|solve) (?:it|this|that)))\s*[?.!]*$", re.I)
_DOCS_SAY = re.compile(r"\bwhat (?:does|do|did) the (?:project )?(?:documentation|documents?|docs|thesis|paper|article|project|reports?|manual|faq)s? (?:say|tell|write|mention)s? about\b", re.I)


_WHOLE = re.compile(r"(?i)^\s*(?:please |can you |could you )?(?:compare|comparison)\b|^\s*(?:which|what) labs?\b.*\band\b.*\bcapacit")
# "Which PC keeps going offline, and how often?": the second half has no meaning of its own
# "In what order should we fix the open problems? Give the top 3 with the reason.": a wish about the same answer
_AND_OFTEN = re.compile(r"(?i)^\s*(?:and |so )?how (?:often|frequently|many times)(?: (?:does|did|do) (?:it|this|that|they) happen)?\s*[?.!]*$"
                        r"|^\s*(?:please )?(?:give|list|show|name|tell)(?: me| us)? (?:only |just )?(?:the )?(?:top|first|\d+|two|three|five) ?(?:\d+|two|three|five)?(?: of them| ones?)?(?: with (?:the |a |your )?(?:reasons?|numbers?))?\s*[?.!]*$")


_LIST_THEN_WHO = re.compile(r"(?i)^\s*(?:(?:any|are there(?: any)?|what are the|which)\s+)?(?P<x>(?:(?:all|the|open|current|new|unresolved|active)\s+)*(?:faults?|issues?|problems?|tickets?|repairs?|defects?))(?: (?:are )?(?:there|open|now))*\s*[?,;]?\s*"
                            r"(?:and\s+)?who (?:works?|is working|fix(?:es)?|is fixing|repairs?|is repairing|looks? after|is responsible|takes? care|is assigned|handles?|is handling)\b(?: (?:on|for|of|to|after))? ?(?:them|it|these|those|this|that|each)?\s*[?.!]*$")


def clauses(question: str) -> tuple[list[str], list[str]]:
    """(questions, statements). A statement ("The UR5e is offline.") is only context for the question after it."""
    q = _DOCS_SAY.sub("explain", re.sub(r"\s+", " ", question).strip())      # one space each: _CUT is slow on a long row of them
    if m := _LIST_THEN_WHO.match(q):                             # "Open faults? And who works on them?"
        return [f"Who works on the {m['x'].strip()}?"], []
    if _WHOLE.match(q):                                          # "Compare A and B, which one needs attention first and why?"
        return [q], []
    ps = [x.strip(" ,.") for x in _CUT.split(q) if x and x.strip(" ,.")]
    out: list[str] = []
    for x in ps:
        # "How do I know if it works and is safe": a second verb of the same question, not a new one
        if out and (_AND_OFTEN.match(x) or (_IF.match(out[-1]) and not _SHORT.match(out[-1])) or (_SHORT.match(x) and not _IS_Q.match(out[-1]))):
            out[-1] = f"{out[-1]}, {x}"
        elif out and not _IS_Q.match(x):
            out.append(x)
        elif out and re.match(r"^(?:is|are|was|were|has|have|can|does|do|did)\s+\w+$", x, re.I) and not re.search(r"\b(?:it|that|they|he|she|this)\b", x, re.I):
            out[-1] += " and " + x
        else:
            out.append(x)
    asks = lambda x: bool(_IS_Q.match(x) or ("," in x and (_IF.match(x) or _SHORT.match(x.rsplit(",", 1)[1]))))  # noqa: E731
    qs, st = [x for x in out if asks(x)], [x for x in out if not asks(x)]
    return (qs, st) if qs else (out, [])


# -------------------------------------------------------------------------------------------- follow-ups ---
_PERSON_PRON = re.compile(r"\b(he|she|him|her|his|hers)\b", re.I)
_THEY = re.compile(r"\b(they|them|their|theirs)\b", re.I)
_THING_PRON = re.compile(r"\b(it|its|this one|that one|this|that)\b(?!\s+(?:lab|room|project|system|week|month|year|morning|afternoon|time|moment|person|question|answer|"
                         r"mean|means|is|was|the)\b)", re.I)
_THIS_PERSON = re.compile(r"\b(?:this|that|the same) (?:person|student|user|visitor|colleague|guy|man|woman)\b", re.I)
_THIS_X = re.compile(r"\b(?:this|that|the|our)\s+(robot(?: arm)?|arm|device|machine|computer|pc|camera|bin|box|node|board|sensor(?: box)?|item|equipment|station|thing|"
                     r"controller|program|instrument|tool|object)\b", re.I)
_BARE = re.compile(r"^\s*(?:and|but|so|ok|okay)?\s*(why(?: not| is that| so)?|how(?: so| come)?|since when|when|where|who|which one|what else|really|are you sure|is (?:that|this|it) "
                   r"(?:exact|sure|certain|correct|true|right|accurate|reliable|precise)|(?:are you (?:really )?sure|is it certain) (?:about|of) (?:that|this|it|the|your)(?: (?:number|count|value|answer|amount|result))?"
                   r"|is (?:that|this|the|your) (?:number|count|value|amount) (?:exact|sure|certain|correct|true|right|accurate|reliable|precise)"
                   r"|how (?:sure|exact|accurate|reliable)(?: is (?:that|this|it|the|your)(?: (?:number|count|value|amount))?)?)\s*[?.!]*\s*$", re.I)
_ELLIPSIS = re.compile(r"^\s*(?:and|but|or|what about|how about|and what about|and how about)\s+(?P<x>.+?)\s*[?.!]*\s*$", re.I)


@dataclass
class Before:
    """What the conversation was about: from the earlier questions, and only then from the answers."""
    question: str = ""
    thing: Optional[Thing] = None
    who: Optional[P.Who] = None
    issue: Optional[str] = None
    lab: Optional[Lab] = None
    item: Optional[str] = None                     # "screws"
    metric: Optional[str] = None                   # "humidity"
    group: Optional[str] = None                    # "the devices", after a list of them


_ISS = re.compile(r"\bISS-\d{4}-\d{3,8}\b", re.I)
_ITEM = re.compile(r"\b(screws?|resistors?|leds?|capacitors?|nuts?|bolts?|parts|pieces|consumables)\b", re.I)


def _chain(ctx: Ctx, asked: list[str]) -> str:
    """The last question in full: "is the lab free tomorrow", "and the day after", "and at 14:00" -> "is the lab free the day after tomorrow at 14:00"."""
    full = asked[0]
    for q in asked[1:]:
        m = _ELLIPSIS.match(q)
        if m and not _IS_Q.match(m.group("x")):
            full = _swap(ctx, Before(question=full), m.group("x").strip()) or q
        elif not _BARE.match(q) and not ((_WHO_HAS.match(q) or _DUE.match(q)) and _LENT_Q.search(full)) and not (_WHO_WORKS.match(q) and _BROKEN.search(full.lower())):
            full = q
    return full


_WEEK = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = re.compile(rf"(?i)\b(?:the day after tomorrow|the day before yesterday|today|tonight|tomorrow|yesterday|(?:on |next |this |last )?(?:{'|'.join(_WEEK)})|(?:this|last|next) (?:week|month))\b")
_AT = re.compile(r"(?i)\b(?:at |around |from )?(?:[01]?\d|2[0-3])(?:[:.][0-5]\d)(?:\s?[ap]m)?\b|\b(?:at |around )(?:[01]?\d|2[0-3])\b(?:\s?(?:[ap]m|o'?clock))?|\b(?:1[0-2]|[1-9])\s?(?:[ap]m|o'?clock)\b")
_NEXT_DAY = re.compile(r"(?i)^(?:the |on the )?(?:day after(?: that)?|next day|following day|day before(?: that)?|previous day)$")


def _other_time(prev: str, x: str) -> Optional[str]:
    """'and the day after?', 'and at 14:00?', 'and on Friday at 9?': the last question at another time."""
    d = _DAY.search(prev)
    if _NEXT_DAY.match(x):
        back = re.search(r"(?i)before|previous", x) is not None
        was = d.group(0).lower() if d else "today"
        row = ["the day before yesterday", "yesterday", "today", "tomorrow", "the day after tomorrow"]
        if (w := was.split()[-1]) in _WEEK:
            x = ("last " if was.startswith("last") else "on ") + _WEEK[(_WEEK.index(w) + (-1 if back else 1)) % 7]
        elif was in row and 0 <= row.index(was) + (-1 if back else 1) < len(row):
            x = row[row.index(was) + (-1 if back else 1)]
        else:
            return None
    left = re.sub(r"(?i)\b(?:on|at|for|in|the|then|morning|afternoon|evening)\b", " ", _AT.sub(" ", _DAY.sub(" ", x))).strip(" ,?.")
    new_day, new_at = _DAY.search(x), _AT.search(x)
    if left or not (new_day or new_at):
        return None
    out = prev
    if new_day:
        out = out[:d.start()] + new_day.group(0) + out[d.end():] if d else f"{out} {new_day.group(0)}"
    if new_at:
        t = _AT.search(out)
        at = new_at.group(0).strip()
        at = at if re.match(r"(?i)at |around |from ", at) else "at " + at
        out = out[:t.start()] + at + out[t.end():] if t else f"{out} {at}"
    return out


_LENT_Q = re.compile(r"(?i)\b(?:borrow(?:ed)?|checked out|on loan|lent|loans?|overdue|not (?:yet )?(?:returned|brought back))\b")
_WHO_HAS = re.compile(r"(?i)^\s*(?:and |so |but )?who (?:took|has|have|had|borrowed|got|holds|is using|checked out) (?:them|it|these|those|this|that)(?: now| all)?\s*[?.!]*$")
_WHO_WORKS = re.compile(r"(?i)^\s*(?:and |so |but )?who (?:works?|is working|fix(?:es)?|is fixing|repairs?|is repairing|looks after|is responsible|takes? care|is assigned|handles?|is handling)\b(?: (?:on|for|of|to))? ?(?:it|them|these|those|this|that|each)?\s*[?.!]*$")
_DUE = re.compile(r"(?i)^\s*(?:and |so |but )?(?:when|until when|by when|how long)\b.*\b(?:it|they|them|these|those|this|that)\b.*\b(?:back|return(?:ed)?|due|keep|kept)\b|^\s*(?:and |so |but )?(?:when (?:is|are) (?:it|they|these|those|this|that) due|until when)\b")


def before(ctx: Ctx) -> Before:
    b = Before()
    rows = [h for h in ctx.history if (h.get("content") or "").strip()]
    asked = [h["content"].strip()[:1000] for h in rows if h.get("role") == "user"]
    if asked:
        b.question = _chain(ctx, asked[-4:])
    texts = [(t, True) for t in reversed(asked[-4:])] + [(h["content"][:1500], False) for h in reversed(rows[-3:]) if h.get("role") == "assistant"]
    for t, mine in texts:
        if b.issue is None and (m := _ISS.search(t)):
            b.issue = m.group(0).upper()
        if b.item is None and (m := _ITEM.search(t)):
            b.item = m.group(1).lower()
        if b.metric is None and mine and (ms := L.metrics_asked(t.lower())):
            b.metric = ms[0]
        if b.lab is None:
            b.lab = entities.find_lab(ctx.db, t)[0]
        if b.thing is None and (mine or not b.who):
            found = entities.find(t)
            if found:
                b.thing = found[0]
            elif mine and (a := entities.find_asset(ctx.db, t)):
                b.thing = entities.of_asset(a[0])
        if b.who is None and (mine or b.thing is None):
            ws = P.find(ctx.db, t, known, ctx.only)
            if ws:
                b.who = ws[0]
    return b


def _name(t: Thing) -> str:
    return t.the[:1].lower() + t.the[1:] if t.the.startswith("The ") else t.the


def canon(a) -> Optional[str]:
    """The question with the usual names of its things: "the screw counter" -> "the consumables bin". None: nothing to change."""
    out = a.n
    for t in sorted(a.things, key=lambda t: -t.start):
        if t.asset is None and t.end > t.start and words(out[t.start:t.end]) != words(t.name):
            out = out[:t.start] + t.name + out[t.end:]
    return out if out != a.n else None


def _put(question: str, t: Thing) -> str:
    """The thing in the place of 'it' / 'its' / 'this robot'."""
    name = _name(t)
    q = _THIS_X.sub(name, question, count=1)
    if q != question:
        return q
    done = False

    def rep(m):
        nonlocal done
        w = m.group(1).lower()
        done = True
        return name + "'s" if w == "its" else name
    q = _THING_PRON.sub(rep, question, count=1)
    if done:
        q = re.sub(r"\bits\b", name + "'s", q, flags=re.I)
        return q
    return question


def resolve(ctx: Ctx, question: str, b: Optional[Before] = None) -> str:
    """The full question behind a short one."""
    q = question.strip()
    b = b if b is not None else (before(ctx) if ctx.history else Before())
    if ctx.target is not None:                                  # the phone scan: "this", "it", "here" = what is in view
        if re.match(r"(?i)^\s*(?:please )?(?:stop|halt)(?: it| this| now| immediately| please)*\s*[!.]*$", q):
            return f"Stop {_name(ctx.target)}"
        if not entities.find(q) or _THIS_X.search(q):
            q = _put(q, ctx.target)
        return q
    if not b.question:
        return q
    if (m := _BARE.match(q)):
        w = m.group(1).lower()
        if w.startswith("why") or w.startswith("how come") or w == "how so":
            if b.thing is not None and re.search(r"\b(online|offline|working|status|connected|reporting|where)\b", b.question, re.I):
                return f"Why is {_name(b.thing)} offline?"
            return re.sub(r"^\s*(?:is|are|does|do|did|was|were|can|what|where|when|who)\b", "Why", b.question, count=1, flags=re.I) if b.question else q
        if re.match(r"(?:is|how|are you|really)", w):
            return f"Is the count of the {b.item or 'parts'} exact?" if b.item else f"How reliable is the answer to: {b.question}"
        if w in ("when", "since when") and b.thing is not None:
            return f"When did {_name(b.thing)} last report?"
        return q
    if _LENT_Q.search(b.question) or (b.thing is not None and b.thing.asset is not None):
        if _DUE.match(q):                                       # "What is checked out?" - "When does it have to come back?"
            return "How long may I keep a borrowed item?"
        if _WHO_HAS.match(q) and _LENT_Q.search(b.question) and not entities.find_asset(ctx.db, b.question):
            return "What is borrowed now?"
    if _WHO_WORKS.match(q) and _BROKEN.search(b.question.lower()) and not entities.find(b.question):
        return "Who works on the open problems?"
    if (m := _ELLIPSIS.match(q)) and not _IS_Q.match(m.group("x")):
        x = m.group("x").strip()
        swapped = _swap(ctx, b, x)
        if swapped:
            return swapped
    if b.who is not None and _THIS_PERSON.search(q):
        return _THIS_PERSON.sub(b.who.label, q, count=1)
    if b.who is not None and _PERSON_PRON.search(q):
        q = re.sub(r"\b(his|her|hers)\b(?=\s+\w)", b.who.label + "'s", q, count=1, flags=re.I)
        return _PERSON_PRON.sub(b.who.label, q, count=1)
    if b.metric and re.search(r"\b(?:measured?|reads?|senses?|detects?|knows?|gets?) (?:it|that|this)\b", q, re.I):
        return re.sub(r"(?i)\b(measured?|reads?|senses?|detects?|knows?|gets?) (?:it|that|this)\b", rf"\1 the {b.metric}", q, count=1)
    if entities.find(q) or P.find(ctx.db, q, known, ctx.only):
        return q                                                # names its own subject
    if b.issue and re.search(r"\b(it|this|that)\b", q, re.I) and re.search(r"\b(reported|open|fixed|repaired|solved|resolved|severity|serious|status|who|when)\b", q, re.I):
        return re.sub(r"\b(it|this|that)\b", b.issue, q, count=1, flags=re.I)
    if b.who is not None and b.thing is None and _THEY.search(q):
        q = re.sub(r"\btheir\b", b.who.label + "'s", q, count=1, flags=re.I)
        return _THEY.sub(b.who.label, q, count=1)
    if b.item and re.search(r"\b(took|take|taken|used|left|some|any|them|they|one)\b", q, re.I) and not _ITEM.search(q):
        return re.sub(r"\b(some|any|them|they)\b", b.item if b.item.endswith("s") else b.item + "s", q, count=1, flags=re.I) if \
            re.search(r"\b(some|any|them|they)\b", q, re.I) else f"{q.rstrip('?')} ({b.item})?"
    if b.metric and re.search(r"\b(?:what|how (?:high|much)|and) (?:is|was) (?:it|the value|that)\b", q, re.I):
        return re.sub(r"\b(?:it|the value|that)\b", "the " + b.metric, q, count=1, flags=re.I)
    if b.group and _THEY.search(q):
        return _THEY.sub(b.group, q, count=1)
    if b.thing is not None:
        q2 = _put(q, b.thing)
        if q2 != q:
            return q2
        if _THEY.search(q):
            return _THEY.sub(lambda m: _name(b.thing) + ("'s" if m.group(1).lower() == "their" else ""), q, count=1)
    return q


def _swap(ctx: Ctx, b: Before, x: str) -> Optional[str]:
    """'and the humidity?', 'what about the FANUC?': the last question with x in the place of its subject."""
    prev = b.question.rstrip(" ?.!")
    if (then := _other_time(prev, x)) is not None:
        return then + "?"
    new = entities.find(x)
    if new:
        old = entities.find(prev)
        for t in old:
            for rx in [*(t.info.get("rx") or []), re.compile(rf"\b{re.escape(t.name.lower())}\b")]:
                n = normalise(prev)
                m = rx.search(n)
                if m:
                    return n[:m.start()] + new[0].name + n[m.end():]
        if L.metrics_asked(x.lower()) == [] and not old:
            return None if not re.search(r"\b(it|its)\b", prev) else _put(prev, new[0])
    ws = P.find(ctx.db, x, known, ctx.only)
    if ws:
        old = P.find(ctx.db, prev, known, ctx.only)
        if old:
            return re.sub(re.escape(old[0].label), ws[0].label, prev, count=1, flags=re.I) if re.search(re.escape(old[0].label), prev, re.I) \
                else f"Where is {ws[0].label}?"
        return f"Where is {ws[0].label}?"
    if L.metrics_asked(x.lower()) and L.metrics_asked(prev.lower()):
        return f"What is {x} now?"
    if _ITEM.search(x) and _ITEM.search(prev):
        return _ITEM.sub(x, prev, count=1)
    lab, _ = entities.find_lab(ctx.db, x)
    if lab is not None:
        return re.sub(r"(?i)\b(?:lab[_ ]?\d+|(?:[\w&]+ ){0,3}lab(?:oratory)?)\b", "the " + lab.name, prev, count=1)
    # "And without the laptop?" - the last question under another condition
    if re.match(r"(?i)^(?:without|with|if|when|during|after|at|on|in)\b", x):
        return f"{prev} {x}?"
    return None


# ------------------------------------------------------------------------------------------------ the ask ---
def read(ctx: Ctx, text: str) -> Ask:
    n = normalise(text)
    lab, several = entities.find_lab(ctx.db, text)
    things = entities.find(text) if "_" not in text else entities.by_id(ctx.db, text) or entities.find(text)
    if ctx.target is not None and not things:
        things = [ctx.target]
    who = [] if _WHO_NOT.search(n) else P.find(ctx.db, text, known, ctx.only)
    assets = entities.find_asset(ctx.db, text) if not things or any(t.id in ("reusable_bin", "consumables_bin", "lab_door", "cameras") for t in things) else []
    return Ask(text, n, kind(text), things, who, lab, several, assets)


_WHO_NOT = re.compile(r"^(?:how do|how does|how can|what does|what do|what is|what are|explain|describe|why is the|why are the|which)\b(?!.*\b(?:booking|entry|entries|visit)\b)")


_FILL = "not no many much few really exactly already ever again maybe perhaps else please sir help tell say know wonder question answer anything something everything"


def rest(a: Ask, allowed: str) -> frozenset:
    """Content words of the question that neither name its things nor belong to the rule: they mean it asks for more."""
    ws = set(words(re.sub(r"\bmost (?=recent)|\b(?:at )?most(?= likely\b)", "", a.n))) - _allow(allowed) - _allow(_FILL)
    for t in a.things:
        ws -= words(t.name) | words(a.n[t.start:t.end])
    for x in ([a.lab] if a.lab else []) + a.labs:
        ws -= words(x.name) | words(x.code)
    for w in a.who:
        ws -= words(w.label)
    for x in a.assets[:3]:
        ws -= words(x.name) | words(x.category or "")
    return frozenset(w for w in ws if not w.isdigit() and w not in _STOP)      # "shows" is as empty as "show"


@lru_cache(maxsize=64)
def _allow(text: str) -> frozenset:
    return words(text)


_W_WHERE = ("lab room robot arm stand stands located location find place position physically building floor look exactly relative windows window desk ta near "
            "kept keep see spot which exact sit sits physical corner side robotics")
_W_SENSES = " temperature humidity gas smoke flame fire motion"
_W_STATUS = ("online offline working running up down alive connected reachable reporting responding broken on off live ready status state free busy available "
             "signed used use current power powered switched send sends data physical device doing fine healthy active lab robotics disconnected report still ok "
             "robot computer pc camera node show shown appear display properly correctly normally")
_W_COUNT = "left stock have available remaining remain count number bin part piece item inside lab quantity much"


# "What does running mean for a robot?", "a device is offline, what should I do?": about the word, about the way out - not the present
_NOT_NOW = re.compile(r"\bwhat (?:does|do|did) .*\b(?:mean|stand for)\b|\bwhat is meant by\b|\bmeaning of\b|\b(?:is|are|goes|went) (?:offline|down|broken|red|missing)\b.*\bwhat (?:should|can|must|do|shall) (?:i|we) do\b"
                      r"|\bwhat (?:should|can|must|do|shall) (?:i|we) do (?:if|when)\b")


_WAY_OUT = re.compile(r"\bwhat (?:(?:should|can|must|do|shall) (?:i|we) do|now|then|next|to do)\b")
_FAILS = re.compile(r"\b(?:offline|down|dead|broken|stopped|stops|frozen|stuck)\b|\bnot (?:work\w*|respond\w*|answer\w*|report\w*|connect\w*|move|start|run\w*|react\w*|reachable|online)\b")


# --------------------------------------------------------------------------------------------- live rules ---
def live(ctx: Ctx, a: Ask) -> Optional[Part]:
    """The answer from the records, or None. Each rule states what it needs; the first that fits answers."""
    if (p := _dropping(ctx, a)) is not None:
        p.tag = "live:repairs"
        return p
    way_out = _WAY_OUT.search(a.n) is not None and _FAILS.search(a.n) is not None
    if (way_out or _NOT_NOW.search(a.n)) and not a.who:
        gone = re.search(r"\b(?:offline|down)\b", a.n) is not None
        if a.thing is not None and (gone or way_out) and not rest(a, _W_STATUS + " do should can must what when if now then next first stop stopped broken respond answer report react frozen stuck dead") \
                and entities.devices_of(ctx.db, a.thing) and (gone or pack.best(a.text, None, ctx.staff)[0] < pack.SURE):
            p = L.status(ctx.db, a.thing, ctx.now, why=True)      # "PC-09 is down. What can I do?": its state and what to check
            if not gone and p.state == "current":
                p.text = L.status(ctx.db, a.thing, ctx.now).text
                p.details, p.link = ["If it does not work as it should, report it on the Maintenance page, so that the staff can check it."], {"label": "Open Maintenance", "to": "/issues"}
            p.tag = "live:what_to_do"
            return p
        if a.things or _NOT_NOW.search(a.n):
            return None
    for rule in (_ticket, _moves, _own, _evacuate, _no_such_lab, _on_camera, _then, _person, _inside, _refused, _history, _robot_values, _real, _place, _state, _lists, _stock, _items, _room, _alerts, _repairs, _gpu, _general, _staff_only):
        p = rule(ctx, a)
        if p is not None and rule is _stock and not ctx.staff and p.domain == "live":
            p = Part("Stock numbers are shown to staff only. Please ask the lab team.", "security_and_permissions", domain="none", route=CANNOT, state="unknown")
        if p is not None:
            p.tag = p.tag or f"live:{rule.__name__[1:]}"
            return p
    return None


def _ticket(ctx: Ctx, a: Ask) -> Optional[Part]:
    m = _ISS.search(a.text)
    if not m:
        return None
    if ctx.staff or L.reported_by(ctx.db, m.group(0), ctx.user):
        return L.issue_by_ticket(ctx.db, m.group(0), ctx.now)
    return Part("I can only show you the problems that you reported yourself.", "security_and_permissions", domain="none", route=CANNOT, state="unknown")


_BACK = re.compile(r"\b(?:returned|brought back|put back|(?:gave|given) back|returns)\b")
_MOVED = re.compile(r"\b(?:borrow(?:ed)?|loans?|took|taken|take out|checked out|withdrawn|return|returned|brought back|put back|(?:gave|given) back|returns)\b")


def _moves(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'What was borrowed yesterday?', 'Who took a breadboard yesterday?': what was moved in the past, not where it is now."""
    from app.services.assistant.records import _PAST, _WHEN_WORDS, parts_taken, period
    n = a.n
    bins = {t.id for t in a.things}
    happened = "reusable_bin" in bins and re.search(r"\bwhat (?:has |have )?happened\b", n) is not None
    if not (_MOVED.search(n) or happened) or not re.search(_PAST, n) or bins - {"reusable_bin", "consumables_bin"} \
            or a.kind in ("how", "why", "happens", "howoften", "howlong", "where") and not happened or _COND.search(n) or re.search(r"\b(?:can|could|may|might|will|would|should|must|overdue|late)\b", n) \
            or rest(a, _WHEN_WORDS + " borrow borrowed loan loans took take taken checked withdrawn return returned returns brought bring gave give given put back out from anything something nothing item items thing things "
                    "equipment part parts piece pieces screw screws resistor resistors led leds consumable consumables reusable reusables bin bins lab person people student students user users who what which when list show "
                    "many anybody anyone somebody someone happened happen did has have had was were been i my me"):
        return None
    span, back = period(n, ctx.now), _BACK.search(n) is not None or re.search(r"\breturn\b", n) is not None
    mine, who = re.search(r"\b(?:i|my|me)\b", n) is not None, a.kind == "who"
    if not ctx.staff and not mine and (who or a.who):
        return P.not_allowed()
    if a.who and a.who[0].one is None:
        return None
    user = ctx.user if mine else a.who[0].one if a.who else None
    goods = not a.assets and (_ITEM.search(n) is not None or "consumables_bin" in bins)
    if goods:
        if not ctx.staff or user is not None or back or a.kind in ("when", "howmany"):
            return None
        return L.parts_by(ctx.db, span, ctx.now) if who else parts_taken(ctx.db, *span, ctx.now, False)
    p = L.loans(ctx.db, ctx.now, ctx.staff, span, back, a.assets, user, me=mine, asked_who=who)
    if happened:
        q = L.loans(ctx.db, ctx.now, ctx.staff, span, True)
        p.text, p.details = f"{p.text} {q.text}", p.details[:6]
    elif ctx.staff and user is None and not a.assets and not bins and not back and re.search(r"\b(?:took|taken|withdrawn|take)\b", n):
        q = L.parts_by(ctx.db, span, ctx.now) if who else parts_taken(ctx.db, *span, ctx.now, False)
        p.text, p.details, p.limits, p.sources = f"{p.text} {q.text.replace('taken out', 'taken from the consumables bin')}", [*p.details[:4], *q.details[:3]], q.limits, [*p.sources, *q.sources]
    return p


_MAY_I = re.compile(r"\b(?:can|may|could) i (?:go|come|get|enter|walk|be)\b.*\b(?:lab|in|inside|there)\b|\bam i allowed (?:in|inside|to (?:enter|go|come|be))\b")


_MY_FINGER = re.compile(r"\b(?:is|are|was|has|have)\b.*\bmy (?:finger|face|card)s?\b.*\b(?:registered|enrolled|added|setup|active|valid|known)\b"
                        r"|\b(?:am i|have i|did i) (?:\w+ )?(?:registered|enrolled)\b.*\b(?:finger|face|card|door)\b")


# "Why was I denied?", "Why did the door not open for me?": what happened to the asker, not "Why does a door refuse people?"
_REFUSE = r"(?:denied|refused|rejected|turned away|blocked|not let in|not allowed in|not accepted|not recogni[sz]ed)"
_MY_REFUSAL = re.compile(rf"\b(?:was|were|am|have|had|did|got|get) i (?:been |get |got )?(?:\w+ )?{_REFUSE}\b|\bi (?:was|got|have been|am) (?:\w+ )?{_REFUSE}\b"
                         r"|\bwhy (?:did|has|would|was) (?:not )?(?:the |this )?(?:\w+ )?(?:door|system|reader|controller)\b.*\b(?:me|my)\b"
                         rf"|\b(?:why|when) (?:was|were|did) my (?:\w+ )?(?:card|qr|code|finger|face)(?: code)? (?:{_REFUSE}|(?:did )?not (?:work|accepted|open)|fail(?:ed)?)\b"
                         r"|\bmy (?:\w+ )?(?:door|access|entry) (?:attempts?|refusals?|tries)\b|\bmy (?:last|latest|recent|failed) (?:door |access |entry )?attempts?\b|\bwhat went wrong\b.*\bdoor\b.*\b(?:me|my|i)\b")
_AT_DOOR = re.compile(r"^(?:and |so )*what went wrong (?:at|with) the (?:lab )?door$|^why (?:did|was) the (?:lab )?door (?:not open|closed|not unlock|locked)(?: today| yesterday)?$")


def my_refusal(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Why was I denied?' - the asker's own attempts, before the general advice; that stands below when nothing is recorded."""
    n = a.n
    if not (_MY_REFUSAL.search(n) or not ctx.staff and _AT_DOOR.search(n)) or a.who or _COND.search(n) or rest(
            a, "why when what how come deny denied refuse refused refusal reject rejected turn away block blocked let accept accepted recognise recognised recognize recognized work open unlock fail failed go went wrong show list attempt try "
               "access entry enter door lab system reader controller card qr code finger face last latest recent today yesterday week time my me i in inside get got for not did was all reason booking robotics keep"):
        return None
    p = P.my_attempts(ctx.db, ctx.user, n, ctx.now, _when(ctx, n) if _TIME.search(n) else None)
    if p.state == "unknown":                                   # nothing recorded: what usually helps
        e = pack.by_id("why-is-my-card-not-accepted-at-the-door" if re.search(r"\bcard\b", n) else "why-does-my-qr-code-not-work-at-the-door" if re.search(r"\bqr\b|\bcode\b", n) else "the-door-does-not-open-what-should-i-do")
        if e is not None:
            x = pack.part(e, kind="how")
            p.text, p.sources, p.state = f"{p.text} {x.text}", p.sources + x.sources, "current"
    p.tag = "live:own"
    return p


def _own(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if a.kind in ("yesno", "none") and _MAY_I.search(n) and a.now_word and not _COND.search(n) and not rest(a, "go come get enter walk allowed lab inside there now into room robotics current moment"):
        return P.may_enter(ctx.db, ctx.user, ctx.now, a.lab or L._robotics(ctx.db))
    if a.kind in ("how", "happens", "why", "howoften", "howlong", "who") and not re.search(r"\bhow (?:long|many|much time)\b", n):
        return None                                          # "Who sees my bookings?" is not "What are my bookings?"
    if _MY_FINGER.search(n) and not _COND.search(n) and not rest(a, "finger face card registered enrolled added setup active valid properly correctly door lab security yet already system portal known"):
        return P.my_registration(ctx.user, n, ctx.now)
    if re.search(r"\bmy (?:\w+ )?(?:booking|bookings|reservations?|slot)s?\b|\bdo i have (?:a |any )?(?:booking|slot)|\bam i booked\b|\bhave i booked\b|\bwhen (?:am i booked|am i allowed in|do i have (?:a |the |my )?(?:next )?(?:booking|slot|lab|reservation))\b", n) \
            and not re.search(r"\b(?:cancel|change|move|extend|make|book a|outside|longer|qr|share|approve|remind\w*|notif\w*|confirmation|e-?mail|message|private|public|visible|secret|who (?:can|may) see|late|earlier|early|leave|stay|automatic\w*|lost|lose|reject\w*|refus\w*|not need|any ?more|code)\b", n):
        if a.kind in ("yesno", "none") and (d := _DAY.search(n)) and not re.search(r"week|month|yesterday|last", d.group(0)):
            from app.services.assistant.records import moment
            day0 = moment(d.group(0), ctx.now)[0].astimezone(base.tz()).replace(hour=0, minute=0, second=0, microsecond=0)
            return P.mine_on(ctx.db, ctx.user, base.utc(day0), base.utc(day0 + timedelta(days=1)), base.on(day0 + timedelta(hours=12), ctx.now), ctx.now)
        return P.mine(ctx.db, ctx.user, ctx.now, several=bool(re.search(r"\b(?:bookings|reservations|all|how much time)\b", n)))
    if (re.search(r"\bmy (?:loans?|borrowed (?:items?|things?))\b", n) or re.search(r"\b(?:have|did|do) i (?:still )?(?:have (?:anything |something )?)?borrow(?:ed)?\b|\bi (?:have )?borrowed$|\b(?:have|did) i borrow(?:ed)? (?:last|recently)$", n)) and not _COND.search(n) \
            and not rest(a, "loan borrow item thing overdue late anything something still now have what which show list currently due back return last latest recently"):
        return P.my_loans(ctx.db, ctx.user, ctx.now, late=bool(re.search(r"\b(?:overdue|late|due)\b", n)) and a.kind == "yesno")
    if re.search(r"\bmy next steps?\b|\bwhat (?:is|comes) next for me\b", n) or not ctx.staff and re.search(r"\bwhat (?:should|do|must|can) i (?:have to )?do (?:next|now|first)$", n) and not a.things:
        return P.next_steps(ctx.db, ctx.user, ctx.now)
    if re.search(r"\b(?:am i|was i) (?:still )?(?:in|inside|recorded|checked)\b|\bmy (?:last|latest) (?:entry|visit)\b|\bwhen (?:was|did) i (?:last|enter)", n):
        return P.my_visit(ctx.db, ctx.user, ctx.now)
    return None


_TIME = re.compile(r"\b(?:today|yesterday|this (?:week|month|morning|afternoon)|last (?:week|month|\d+ (?:days|hours|weeks))|past \d+|on (?:mon|tues|wednes|thurs|fri|satur|sun)day|"
                   r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}(?:st|nd|rd|th)? (?:of )?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*|\d{4}-\d\d-\d\d)\b")


def _when(ctx: "Ctx", n: str) -> tuple:
    from app.services.assistant.records import period
    return period(n, ctx.now, 14)


def _range(a: Ask) -> Optional[tuple]:
    from app.services import agent_history
    try:
        r = agent_history.parse_range(a.n)
    except ValueError:
        return None
    if r is None:
        return None
    label = {"today": "today", "yesterday": "yesterday"}.get(r[2].split(" (")[0].strip().lower())
    return r[0], r[1], label or f"in the period \"{r[2]}\"" if not label else label


_EVERYBODY = re.compile(r"\b(?:every(?:one|body)|all (?:the )?(?:people|persons?|students?|users?)|each (?:person|student))\b.*\b(?:location|place|where|position|booking)s?\b"
                        r"|\bwhere (?:is|are) (?:every(?:one|body)|all (?:the )?(?:people|persons?|students?|users?))\b")


def _no_such_lab(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Is Omar in the networks lab?': there is no such lab, so the answer for another lab would be wrong."""
    if a.kind in EXPLAIN or (a.who and not ctx.staff) or (name := entities.unknown_lab(ctx.db, a.text, ctx.only)) is None:
        return None
    which = f"with the {name}" if name.startswith("number ") else f'called "{name} lab"'
    return Part(f"I don't know a lab {which}, so I can't say.", "unknown_or_ambiguous", domain="none", route=CANNOT, state="unknown",
                followup="Which labs are there?")


_FACE = re.compile(r"\b(?:unknown|unidentified|unnamed|other|strange) (?:person|people|man|woman|student|face|visitor|guy|one)\b|\b(?:person|man|woman|student|face|visitor|guy|somebody|someone|one|figure)\b.*\b(?:on|in|at|before|in front of) (?:the )?(?:picture of )?(?:the )?(?:cameras?|picture|video|live (?:view|picture))\b")


def _on_camera(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Is the unknown person on camera 1 Omar?', 'Who is the person on camera 2?'"""
    n = a.n
    if a.kind not in ("yesno", "who", "none", "what") or not re.search(r"\b(?:cameras?|picture|video|live view)\b", n) or not _FACE.search(n) or _COND.search(n) or not (a.who or a.kind == "who") or \
            re.search(r"\b(?:how many|can|could|may|allowed|last|enter\w*|yesterday)\b", n):
        return None
    return P.on_camera(ctx.db, a.who[0] if a.who else None, ctx.now) if ctx.staff else P.not_allowed()


_WAS = re.compile(r"\b(?:was|were|had|been|did)\b|\bago\b")
_THERE = "inside lab person people anyone anybody someone somebody nobody student present empty occupied room there here in at was were be been hour minute ago am pm a.m p.m o'clock midnight noon midday around about count number recorded robotics still already alone who everyone night morning full half one two three four five six seven eight nine ten eleven twelve"


def _then(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Who was in the lab at 3 am?', 'Where was Omar yesterday at 11?': the records of that time, never the people of now."""
    n = a.n
    if a.kind in EXPLAIN or a.now_word or _COND.search(n) or any(t.type != "lab" for t in a.things) or not (a.who or _IN.search(n) or re.search(r"\bwho (?:was|were|is|will be) (?:there|here|in|inside)\b|\b(?:was|is) (?:there )?(?:anyone|anybody|someone|somebody)\b", n)) \
            or re.search(r"\b(?:book\w*|reserv\w*|slot|refused|denied|rejected|enter\w*|came|come|left|leave|gone|free|available|camera)\b", n):
        return None
    from app.services.assistant import records
    from app.services.assistant.records import _WHEN_WORDS
    if rest(a, _WHEN_WORDS + " " + _THERE + (" where location" if a.who else "")):
        return None
    if _WAS.search(n):
        t = records.clock_time(a.text, ctx.now)
    else:                                                   # "Who is in the lab at 5?": a time of today that is still ahead
        t, _, timed = records.moment(n, ctx.now)
        if not timed:
            return None
    if t is None:
        return None
    if a.who:
        if not ctx.staff:
            return None                                     # the rule for people says what a student may see
        return P.not_yet(t, ctx.now) if t > ctx.now else P.there_then(ctx.db, a.who[0], t, ctx.now, a.lab, yes_no=a.kind == "yesno" and not re.search(r"\bnot\b|n't\b", n))
    if not ctx.staff and re.search(r"\bwho\b", n):
        return P.not_allowed()
    return P.not_yet(t, ctx.now) if t > ctx.now else P.inside_then(ctx.db, t, ctx.now, a.lab, names=ctx.staff)


def _person(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if not ctx.staff and (_EVERYBODY.search(n) or re.search(r"\bwho (?:is|are|was|entered|booked|has)\b.*\b(?:inside|in the lab|lab|here|booking|entered|booked)\b", n)):
        return P.not_allowed()
    if not a.who:
        return None
    w = a.who[0]
    if not ctx.staff:
        if w.one is not None and w.one.id == ctx.user.id:
            return P.mine(ctx.db, ctx.user, ctx.now) if re.search(r"\bbook|\bslot|\bdoor open", n) else P.my_visit(ctx.db, ctx.user, ctx.now)
        return P.not_allowed()
    if a.things and w.one is None and not w.users:
        return None                                        # an unknown word next to a thing is not a person
    if a.things and re.search(r"\b(?:borrow\w*|use[ds]?|using|took|take|taken|have|has|return\w*)\b", n) and not re.search(r"\bbooking\b", n):
        return None
    if re.search(r"\b(?:refused|denied|rejected|turned away|not let in|let in)\b", n):
        from app.services.assistant.records import period
        return P.refused(ctx.db, *period(n, ctx.now, 7), ctx.now, w)
    if re.search(r"\b(?:leave|leaves|left|leaving|gone|exit|exited)\b", n):
        return P.left(ctx.db, w, ctx.now)
    if re.search(r"\b(?:book|booked|booking|bookings|reserv\w*|slot)\b", n):
        return P.bookings(ctx.db, w, ctx.now, today=bool(re.search(r"\btoday\b", n)))
    r = _range(a) if _TIME.search(n) and not re.search(r"\btoday\b.*\bwhere\b|\bwhere\b.*\btoday\b", n) else None
    if r and re.search(r"\b(?:was|were|did|has|enter\w*|visit\w*|come|came|here|open)\b", n):
        return P.on_period(ctx.db, w, r[0], r[1], r[2], ctx.now, yes_no=a.kind not in ("where", "when", "what", "who"))
    if a.kind == "when" or re.search(r"\b(?:last|latest|most recent)\b", n):
        return P.last_seen(ctx.db, w, ctx.now)
    yes_no = a.kind == "yesno" and not re.search(r"\bnot\b|\bn't\b", n)
    if re.search(r"\b(?:alone|by (?:him|her|them)self|with (?:somebody|someone|anyone|anybody))\b", n):
        p = P.where(ctx.db, w, ctx.now)
        if w.one is not None:
            p.text = f"I can't confirm that: the door records only who opened it, not who walked in with them. {p.text}"
        return p
    if a.kind in ("where", "yesno", "none") or re.search(r"\b(?:location|whereabouts|find|status|inside|here|present)\b", n):
        return P.where(ctx.db, w, ctx.now, yes_no=yes_no, lab=a.lab)
    if re.search(r"^who is\b", n) and w.one is not None:
        role = {"ADMIN": "an administrator", "LAB_STAFF": "lab staff", "STUDENT": "a student"}.get(w.one.role.value, "a user")
        return Part(f"{w.one.full_name} is registered in the portal as {role}.", "person_last_recorded_presence", sources=[P.src("User accounts", ctx.now)],
                    as_of=ctx.now, subject=f"user:{w.one.id}")
    return P.where(ctx.db, w, ctx.now) if w.users else None


_IN = re.compile(r"\b(?:who|how many|anyone|anybody|someone|somebody|nobody|no one|people|persons?|students?|everyone)\b.*\b(?:inside|in (?:the |any |a |our |which )?(?:\w+ ){0,3}(?:lab|labs|room)|"
                 r"in lab|in there|here|present|in lab_?\d+)\b|\bwho is (?:in|inside|there|here)\b|\boccupancy\b|\bis (?:the |any )?(?:\w+ ){0,2}lab (?:empty|occupied|in use)\b|"
                 r"\b(?:lab|room) (?:is )?(?:empty|occupied)\b")


# who has the right to look, not who is in the picture
_MAY_SEE = re.compile(r"\bwho (?:can|may|could|has access|have access|is allowed)\b.*\bcameras?\b|\b(?:can|may) (?:the )?(?:students?|visitors?|others|everyone|everybody|anyone|anybody|people) (?:see|watch|view|open)\b.*\bcameras?\b")
_SHOWS = re.compile(r"\b(?:show\w*|sees?|seeing|cover\w*|watch\w*|film\w*|look\w*|point\w*|fac(?:e|es|ing)|view|monitor\w*)\b")


def _inside(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if a.kind in EXPLAIN or a.who or _COND.search(n) or _MAY_SEE.search(n) or re.search(r"\bcounts? as\b|\blets? (?:people|persons?|students?|somebody|someone|anyone|me|us)\b", n):
        return None
    if any(t.type == "camera" for t in a.things) and any(t.id == "lab_door" for t in a.things) and a.kind in ("what", "yesno", "none") and _SHOWS.search(n) \
            and not rest(a, "camera door show see cover watch film look point face view monitor picture have security lab robotics at both any which"):
        return L.camera_door(ctx.db, ctx.now)
    one = {t.id for t in a.things if t.id in ("camera_1", "camera_2")}
    if re.search(r"\bcameras?\b.*\b(?:see|count|show|detect|people|persons?)\b|\b(?:see|count|show)\b.*\bcameras?\b", n) and \
            re.search(r"\b(?:how many|people|persons?|who|anyone|anybody|somebody|someone)\b", n) and ctx.staff \
            and not rest(a, "see count show detect person people lab now inside room picture camera"):
        return L.cameras(ctx.db, ctx.now, count=True, only=one)
    if ctx.staff and (ctx.mode == "lab" or a.now_word) and re.search(r"\bwhat (?:do|does|can|is|are) (?:the |both )?(?:security )?cameras?(?: [12])? (?:see|show|seeing|showing|looking at)\b|^(?:and |so )?what (?:is|do you see|can i see)(?: happening| going on| visible)? (?:on|in) (?:the )?(?:picture of )?camera [12](?: now| right now| at the moment)?$", n) \
            and not rest(a, "on happening going visible see seeing show showing look looking camera security lab robotics room at in both live picture 1 2"):
        seen = L.camera_doing(ctx.db, ctx.now, a.lab, only=one)                          # the present; what they are for is asked with "what do the cameras do"
        p = L.cameras(ctx.db, ctx.now, count=True, only=one)
        if seen:
            p.text, p.confidence = " ".join(seen), "medium"
            p.limits = ["The cameras do not confirm who somebody is, and this is only what they look like from the camera's side."]
        return p
    if re.search(r"\b(?:who|when|which person|what)\b.*\b(?:last|latest|most recent(?:ly)?|recent(?:ly)?)\b.*\b(?:enter\w*|entry|entries|came|come|visit\w*|in the lab|to (?:be|go|walk) in\w*)\b"
                 r"|\b(?:last|latest|most recent) (?:\w+ )?(?:entry|visitor|person)\b|\bwho (?:enter\w*|came|visited)\b.*\b(?:last|latest|most recent(?:ly)?)\b", n):
        if not rest(a, "last latest recent recently entered entry person verified door visitor visit came come recorded lab confirmed valid one in inside be enter go walk student here"):
            return P.last_entry(ctx.db, ctx.now, a.lab) if ctx.staff else P.not_allowed()
    if re.search(r"\bwho (?:has|have|holds|is having|booked|reserved)\b.*\b(?:booking|booked|reservation|reserved|lab|slot)\b|\bwhose booking\b|\bwho booked\b|"
                 r"\b(?:any|which|what|list|show|current) (?:\w+ )?bookings?\b.*\b(?:now|currently|right now|moment|today)\b|\bbookings? (?:right )?now\b", n):
        if not ctx.staff:
            return P.not_allowed()
        if re.search(r"\b(?:today|tomorrow|week|yesterday)\b", n):
            return None                                    # the day's list (_general)
        if not rest(a, "booking book now lab current slot active running person"):
            return P.booked_now(ctx.db, ctx.now, a.lab)
    if re.search(r"\b(?:which|what|any) labs?\b.*\b(?:empty|unoccupied)\b", n) and not a.lab:
        return None                                        # labs next to each other (records.py)
    if re.search(r"\bwhat (?:is|are) (?:every(?:one|body)|all of them|(?:the )?(?:people|students|others)) (?:in the lab )?doing\b|\bwho is where\b|\bwhere is every(?:one|body)\b", n):
        if not ctx.staff:
            return P.not_allowed()
        p = P.inside(ctx.db, ctx.now, a.lab, cameras=L.camera_line(ctx.db, ctx.now, a.lab))
        if "doing" in n:
            seen = L.camera_doing(ctx.db, ctx.now, a.lab)
            if seen:                                          # what the pictures show, then who the door records name
                doors = [p.text, *[x for x in p.details if " sees " not in x]]
                return Part(" ".join(seen), "person_current_location", details=doors, as_of=ctx.now, confidence="medium",
                            sources=[P.src("Security cameras, live", ctx.now), *p.sources], limits=["The cameras do not confirm who somebody is, and this is only what they look like from the camera's side."])
            p.limits.insert(0, "What people do is not recorded.")
        return p
    if _IN.search(n) and not re.search(r"\b(?:robots?|can|may|fit|allowed|maximum|capacity|must|should|could|enough|seats?|bin|box)\b", n) \
            and not rest(a, "inside lab person people anyone anybody nobody student present empty occupied occupancy here room now count number recorded trust use currently any robotics moment"):
        if not ctx.staff:
            return P.inside_count(ctx.db, ctx.now, a.lab) if not re.search(r"\bwho\b", n) else P.not_allowed()
        return P.inside(ctx.db, ctx.now, a.lab, cameras=L.camera_line(ctx.db, ctx.now, a.lab))
    return None


_FORCED = re.compile(r"\bforc(?:ed?|ing)\b.*\b(?:open\w*|doors?|entry|entries)\b|\b(?:doors?|entry|entries)\b.*\bforc(?:ed?|ing)\b|\bbroken? in(?:to)?\b|\bbreak[- ]?ins?\b")


def _refused(ctx: Ctx, a: Ask) -> Optional[Part]:
    if ctx.staff and not a.who and _FORCED.search(a.n) and a.kind in ("yesno", "none", "howmany", "howoften", "when") and not _COND.search(re.sub(r"^when\b", "", a.n)) \
            and not re.search(r"\b(?:can|could|may|does|will|would|should)\b", a.n):
        from app.services.assistant.records import period
        return P.forced(ctx.db, *period(a.n, ctx.now, 7), ctx.now)
    if a.who or not re.search(r"\b(?:refused|denied|rejected|refusals?|rejections?|turned away|not let in|failed attempts?)\b", a.n) or not ctx.staff:
        return None
    if not (_TIME.search(a.n) or re.search(r"\bhow many\b|\bsomebody\b|\bsomeone\b|\banyone\b|\banybody\b|\bwho\b|\blast\b", a.n)) or _COND.search(a.n):
        return None
    if a.kind == "yesno" and rest(a, "refuse refused deny denied reject rejected refusal rejection turned away let fail failed attempt attempts try tries door entry entrance lab robotics person people anyone "
                                      "anybody somebody someone there today yesterday week month morning night last this in at get day days recent recently past since our the a by was were did has have"):
        return None                                          # a word that may be a name nobody has: never the attempts of everybody
    from app.services.assistant.records import period
    return P.refused(ctx.db, *period(a.n, ctx.now, 7), ctx.now)


def _history(ctx: Ctx, a: Ask) -> Optional[Part]:
    """Numbers over a time, free labs, bookings of a day: records.py"""
    from app.services.assistant import records
    return records.answer(ctx, a)


_AGE = re.compile(r"\bhow (?:old|fresh|recent|current|up[- ]to[- ]date|new|live) (?:is|are)\b|\bage of\b|\b(?:data|telemetry) age\b|\b(?:is|are)\b.*\b(?:data|values?|telemetry|positions?)\b.*\b(?:up[- ]to[- ]date|current|fresh|live|old)\b")


def robot_age(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'How old is the robot data?' - asked before the checked answers: what stale data looks like is another question."""
    t = next((t for t in a.things if t.type in ("robot", "robots")), None)
    if t is None and a.thing is not None and a.thing.asset is None and not a.who and not _COND.search(a.n) and re.match(r"how (?:old|fresh|recent|current|up[- ]to[- ]date) (?:is|are)\b", a.n) \
            and not rest(a, "old fresh recent current up to date data value reading information measurement now moment") and entities.devices_of(ctx.db, a.thing):
        p = L.last_seen(ctx.db, a.thing, ctx.now)
        p.tag = "live:data_age"
        return p
    if t is None or a.who or _COND.search(a.n) or not _AGE.search(a.n) or re.search(r"\b(?:was|were|tests?|usually|normally|average|should|must|may|means?|meaning)\b", a.n) \
            or rest(a, "old fresh recent current up to date new live age data telemetry value reading information position joint robot arm now moment show portal on in the lab twin digital"):
        return None
    p = L.robot_age(ctx.db, t, ctx.now)
    p.tag = "live:robot_age"
    return p


def _robot_values(ctx: Ctx, a: Ask) -> Optional[Part]:
    if any(t.id == "robots" for t in a.things) and a.kind in ("what", "yesno", "none") and re.search(r"\b(?:moving|in motion|standing still|idle)\b", a.n) and not _COND.search(a.n) \
            and not rest(a, "moving motion standing still idle now current moment robot arm lab any both"):
        return L.robots_moving(ctx.db, ctx.now, yes_no=a.kind == "yesno")
    if any(t.type in ("robot", "robots") for t in a.things) and re.search(r"\b(?:speed|fast)\b", a.n) and a.kind in ("what", "howfast", "none") and not re.search(r"\b(?:maximum|max|top|can|could|allowed)\b", a.n) \
            and not rest(a, "speed fast moving move now current moment robot arm lab at go"):                                               # the speeds are only used to say whether it moves
        t = next((t for t in a.things if t.type == "robot" and t.id != "robots"), None)
        return L.robot_moving(ctx.db, t, ctx.now, yes_no=False) if t is not None else L.robots_moving(ctx.db, ctx.now)
    t = next((t for t in a.things if t.type == "robot" and t.id != "robots"), None)
    if t is None and re.search(r"\bjoint [1-6]\b|\bj[1-6]\b|\bwrist [1-3]\b", a.n) and a.kind in ("what", "none", "yesno", "where", "howmany") and not _COND.search(a.n) \
            and not rest(a, "joint wrist position angle value degree now current do doing move moving robot at"):
        return Part("Which robot do you mean: the UR5e or the FANUC?", "robot_monitoring", domain="none", route="CLARIFY", state="unknown")
    if t is None or a.kind in ("how", "why", "happens", "howoften"):
        return None
    if a.kind in ("yesno", "none", "what") and not _COND.search(a.n) and (
            re.search(r"\b(?:moving|in motion|standing still|move right now|idle|doing)\b", a.n) and not rest(a, "moving motion standing still idle doing now current moment robot arm lab at")
            or re.search(r"\b(?:projects?|programs?|jobs?|tasks?|anything|something)\b.*\b(?:run\w*|execut\w*|active)\b|\brunning (?:a |any )?(?:project|program|job|task)\b", a.n)
            and not rest(a, "project program job task run running execute executing active now current moment robot arm lab at on")):       # "Is a program running on the FANUC?"
        return L.robot_moving(ctx.db, t, ctx.now, yes_no=a.kind == "yesno")
    if not re.search(r"\bjoint\b|\bj[1-6]\b|\btcp\b|\btool (?:position|point)\b|\bjoint angles?\b", a.n) and (
            not re.search(r"\b(?:shoulder|elbow|wrist ?[1-3])\b", a.n)
            or rest(a, "shoulder elbow wrist base angle position value degree now current do doing move moving robot arm at")):     # "and the wrist 3?"
        return None
    return L.robot_data(ctx.db, t, a.text, ctx.now)


_LOOK = re.compile(r"\blooks? like\b|\bappearance of\b|\bwhat colou?r\b|\bhow (?:do|can|would) (?:i|we) recogni[sz]e\b")


_REAL = re.compile(r"\b(?:real|simulat\w*|virtual|fake|emulated|live)\b")


def _real(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Is the FANUC twin live or simulated?': the portal shows the real robot; what the word simulation means is another question."""
    n = a.n
    robots_ = [t for t in a.things if t.type == "robot"]
    if len(robots_) != 1 or a.kind not in ("yesno", "none", "what", "which") or not _REAL.search(n) or not (re.search(r"\b(?:real|simulat\w*|virtual|fake|emulated)\b", n) or "twin" in n) or _COND.search(n) or re.search(r"\bmean\b", n):
        return None
    t = robots_[0]
    if "simulation" in str(t.info.get("what", "")) or rest(a, "real simulated simulation virtual fake emulated live twin digital 3d model view robot arm physical data shown show portal one thing or just only now current it lab"):
        return None
    p = L.status(ctx.db, t, ctx.now)
    p.text = f"{base.cap(t.the)} in the portal is the real robot, not a simulation. {p.text}"
    if "twin" in n or "model" in n:
        p.details.insert(0, "The 3D model follows the joint positions of the real robot. " + ("It is live now." if p.state == "current" and " offline" not in p.text else "It is not live while the robot sends no data."))
    return p


_ASKS_PLACE = re.compile(r"^(?:(?:and|so|but|ok|please|hey|hi) )*(?:(?:do|did|can|could|would) (?:you|i|we) (?:please )?(?:know|tell me|show me|say|find(?: out)?) )?(?:where\b|in (?:which|what) |"
                         r"(?:which|what) (?:lab|room|building|floor|place|corner)\b.*\b(?:has|have|is|are|contains?|holds?|houses?|hosts?|keeps?|stores?|with|in)\b|(?:the |what is the )?(?:exact |physical )?(?:location|place|position) of\b|"
                         r"(?:show|tell) me (?:where|the (?:location|place))\b|(?:find|locate) (?:me )?(?:the|a|my|our)\b|i (?:can not|do not) find\b|i am looking for\b)|\blocation$|\bwhere(?: is it| are they)?$")
# "the power is gone", "camera feed is missing", "everyone has gone home": not the device is gone
_NOT_THE_DEVICE = re.compile(r"\b(?:power|electricity|current|connection|network|wifi|signal|feed|pictures?|images?|video|display|data|values?|readings?|text|sound|messages?|mass|weight|zero|"
                             r"every(?:one|body)|nobody|people|students?|(?:finger)?prints?|fingers?|cards?|tags?|qr|codes?|passwords?|parts?|pieces?|items?|entry|access|freeze|fault|error|problem|evidence)\b")
_GONE = re.compile(r"\b(?:physically (?:there|here|present|gone)|still (?:there|here|in the lab)|(?:some(?:one|body) |anyone |anybody )?(?:remove[ds]?|removing|stolen|steal|stole|taken away|take it away|moved away|"
                   r"disappeared|missing|gone))\b")


# "Which PC is next to the TA's desk?", "What stands by the windows?"
_NEXT_TO = re.compile(r"^(?:and |so )*(?:which|what)\b.*\b(?:next to|near(?: to)?|beside|by|close to|on|at|in front of)\b (?:the )?(?:(?P<desk>(?:lab )?engineer(?:'?s)?(?: desk)?|(?:ta|teaching assistant)(?:'?s)?(?: desk)?|desk of the (?:ta|teaching assistant|(?:lab )?engineer))|(?P<window>windows?))$")


def _place(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if a.who and a.who[0].users:
        return None
    if a.thing and _LOOK.search(n) and not rest(a, "look like colour color appearance recognise identify robot see"):
        return L.looks(ctx.db, a.thing)
    if _GONE.search(n) and not _NOT_THE_DEVICE.search(n) and not _COND.sub("", n).startswith(("what", "how", "why", "who")) and a.kind in ("yesno", "none") and \
            (a.things or re.search(r"\b(?:it|device|robots?|equipment|thing)\b", n)) and not a.who:
        return L.still_there(ctx.db, a.things, ctx.now)
    if a.kind in ("what", "where", "none") and re.search(r"\bengineer(?:'?s)? pc\b|\bpc of the (?:lab )?engineer\b", n) and not rest(a, _W_WHERE + " engineer pc lab which what one"):
        return L.desk(ctx.db, "engineer")                                             # "Which PC is the engineer's PC?"
    if a.kind in ("what", "where", "none", "who") and (m := _NEXT_TO.search(n)) and not _COND.search(n):
        if m["desk"] and not rest(a, _W_WHERE + " pc computer stand stands desk ta teaching assistant engineer next beside close by there which what thing device equipment on at and"):
            return L.desk(ctx.db, "engineer" if "engineer" in m["desk"] else "ta")
        if m["window"] and not rest(a, _W_WHERE + " window next beside close by there which what thing device equipment camera robot"):
            return L.near_windows(ctx.db, ctx.now, "robot" if re.search(r"\brobots?\b|\barm\b", n) else "camera" if re.search(r"\bcameras?\b", n) else "")
    if not _ASKS_PLACE.search(n) or _COND.search(n):
        return None
    left = rest(a, _W_WHERE + " have has contain with hold house host store" + (_W_SENSES if a.thing is not None and a.thing.id == "environment_node" else ""))
    if a.thing is not None and not left:
        t = a.thing
        if t.id == "lab_door" and a.lab is not None and re.search(r"\blab\b", n) and not re.search(r"\bdoor\b", n):
            return L.lab_where(ctx.db, a.lab, ctx.now)
        return L.where(ctx.db, t, ctx.now, ctx.staff)
    if a.assets and not left and not (a.thing and a.thing.asset is None and a.thing.id not in ("reusable_bin", "consumables_bin")):
        return L.where_item(ctx.db, a.text, ctx.now, ctx.staff)
    if re.search(r"\b(?:ta|teaching assistant)(?:'?s)? desk\b|\bdesk of the (?:ta|teaching assistant)\b", n):
        return L.desk(ctx.db, "ta")
    if re.search(r"\bengineer(?:'?s)? desk\b|\bdesk of the (?:lab )?engineer\b", n):
        return L.desk(ctx.db, "engineer")
    if a.labs:
        return Part("Which lab do you mean: " + ", ".join(x.name for x in a.labs[:4]) + "?", "equipment_physical_location", domain="none", route="CLARIFY",
                    state="unknown")
    if a.lab is not None and not left:
        return L.lab_where(ctx.db, a.lab, ctx.now)
    if a.lab is None and not a.things and not a.assets and re.search(r"\bwhere (?:is|can i find) (?:the |our |this )?(?:smart |research )?lab$", n):
        return L.lab_where(ctx.db, L._robotics(ctx.db), ctx.now)                      # "the lab" is the one the project works in
    if _ITEM.search(n) and not a.things and not a.assets and not rest(a, _W_WHERE + " get spare extra new small loose screw resistor led nut capacitor bolt part piece consumable " + L.item_words(ctx.db)) \
            and (p := L.where_part(ctx.db, a.text, ctx.now, ctx.staff)) is not None:
        return p
    m = re.search(r"(?i)\bwhere(?:'?s| is| are| (?:can|do|could|would|should) (?:i|we) (?:find|get))\s+(?P<a>the |an? |our |my |some )?(?P<x>[\w -]{3,40}?)\s*[?.!]*$", a.text)
    if m and not re.match(r"(?i)(?:it|this|that|they|these|those|he|she|there|here|you|i|we|yours|mine|ours|(?:the )?(?:differences?|distinctions?|problems?|limits?|catch|point|sense|logic|proof|evidence)$)\b", m.group("x")) and not a.things and not a.assets and len(left) <= 3 and pack.best(a.text, None, ctx.staff)[0] < pack.MAYBE and not a.who:
        x = m.group("x").strip()
        return Part(f"I can't find \"{x}\" in the equipment list, so I can't say where it is. The lab team can help.", "equipment_physical_location",
                    route=CANNOT, state="unknown", confidence="low", sources=[P.src(L.LIST, ctx.now)], as_of=ctx.now)
    return None


_STATE = re.compile(r"\b(?:online|offline|working|works|running|runs|up|down|alive|connected|disconnected|reachable|reporting|responding|on|off|live|ready|status|state|free|busy|"
                    r"available|in use|doing|moving|active|powered|broken|signin|ok|okay|healthy|health)\b")
_SEEN = re.compile(r"\b(?:last|latest)\b.*\b(?:seen|report\w*|send|sent|data|heard|online|contact|signal|message|connected|update\w*)\b|\bwhen (?:did|was|has)\b.*\b(?:last|send|report|seen|online|heard|offline)\b"
                   r"|\bsince when\b|\bhow long\b.*\b(?:offline|online|disconnected|down)\b|\blast[- ]seen\b")


def _state(ctx: Ctx, a: Ask) -> Optional[Part]:
    n, t = a.n, a.thing
    if t is None:
        if re.search(r"\bbins?\b", n) and _STATE.search(n) and a.kind in ("yesno", "none", "what") and not _COND.search(n) and not rest(a, _W_STATUS + " bin"):
            return L.bins(ctx.db, ctx.now)
        if re.search(r"\bface (?:check|recognition|server|scan(?:ner|ning)?|reader|id|login)\b", n) and _STATE.search(n) and a.kind in ("yesno", "none", "what") and not _COND.search(n) \
                and not rest(a, _W_STATUS + " face check recognition server scan scanner scanning reader id login recognise identify today"):
            return L.face_check(ctx.db, ctx.now)
        if a.assets and a.kind == "yesno" and re.search(r"\b(?:available|free|borrowed|taken|there)\b", n) and not rest(a, _W_STATUS + " borrow take taken there"):
            p = L.where_item(ctx.db, a.text, ctx.now, ctx.staff, lent=True)
            if p is not None and re.search(r"(?<!\bbe )\b(?:borrowed|taken)\b", n):      # the lead of where_item answers "is it free?"
                several = p.text.endswith("in the reusable bin now.")
                p.text = re.sub(r"^(Yes|No)\. ", lambda m: "" if several else "No. " if m[1] == "Yes" else "Yes. ", p.text)
            return p
        return None
    if re.search(r"\b(?:firmware|version|software version)\b", n) and a.kind in ("what", "none", "yesno") and not _COND.search(n) \
            and not rest(a, "firmware version software run program current use installed number robot esp32 latest newest"):
        return L.details_of(ctx.db, t, ctx.now, "version") if ctx.staff else _no_details()
    if re.search(r"\b(?:ip|address|mac)\b", n) and t.id != "robots" and a.kind not in ("how", "why", "happens") and not rest(a, "ip address network mac number current device robot"):
        return L.details_of(ctx.db, t, ctx.now, "address") if ctx.staff else _no_details()
    if _COND.search(n) and not re.search(r"\bwhen (?:did|was|has)\b|\bsince when\b", n):
        return None
    if t.id in ("door_controller", "lab_door") and re.search(r"\b(?:entrance|installed|in use|real)\b", n) and not re.search(r"\b(?:online|offline|open|closed|locked)\b", n):
        return None                                          # it is a prototype on the bench: that has its own answer
    if _SEEN.search(n) and not rest(a, _W_STATUS + " last seen send heard contact signal message update when time long since portal"):
        return L.last_seen(ctx.db, t, ctx.now)
    if t.id == "reusable_bin" and a.kind in ("yesno", "none") and re.search(r"\b(?:open|closed|shut)\b", n) and not re.search(r"\b(?:does|do|can|could|will|by itself)\b", n) \
            and not rest(a, "open closed shut lid cover now current moment still"):
        return L.lid(ctx.db, t, ctx.now)
    if t.number is not None and a.kind in ("yesno", "none", "who") and re.search(r"\b(?:sitting|sits|using|uses|working (?:at|on)|used|occupied|taken|in use|free)\b", n) \
            and not rest(a, "sit sitting use using work working occupied taken free person anyone anybody somebody at now current moment student in right"):
        return L.pc_used(ctx.db, t, ctx.now) if ctx.staff or a.kind != "who" else P.not_allowed()
    if not _STATE.search(n) or re.search(r"\bwork(?:s|ing)? (?:offline|without|with)\b|\bused? (?:for|by|to)\b", n):
        return None
    left = rest(a, _W_STATUS)
    if left:
        return None
    if t.id == "lab_door" and re.search(r"\b(?:open|closed|shut|locked|unlocked)\b", n):
        return None
    if a.kind == "why":
        return L.status(ctx.db, t, ctx.now, why=True) if re.search(r"\b(?:offline|not (?:online|working|connected|reporting|responding|reachable|running)|down|disconnected|off|dead)\b", n) else None
    if a.kind in ("yesno", "none") or re.search(r"\b(?:status|state|doing|current)\b", n):
        if a.kind == "how":
            return None
        if re.search(r"\bbroken\b", n) and (p := _repairs(ctx, a)) is not None:
            return p
        return L.status(ctx.db, t, ctx.now)
    return None


def _no_details() -> Part:
    return Part("Network and program details of the devices are shown to staff only.", "security_and_permissions", domain="none", route=CANNOT, state="unknown")


def _lists(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if a.kind in ("how", "why", "happens", "howoften", "howlong", "howgood", "when") or _COND.search(n) or re.search(r"\bis which$", n):
        return None
    if re.search(r"\b(?:firmwares?|versions?)\b", n) and re.search(r"\b(?:boards|nodes|esp32s?|devices|each|every|all)\b", n) and not a.things and a.kind in ("what", "none", "yesno") \
            and not rest(a, "firmware version software run program current use installed number esp32 board node device each every all list show latest right now lab have"):
        return L.versions(ctx.db, ctx.now) if ctx.staff else _no_details()
    if re.search(r"\besp32s?\b|\b(?:esp|sensor)? ?(?:boards|nodes)\b", n) and re.search(r"\b(?:how many|which|what|list|all|status|online|offline|are)\b", n) and not re.search(r"\bused? (?:for|to)\b|\bpurpose\b", n) \
            and not rest(a, _W_STATUS + " esp32 board node many list all both every each number there used right moment two three four five"):
        return L.boards(ctx.db, ctx.now)
    if a.kind == "yesno" and re.search(r"\bare (?:the |our |all |all the |all of the )?(?:lab )?devices\b", n) and re.search(r"\b(?:online|offline|connected|working|running|reachable)\b", n) and not a.things \
            and not rest(a, _W_STATUS + " device all right moment"):
        off = L.devices(ctx.db, ctx.now, "OFFLINE", a.lab)
        if re.search(r"\boffline\b", n) or off.text.startswith("No device"):
            return off
        off.text = "No. " + off.text
        return L.together(off, L.devices(ctx.db, ctx.now, "ONLINE", a.lab))
    if re.search(r"\b(?:what|which|how many|list|show)\b.*\blabs?\b.*\b(?:there|exist|have|registered|available|has|active|university)\b|\bhow many labs?\b|\blist (?:of )?(?:all )?(?:the )?labs?\b|"
                 r"\bwhat labs? (?:are|do)\b", n) and not a.things and not a.lab and not rest(a, "lab many list exist registered active show number university all available"):
        if not re.search(r"\b(?:free|empty|booked|available now|now)\b", n):
            return L.labs(ctx.db, ctx.now)
    if re.search(r"\b(?:which|what|how many|list|show)\b.*\brobots?\b", n) and not any(t.type == "robot" for t in a.things) \
            and not rest(a, _W_STATUS + " robot many list show have there number lab"):
        m = re.search(r"\b(online|offline|connected|disconnected|working|running|on|off|live|moving|ready|available|not (?:online|working|connected|running))\b", n)
        off = m and (m[1] in ("offline", "disconnected", "off") or m[1].startswith("not "))
        return L.robots_state(ctx.db, ctx.now, "offline" if off else "online") if m else L.robots(ctx.db, ctx.now)
    cam = any(t.type == "camera" for t in a.things)
    if cam and re.search(r"\b(?:which|what|how many|list)\b.*\bcameras?\b", n) and not re.search(r"\bcameras? (?:do|does|for|can)\b|\bwhat (?:do|does|can)\b", n) and not rest(a, "camera many list have there lab number installed used"):
        return L.camera_list(ctx.db, ctx.now)
    if cam and re.search(r"\b(?:which|are|is|what|show|status)\b.*\bcameras?\b.*\b(?:running|online|working|live|on|active|status|state)\b|\bstatus of\b", n) \
            and not rest(a, _W_STATUS + " camera which picture"):
        return L.cameras(ctx.db, ctx.now) if a.thing.id == "cameras" else None
    if re.search(r"\bpc\b", n) and re.search(r"\b(?:which|what|how many|list|any|show|status|are|is there)\b", n) and not any(t.number for t in a.things) \
            and re.search(r"\b(?:online|offline|free|available|busy|in use|on|off|status|running|used|working)\b", n) \
            and not rest(a, _W_STATUS + " pc many list any show lab now open which use can"):
        return L.pcs(ctx.db, ctx.now, "free" if re.search(r"\b(?:free|available)\b", n) else None)
    m = re.search(r"\b(online|offline|disconnected|not (?:online|reporting|responding|connected)|reporting|connected)\b", n)
    if m and re.search(r"\b(?:which|what|how many|list|show|any|all)\b", n) and re.search(r"\bdevices?\b|\bequipment\b|\bthings?\b|\bwhat is (?:currently )?(?:offline|online)\b|\bnodes?\b|\beverything\b", n) \
            and not a.things and not rest(a, _W_STATUS + " device equipment many list show any all everything registered"):
        off = m.group(1) in ("offline", "disconnected") or m.group(1).startswith("not")
        return L.devices(ctx.db, ctx.now, "OFFLINE" if off else "ONLINE", a.lab)
    if any(t.id == "lab_door" for t in a.things) and re.search(r"\b(?:open|closed|shut|unlocked|locked)\b", n) and a.kind in ("yesno", "none") and len(a.things) == 1 \
            and not re.search(r"\b(?:can|could|may|might|does|do|will|would|should|must|able)\b", n) \
            and not rest(a, "door open closed shut now lab status state current robotics locked lock"):
        return L.door(ctx.db, ctx.now, lock=bool(re.search(r"\b(?:locked|unlocked|lock)\b", n)))
    return None


_COUNT_Q = re.compile(r"\bhow (?:many|much)\b|\b(?:stock|count|quantity|number|amount|inventory) (?:of|for)\b|\b(?:left|remaining|in stock)\b|\bstock\b|\bdo we (?:still )?have\b|\benough\b")


def _stock(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    part = bool(_ITEM.search(n)) or any(t.id == "consumables_bin" for t in a.things)
    if re.fullmatch(r"(?:and |so )?how (?:much|many) ?(?:is|are|do we have|have we)? ?(?:still )?(?:left|remain(?:s|ing)?)(?: now| in the bin)?", n):
        if ctx.target is not None and ctx.target.item:        # the marker of one item
            return L.stock(ctx.db, ctx.target.item, ctx.now)
        return L.all_stock(ctx.db, ctx.now, ctx.target.uid if ctx.target is not None else None)
    if not ctx.staff and part and re.search(r"\bwho (?:took|take|used|removed|added|refilled)\b", n):
        return P.not_allowed()
    if not part and not re.search(r"\b(?:stock|reorder|re-order|restock|running (?:low|out)|inventory|calibration|tare)\b", n):
        return None
    if any(t.id == "consumables_bin" for t in a.things) and re.search(r"\bwhat (?:is|are|do we have) (?:\w+ )?(?:in|on|inside)\b", n) and not rest(a, _W_COUNT + " now current moment lie"):
        return L.all_stock(ctx.db, ctx.now)
    if a.kind in ("happens", "howoften", "howlong") or re.search(r"\b(?:borrow\w*|reusablebin|nfc|tag)\b", n):
        return None
    if re.search(r"\bcounted\b|\bphysical count\b|\bcount(?:ed)? by hand\b", n) and (a.kind == "when" or re.search(r"\b(?:last|latest)\b", n)) \
            and not rest(a, "count counted physical hand last latest screw resistor led part time stock bin was"):
        return L.counted(ctx.db, a.text, ctx.now, ctx.staff)
    if re.search(r"\b(?:took|taken|take out|withdraw\w*|removed|used up|refill\w*|added)\b", n) and re.search(r"\b(?:who|when|last|latest|how many|recent\w*)\b", n) \
            and not re.search(r"\bhow (?:do|does|is|are|can)\b", n):
        from app.services.assistant.records import _PAST, period
        return L.taken(ctx.db, a.text, ctx.now, ctx.staff, "REFILL" if re.search(r"\brefill|\badded\b", n) else "WITHDRAWAL", period(n, ctx.now) if re.search(_PAST, n) else None)
    if re.search(r"\b(?:low|reorder|re-order|restock|running out|buy|order)\b", n) and re.search(r"\b(?:what|which|anything|need|must|should|is|are|do)\b", n) \
            and a.kind not in ("how", "why", "howgood") and not rest(a, "low stock reorder order restock running out need part item component material supply bin buy level what screw resistor led now left consumable"):
        return L.low_stock(ctx.db, ctx.now)
    if a.kind == "why" and re.search(r"\bno (?:count|number|stock)\b|\bnot (?:show|count|have)\b|\bnot calibrated\b|\bmissing\b", n):
        b, it, unknown = L.item_asked(ctx.db, a.text)
        if it is not None or unknown:
            p = L.calibration(ctx.db, a.text, ctx.now)
            return p
        return None
    if re.search(r"\b(?:weight|mass|weigh|heavy|tare|empty container|container)\b", n) and a.kind in ("what", "howmany", "none", "yesno", "how", "howgood") \
            and re.search(r"\b(?:what|how much|how heavy|does|weight of|mass of|tare)\b", n) and not re.search(r"\b(?:measure\w*|how (?:do|does|is|can)|mean|why|change|set|learn)\b", n) \
            and not rest(a, "weight mass weigh heavy tare empty container one single each unit average screw resistor led part piece saved bin of current stored gram consumable scale"):
        return L.calibration(ctx.db, a.text, ctx.now)
    if re.search(r"\bcalibrat\w*\b", n) and not re.search(r"\b(?:smoke|gas|flame|motion|temperature|humidity|climate|cameras?|robots?|ur5e|fanuc|twin|finger|face|mq)\b", n) \
            and a.kind in ("yesno", "when", "none", "what", "howgood") and re.search(r"^(?:is|are|was|were|has|have)\b.*\bcalibrated\b|\b(?:valid|current|still|ok|correct|good|saved|now|exist\w*|when|last|done|have|is there|date|old|up to date)\b", n) \
            and not rest(a, "calibration valid current still correct good saved exist last done have properly correctly yet already screw resistor led part bin date old scale ok up trust consumable accurate reliable"):
        return L.calibration(ctx.db, a.text, ctx.now)
    if re.search(r"\b(?:exact|exactly|precise|precisely|certain|sure)\b", n) and a.kind in ("yesno", "howgood", "none") and _ITEM.search(n) \
            and not rest(a, "exact exactly precise count number screw resistor led part piece bin sure certain now left accurate"):
        return L.exactly(ctx.db, a.text, ctx.now)
    if _COUNT_Q.search(n) and a.kind in ("howmany", "what", "yesno", "none") and not re.search(r"\b(?:people|persons?|students?|labs?|robots?|cameras?|pcs?|boards?|devices?|tests?|times|can|could|fit|weigh\w*|"
                                                                                             r"maximum|cost|hold|kinds?|types?|different)\b", n):
        left = rest(a, _W_COUNT + " screw resistor led nut capacitor bolt part now current zero empty still enough consumable exact kohm 10k show portal at moment " + L.item_words(ctx.db))
        size = re.search(r"\bm\d{1,2}(?:x\d{1,2})?\b", n) if re.search(r"\bscrews?\b", n) else None
        if size and left == {size[0]}:                        # "M3 screws": the bin knows screws, not their size
            p = L.stock(ctx.db, a.text, ctx.now)
            p.limits = [*p.limits, "The size of the screws is not recorded."]
            return p
        if not left:
            return L.all_stock(ctx.db, ctx.now) if not _ITEM.search(n) or re.search(r"\b(?:parts|pieces|consumables)\b", n) else L.stock(ctx.db, a.text, ctx.now)
    return None


_LEND = re.compile(r"\b(?:can|may|could) (?:i|we|students?|one|somebody|someone) (?:please )?(?:borrow|check out|take home|lend)\b")


def _may_borrow(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Can I borrow the oscilloscope?' - is it one of the things to borrow, and is it there?"""
    if a.assets:
        return L.where_item(ctx.db, a.text, ctx.now, ctx.staff, lent=True)
    fixed = next((t for t in a.things if t.asset is None and t.id != "reusable_bin"), None)
    if fixed is not None:
        return L.not_lent(ctx.db, fixed, ctx.now)
    m = re.search(r"\b(?:borrow|check out|take home|lend)\s+(?:the |an? |some |one of the |your |our )?(?P<x>[a-z][\w -]{2,30}?)(?: (?:today|now|tomorrow|this week|for .+|until .+|please))?$", a.n)
    if m is None or a.things or len(m["x"].split()) > 3 or pack.best(a.text, None, ctx.staff)[0] >= pack.MAYBE \
            or re.search(r"\b(?:it|this|that|them|items?|things?|something|anything|equipment|devices?|more|two|three|several|another|other|outside|home|overnight|from|without|with)\b", m["x"]):
        return None
    return L.not_lent(ctx.db, m["x"], ctx.now)


def _items(ctx: Ctx, a: Ask) -> Optional[Part]:
    """The reusable bin and borrowed things."""
    n = a.n
    if a.kind in ("how", "why", "happens", "howoften", "howlong") or _COND.search(n):
        return None
    lent, late = re.search(r"\b(?:borrow(?:ed)?|on loan|checked out|lent)\b", n), re.search(r"\boverdue\b|\blate\b", n)
    if late and not a.assets and not a.things and a.kind in ("what", "yesno", "none", "howmany", "who") and not re.search(r"\b(?:bookings?|repairs?|issues?|problems?|tickets?|maintenance|reports?|faults?)\b", n) \
            and (lent or re.search(r"\boverdue\b|\blate with (?:an? |the |some |any )?(?:items?|things?|something|loans?|equipment)\b", n)) and not rest(a, "with anybody somebody anyone someone borrow loan item thing overdue late check out now current currently any list show many or and lab still there right moment lent equipment reusable has have who"):
        p, q = L.borrowed(ctx.db, ctx.now, ctx.staff), L.borrowed(ctx.db, ctx.now, ctx.staff, late=True)
        if not lent or p.text.startswith("Nothing"):
            return q if not lent else p
        return L.together(p, q)
    if re.search(r"\bwho (?:borrowed|took)\b|\b(?:last|latest) (?:loan|borrowed)\b", n) and a.assets and not any(x.holder_id for x in a.assets) and all(x.bin_item for x in a.assets):
        if not ctx.staff:
            return P.not_allowed()
        p, q = L.where_item(ctx.db, a.text, ctx.now, True, who=True), L.loans(ctx.db, ctx.now, True, None, False, a.assets)
        p.text = f"{q.text} " + ("It is back in the reusable bin." if len(a.assets) == 1 else "Nothing of it is borrowed now.")
        return p
    if "reusable_bin" in {t.id for t in a.things} and re.search(r"\b(?:missing|not (?:in|back|inside))\b", n) and re.search(r"\b(?:what|which|anything|something|is|are)\b", n) \
            and not rest(a, "missing back inside item thing now current out list show"):
        p = L.borrowed(ctx.db, ctx.now, ctx.staff)
        p.limits = [*p.limits, "That is what the records say; the bin does not look inside itself."]
        return p
    if re.search(r"\bwho (?:has|have|holds|borrowed|took|is using|got)\b", n) and a.assets:
        return L.where_item(ctx.db, a.text, ctx.now, ctx.staff, who=True)
    if re.search(r"\b(?:what|which|anything|something|things?|items?)\b.*\b(?:can|could|may) (?:i|we|students?|one|be) borrow(?:ed)?\b|\b(?:available|free|there|left) (?:to|for) borrow(?:ing)?\b|"
                 r"\bwhat (?:is|are) (?:there )?to borrow\b", n) and not rest(a, "borrow item thing available free left now can may which list lab"):
        return L.reusable_contents(ctx.db, ctx.now, lead=True)
    if a.kind in ("yesno", "none") and _LEND.search(n) and (p := _may_borrow(ctx, a)) is not None:
        return p
    if re.search(r"\b(?:overdue|late)\b|\bnot (?:yet )?(?:been )?(?:returned|brought back|given back)\b", n) and re.search(r"\b(?:items?|things?|loans?|borrowed|returned|brought|given)\b", n) \
            and a.kind not in ("happens", "how", "why") and not a.assets and not _COND.search(n) \
            and not rest(a, "overdue late not yet been returned return brought given back borrow loan item thing now list show many currently still any have has lab reusable bin which what who"):
        return L.borrowed(ctx.db, ctx.now, ctx.staff, late=True)
    if re.search(r"\bborrow(?:ed)?\b|\bon loan\b|\bchecked out\b|\blent\b", n) and re.search(r"\b(?:what|which|who|anything|list|show|how many|is|are)\b", n) \
            and not rest(a, "borrow loan item part thing now list show many currently out lab check device equipment open"):
        if a.assets:
            return L.where_item(ctx.db, a.text, ctx.now, ctx.staff)
        return L.borrowed(ctx.db, ctx.now, ctx.staff)
    if a.kind == "howmany" and a.assets and not a.things and not rest(a, "have there own exist available free left now lab total altogether borrow item piece thing reusable bin"):
        return L.how_many(ctx.db, a.assets, ctx.now)
    if any(t.id == "reusable_bin" for t in a.things) and re.search(r"\b(?:what|which|list|show|how many)\b.*\b(?:in|inside|contain\w*|items?|available|content\w*)\b", n) \
            and not rest(a, "item part inside available contain content list show many now borrow can device"):
        return L.reusable_contents(ctx.db, ctx.now)
    return None


_COMFORT = re.compile(r"\btoo (?:hot|warm|cold|cool|humid|dry)\b|\b(?:temperature|humidity)\b.*\b(?:ok|okay|normal|fine|good|high|low|in range|alright|all right)\b")


def _room(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if any(t.type in ("robot", "robots", "camera", "cameras") for t in a.things):
        return None                                          # "Do the cameras detect motion?" is not about the motion sensor
    if _WAY_OUT.search(n):
        return None                                          # "Flame detected, what now?" asks what to do, not for the value
    asked = L.metrics_asked(n)
    if a.kind == "yesno" and _COMFORT.search(n) and not _COND.search(n) and \
            not rest(a, "too hot warm cold cool humid dry humidity temperature ok fine good high low range alright right normal now current lab room robotics inside air here today moment"):
        return L.comfort(ctx.db, a.text, ctx.now, a.lab)
    if a.kind in ("yesno", "none") and asked and set(asked) <= {"smoke", "flame"} and re.search(r"\b(?:normal|ok|okay|fine|good|safe|dangerous|high|low|too|clean)\b", n) and not _COND.search(n) and \
            not rest(a, "smoke gas level value air normal ok okay fine good safe dangerous high low too clean now current lab room robotics inside in today moment alright"):
        return L.room(ctx.db, a.text, ctx.now, a.lab, asked=asked)                    # "Is the gas level normal?"
    if not asked:
        if any(t.id == "environment_node" for t in a.things) and a.now_word and re.search(r"\b(?:measur\w*|read\w*|show\w*|say\w*|values?|report\w*)\b", n) \
                and a.kind in ("what", "none") and not rest(a, "measure reading read show value report now current sensor"):
            return L.room(ctx.db, a.text, ctx.now, a.lab, asked=[])
        if re.search(r"\b(?:is|are) (?:it|we|the lab|everything) safe\b|\bair quality\b|\b(?:conditions?|climate|environment) (?:in|of) the lab\b|\bhow is the (?:air|climate)\b|"
                     r"\bis the air (?:in the lab |here |inside )?(?:ok|okay|good|clean|fine|safe|fresh|bad|dirty)\b", n) and not _COND.search(n):
            return L.room(ctx.db, a.text, ctx.now, a.lab, asked=[])
        return None
    if a.kind in ("happens", "howoften", "howgood", "howfast", "howlong", "who", "where", "when") or (_COND.search(n) and not a.now_word):
        return None
    if re.search(r"\bwhat is (?:a |an |the )?(?:smoke|gas|flame|fire|motion) detection\b", n) and not a.now_word:      # what it is, not what it reports
        return None
    if a.kind in ("how", "why") and not re.search(r"\bhow (?:hot|warm|cold|cool|humid|high)\b", n):
        return None
    if re.search(r"\b(?:sensor|measured by|certified|alarm|maximum|limit|threshold|too|normal|should|must|can|could|average|highest|lowest|minimum|history|trend|yesterday|last (?:week|month|\d+)|"
                 r"detector|detect(?:s|ed)? by|between|difference|mean|means|accura\w*|range|certif\w*|extinguisher|department|drill|exit|escape)\b", n) \
            and not (a.now_word and re.search(r"\b(?:is|are|do|does|has|have|what)\b", n) and not re.search(r"\b(?:mean|means|difference|limit|threshold|should|certif\w*)\b", n)):
        return None
    if rest(a, "temperature humidity smoke gas flame fire motion moving move warm hot cold cool degree heat celsius now current lab detect detection measure value reading level "
               "inside room robotics anyone person burning here percent moment air report document say high box exact node environment" + (" see notice trigger triggered have sensor" if a.now_word else "")):
        return None
    return L.room(ctx.db, a.text, ctx.now, a.lab)


_LEAVE = re.compile(r"\b(?:should|must|do|shall|can|need|have) (?:i|we|everyone|everybody|people|students?|they|you)\b.*\b(?:evacuate|leave|get out|go out|run|stay)\b|\b(?:evacuate|evacuation) (?:now|right now|the lab|the building|needed|necessary)\b|\bis (?:an |the )?evacuation (?:needed|necessary|running|active)\b|\bis it safe to (?:stay|go in|enter|be)\b")


def _evacuate(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Should I evacuate?': first what the sensors say now. "Do I have to leave the lab?" is about the booking while the sensors are quiet."""
    n = a.n
    if a.kind not in ("yesno", "none", "what") or not _LEAVE.search(n) or _COND.search(n) or a.who or \
            rest(a, "evacuate evacuation leave get out go run stay lab building room now safe need should must have right currently today robotics here everyone everybody people student needed necessary at once still inside in immediately running active enter"):
        return None
    now = L.room(ctx.db, a.text, ctx.now, a.lab, asked=["flame", "smoke"])
    if now.state == "current" and " triggered right now" in now.text:
        now.text = "Yes, leave now. " + now.text.replace(" Check the room at once; if there is a fire, leave and follow the building's fire procedure.", " Warn the others and follow the building's fire procedure.")
        now.tag = "live:hazard"
        return now
    if not re.search(r"\bevacuat|\bsafe\b", n):
        return None
    now.text += " If you see smoke or a fire, or hear an alarm, leave at once and follow the building's fire procedure; don't wait for the portal."
    return now


def _alerts(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    from app.services.assistant.records import hazards
    kinds = hazards(n)
    if kinds and set(kinds) <= {"smoke or gas", "flame"} and re.search(r"\b(?:alerts?|alarms?|warnings?)\b", n) and a.kind in ("yesno", "none", "what", "howmany") and not _COND.search(n) and (a.now_word or re.search(r"\bany\b|\bis there\b|\bare there\b|\bopen\b|\bactive\b", n)) and \
            not re.search(r"\b(?:mean|means|difference|certified|sensor|happens?|was|were|did|today|yesterday|last)\b", n) and not rest(a, "alert alarm warning smoke gas flame fire any open active now current there right moment lab room robotics have we currently still in or and unresolved"):
        return L.hazard_now(ctx.db, a.text, ctx.now, a.lab, kinds, ctx.staff)
    if ctx.staff and a.kind == "why" and re.search(r"\bwhy (?:is|are|was|were) (?:there )?(?:an? |the |so many )?(?:alerts?|alarms?|warnings?)(?: there)?(?: now| open| active| on)*$", n):
        return L.open_alerts(ctx.db, ctx.now, a.lab)
    if not ctx.staff or not re.search(r"\b(?:alerts?|alarms?|warnings?|incidents?)\b", n) or a.kind in ("how", "why", "howoften", "happens", "howfast"):
        return None
    if a.kind == "when" or re.search(r"\b(?:last|latest|most recent)\b", n):
        if not rest(a, "alert alarm warning last latest recent flame smoke gas fire offline door temperature motion stock camera incident when was detect raised happen time"):
            return L.last_alert(ctx.db, n, ctx.now)
        return None
    if (a.kind in ("yesno", "howmany", "none") or re.search(r"\b(?:open|active|unresolved|now|current|any|which|list|show|how many|pending|today|there|critical)\b", n)) and not re.search(r"\b(?:mean|means|difference|send|sent|email|who|types?|kinds?)\b", n) \
            and not rest(a, "alert alarm warning incident open active unresolved now current any list show many pending lab critical there we have still yet new important serious urgent look at see check know about need "
                            "should must care attention worry me us today for right i"
                         + (" resolve resolved solve solved close closed clear cleared handled" if re.search(r"\bnot (?:yet |been |been yet )?(?:resolved|solved|closed|cleared|handled)\b|\bun(?:resolved|solved)\b", n) else "")):
        return L.open_alerts(ctx.db, ctx.now, a.lab, critical=bool(re.search(r"\bcritical\b", n)))
    return None


_BROKEN = re.compile(r"\b(?:broken|defect\w*|faulty|damaged?|damages|repair\w*|fix(?:ed)?|issues?|problems?|faults?|tickets?|maintenance|wrong)\b")


_ABOUT_IT = re.compile(r"\bwhat (?:should|can|could|must|do|shall) (?:we|i|one) do (?:about|with|against)\b|\bhow (?:do|can|should|could) (?:we|i|one) (?:stop|prevent|avoid|fix|solve|repair)\b")


def _dropping(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'What should we do about PC-06 going offline so often?'"""
    n = a.n
    if ctx.staff and a.thing is not None and not a.who and (_ABOUT_IT.search(n) or a.kind == "why") and re.search(r"\b(?:offline|disconnect\w*|drop\w*|los(?:e|es|ing)|connection)\b", n) and \
            (re.search(r"\bgoing\b|\bdisconnecting\b|\bdropping\b|\blosing\b|\boften\b|\brepeatedly\b|\bagain and again\b|\ball the time\b|\bconstantly\b|\bkeeps?\b", n)) and \
            not rest(a, "do about with against stop prevent avoid fix solve repair should can could must shall go going offline disconnect drop out lose connection network often frequently repeatedly again time from always constantly keep be so"):
        return L.drops(ctx.db, a.thing, ctx.now)
    return None


_AGAIN = re.compile(r"\b(?:repeat\w*|recurr\w*|keeps? (?:on )?(?:happening|coming|failing|repeating|breaking|going wrong|crashing|stopping)|again and again|same (?:problem|error|alert)|most (?:often|common|frequent)\w*)\b")


def _repairs(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if (_AGAIN.search(n) or re.search(r"\b(?:breaks?|broken?|fails?|goes wrong|go wrong|crash(?:es)?)\b.*\b(?:often|frequently|again|all the time|regularly|the most)\b", n)) \
            and not a.who and a.kind in ("what", "none", "yesno", "why", "howmany") and not rest(a, "repeat recurring keep happen come coming fail lab problem issue error alert warning again common "
                                                                                         "often frequent month week day recent last thing go break breaking broke broken wrong crash crashing stop stopping regularly equipment device here most time"):
        return L.repeating(ctx.db, ctx.now) if ctx.staff else None
    if ctx.staff and a.thing is not None and re.search(r"\bimprov\w*\b|\boptimi[sz]\w*\b|\bmake .*\b(?:better|faster|more reliable|run better)\b|\bbetter\b|\btake care of\b|\brecords? suggest\w*\b|\bmaintain\b", n) \
            and a.kind in ("how", "what", "none", "yesno") and not a.lab and not rest(a, "improve improving improvement optimise optimize make better faster more reliable run take care record suggest maintain do can should device robot work working condition use"):
        return L.advice(ctx.db, a.thing, ctx.now)
    if ctx.staff and a.kind == "who" and re.search(r"\bwho (?:works?|is working|fix(?:es)?|is fixing|repairs?|is repairing|looks after|is responsible|takes? care|is assigned|handles?|is handling)\b", n) and re.search(r"\b(?:faults?|issues?|problems?|tickets?|repairs|defects?)\b", n) \
            and not a.things and not a.assets and not rest(a, "work fix repair look after responsible take care assign assigned handle fault issue problem ticket defect open unresolved current active all new now for of to on lab"):
        return L.who_repairs(ctx.db, ctx.now, a.lab)
    if ctx.staff and re.search(r"\b(?:alerts?|alarms?|warnings?)\b", n) and re.search(r"\b(?:faults?|issues?|problems?|tickets?|repairs?|defects?)\b", n) and a.kind in ("what", "yesno", "none", "howmany") and not a.things and not _COND.search(n) \
            and not re.search(r"\b(?:mean|means|difference|differ)\b", n) and not rest(a, "alert alarm warning fault issue problem ticket repair defect open unresolved active current new now any there list show many and or lab have we right moment resolve resolved solve solved"):
        return L.together(L.open_alerts(ctx.db, ctx.now, a.lab), L.open_issues(ctx.db, ctx.now, a.lab))
    if not _BROKEN.search(n) or not ctx.staff or a.kind in ("how", "happens", "howoften", "howlong", "who") or _COND.search(n) or re.search(r"\bwhat (?:do|should|can|must) (?:i|we) do\b", n):
        return None
    done = bool(re.search(r"\b(?:repaired|fixed|solved|resolved|done|finished)\b", n)) and a.kind == "yesno"
    allowed = ("broken defect faulty damaged repair fix issue problem fault ticket maintenance wrong open now current any lab robotics critical urgent severe pending report reported list show many what is "
               "there known solve solved done finished have already equipment device thing work title name detail top give need schedule scheduled plan planned due week "
               "unsolved unresolved unfixed unrepaired outstanding remaining request")
    target = entities.of_asset(a.assets[0]) if a.assets else a.thing
    if target is not None and a.kind in ("yesno", "what", "none", "when", "howmany") and not rest(a, allowed + " item"):
        p = L.issues_about(ctx.db, target, a.text, ctx.now, done=done)
        p = p if done else L.wrong_with(ctx.db, target, ctx.now, p)
        if p is not None:
            return p
        st = L.status(ctx.db, target, ctx.now) if target.asset is None else None
        lead = f"No problem is reported for {_name(target)}."
        if st is None:
            return Part(lead, "maintenance_current_issue", followup="How do I report a fault?", sources=[P.src(L.ISSUES, ctx.now)], as_of=ctx.now, limits=["Only reported problems are known here."], subject=target.id)
        st.text, st.intent = f"{lead} {st.text}", "maintenance_current_issue"
        st.sources.insert(0, P.src(L.ISSUES, ctx.now))
        return st
    if a.kind == "why" or target is not None:
        return None
    if not rest(a, allowed):
        return L.open_issues(ctx.db, ctx.now, a.lab, critical=bool(re.search(r"\b(?:critical|urgent|severe)\b", n)))
    return None


def _gpu(ctx: Ctx, a: Ask) -> Optional[Part]:
    n = a.n
    if not ctx.staff or (re.search(r"\bphone scan\b", n) and not a.now_word):
        return None
    state = re.search(r"\b(?:is|are|does|do|can|how much|which|what|where)\b", n) is not None
    allowed = ("gpu cpu camera assistant model use using run running now current currently analyse analysing busy free memory much available off on live state status answer language ai work working "
               "phone scan right moment processor load left mb gb slow fast")
    if re.search(r"\bgpu\b|\bcpu\b", n) and state and a.kind not in ("why", "happens", "howoften", "howgood") and (a.now_word or a.kind in ("yesno", "howmany", "none")) \
            and not re.search(r"\b(?:if|when|while|without|should|must|always|never|ever|need|priority|first|shared?|together|same time)\b", n) and not rest(a, allowed):
        return L.gpu(ctx.db, a.text, ctx.now)
    if any(t.type == "camera" for t in a.things) and re.search(r"\b(?:slow|lag\w*|delay\w*|fps|frame rate|pictures? per second)\b", n) and a.kind in ("why", "what", "howfast", "yesno", "howmany", "none") \
            and not rest(a, allowed + " lag delay fps frame rate picture second per"):
        return L.gpu(ctx.db, a.text, ctx.now)
    return None


def _staff_only(ctx: Ctx, a: Ask) -> Optional[Part]:
    """A student asks for the alerts, the repairs or the refused entries of the lab: say so, instead of "nothing found"."""
    if ctx.staff or a.who or _COND.search(a.n) or a.kind in ("how", "why", "happens", "howoften", "howlong", "howfast", "howgood") or not re.search(
            r"\b(?:alerts?|alarms?|warnings?|incidents?|problems?|issues?|repairs?|faults?|tickets?|refused|denied|rejected|repeat\w*|recurr\w*|keeps? (?:on )?(?:happening|coming|failing|breaking|going wrong))\b", a.n):
        return None
    if re.search(r"\bmy\b|\b(?:mean|means|difference|types?|kinds?|gets?|receives?|send|sent)\b", a.n) or rest(
            a, _W_STATUS + " alert alarm warning incident problem issue repair fault ticket refused denied rejected repeat repeating recurring keep happen happening come coming fail failing open active unresolved unsolved "
               "unfixed unrepaired outstanding remaining request damage "
               "many list show report reported lab robotics entry entries door today yesterday week month last recent latest critical urgent there this again people person new important look at see check know about need should "
               "break breaking wrong go going i"):
        return None
    return Part("The alerts, repairs and refused entries of the lab are shown to staff only. Problems that you reported yourself are on your Maintenance page.", "security_and_permissions",
                domain="none", route=CANNOT, state="unknown", link={"label": "Open Maintenance", "to": "/issues"})


_OVERVIEW = re.compile(r"\b(?:is|are) (?:everything|all|the lab|the system|all systems?|the portal|things) (?:ok|okay|fine|working|good|in order|alright|normal|running|healthy)\b"
                       r"|\b(?:what|anything|does anything|is there anything) (?:needs?|need) (?:my |our )?(?:attention|a look|checking|fixing)\b|\banything (?:wrong|unusual|to check)\b"
                       r"|\b(?:anything|something) (?:(?:i|we) (?:should|must|need to|have to|ought to) (?:know|check|do|look at|see|worry|be worried|care|be aware|pay attention)|to (?:worry|be worried|care) about|worrying)\b"
                       r"|\b(?:do|should|must) (?:i|we) (?:have to |need to )?(?:worry|be worried)\b|\bwhat (?:should|must|do) (?:i|we) (?:have to |need to )?(?:know|check) (?:today|now|right now|first)\b"
                       r"|^what (?:should|must|do|can) (?:i|we) (?:have to |need to )?do (?:next|first|now|today)$"
                       r"|\b(?:status|state|overview|summary|health) of (?:the )?(?:lab|system|robotics lab|everything)\b|\bhow is the (?:lab|system)(?: doing)?$")


_CLOCK_Q = re.compile(r"^(?:please )?(?:tell|give|show) me (?:the )?(?:current |exact )?(?:time|date)(?: (?:and|now|please|date|time))*$|^(?:(?:please|and|so) )*(?:(?:what|which) (?:is the )?(?:time|day|date|weekday)|when) (?:is it|is today|(?:do )?we have)?(?: today| now| right now| in the lab)*$|^(?:what is )?(?:the )?(?:current |today's )(?:time|date|day)(?: (?:on|in|of) (?:the |this )?(?:system|portal|lab|server))?$")


def _general(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Is everything OK?', 'What time is it?'"""
    if re.search(r"(?i)\b(?:time|date|day)\b", a.text) and _CLOCK_Q.search(a.n):
        return L.clock(ctx.now)
    if re.search(r"\b(?:model|llm)\b", a.n) and a.kind in ("what", "who", "none", "yesno") and not a.things and not a.who and re.search(r"\b(?:ai|llm|language|assistant|you|chat\w*|answers?|portal)\b", a.n) \
            and not rest(a, "model language ai llm assistant chat use using used run running answer question portal local small name current now work kind type local laptop write behind lab data project knowledge"):
        return L.model(ctx.now)
    if ctx.staff and re.search(r"\b(?:status|state|overview|summary) of (?:the )?(?:[\w&]+ ){0,3}(?:lab|system)\b|\bhow is the (?:[\w&]+ ){0,2}lab(?: doing)?(?: now| right now| today)?$", a.n) and not a.things \
            and not re.search(r"\b(?:yesterday|last (?:week|month|night)|(?:the|this) (?:week|month))\b", a.n) and not rest(a, "status state overview summary lab system now short current give show brief quick moment today do please"):
        return L.summary_now(ctx.db, ctx.now, a.lab)
    if re.search(r"\bwhat is (?:happening|going on|new|up)\b", a.n) and a.kind == "what" and not a.things and not a.who \
            and not rest(a, "happening going new up on lab robotics room now current moment today there here inside portal system"):
        return L.summary_now(ctx.db, ctx.now, a.lab) if ctx.staff else P.inside_count(ctx.db, ctx.now, a.lab)
    if ctx.staff and _OVERVIEW.search(a.n) and not a.things and not re.search(r"\b(?:yesterday|last (?:week|month|night)|the (?:week|month))\b", a.n):
        return L.overview(ctx.db, ctx.now, a.lab, ok=bool(re.search(r"\b(?:is|are) (?:everything|all|the lab|the system|all systems?|the portal|things)\b", a.n)))
    return None
