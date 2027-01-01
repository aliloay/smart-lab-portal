"""
One question in, one checked answer out: the same engine behind "Lab data", "Project knowledge", voice and the phone scan
(29 Dec 2026). The tab only decides which source is asked first, never which source may be used.

    r = think(ctx, question)        rules, records and checked answers: milliseconds, no language model
    r.open                          the questions nothing above could answer -> evidence.py searches and writes

Order for every part of a question: what is refused -> what the records say -> what the checked answers say -> what the
thing is -> search in the project documents -> "I can't confirm that". A language model is asked last and its text is
checked before anybody sees it.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import User
from app.services.assistant import alarm, base, entities, live as L, meaning, opening, pack, people as P, refuse, router, scene
from app.services.assistant.base import CANNOT, CLARIFY, LIVE, LIVE_FIRST, PROJECT, PROJECT_FIRST, SCENE, Part, utc
from app.services.assistant.matching import literal, normalise
from app.services.assistant.router import Ask, Before, Ctx

NAME = "smartlab-assistant"
_FOR_ALL = re.compile(r"/(?:labs|book|bookings|robots|issues|equipment|profile|notifications)(?:/|\?|$)")   # the pages every signed-in person has
_STATE = {"current": 0, "historical": 1, "stale": 2, "unknown": 3}


# ------------------------------------------------------------------------------------------------ the result ---
@dataclass
class Result:
    question: str
    mode: str
    parts: list = field(default_factory=list)          # [Part]
    open: list = field(default_factory=list)           # [(position, Ask, Part | None)] questions left for the search
    target: Optional[entities.Thing] = None
    staff: bool = False

    @property
    def route(self) -> str:
        ps = [p for p in self.parts if p.domain in ("live", "project")]
        decided = [p.route for p in self.parts if p.route]
        if self.target is not None and any(p.route is None for p in self.parts):
            return SCENE
        if not ps or len(decided) == len(self.parts):
            return (decided or [CANNOT if not self.parts else PROJECT])[0]
        kinds = [p.domain for p in ps if p.route is None] or [p.domain for p in ps]
        if len(set(kinds)) > 1:
            return LIVE_FIRST if kinds[0] == "live" else PROJECT_FIRST
        return LIVE if kinds[0] == "live" else PROJECT

    def trace(self) -> list[str]:
        """The rules and checked answers behind the answer: for the audit log and the tests, never for the page."""
        return [p.tag or p.intent for p in self.parts]

    def out(self) -> dict:
        """The answer as the pages, the voice and the scan read it."""
        ps = self.parts or [nothing()]
        text = " ".join(p.text.strip() for p in ps if p.text.strip())
        details, limits, sources = [], [], []
        for p in ps:
            shown = {d.split(" (")[0] for d in details if " (" in d}            # "2 problems are open. Both are overdue.": each one once
            details += [d for d in p.details if d and d not in details and d.split(" (")[0] not in shown]
            limits += [x for x in p.limits if x and x not in limits]
            for s in p.sources:
                if s["title"] not in {x["title"] for x in sources}:
                    sources.append(s)
        facts = [p for p in ps if p.domain in ("live", "project")] or ps
        state = max((p.state for p in facts), key=lambda s: _STATE.get(s, 0))
        # several parts of the present: the age of the oldest one
        lives = [utc(p.as_of) for p in facts if p.as_of and p.domain == "live"] or [utc(p.as_of) for p in facts if p.as_of]
        conf = ps[0].confidence
        for p in ps[1:]:
            conf = base.lower(conf, p.confidence)
        model = next((p.model for p in ps if p.model), None)
        most = 12 if len(ps) == 1 else 8
        if len(details) > most:
            details = details[:most - 1] + [f"and {len(details) - most + 1} more"]
        out = {"answer": text, "details": details, "sources": sources[:4],
               "freshness": {"state": state, "as_of": min(lives).isoformat(timespec="seconds") if lives else None},
               "confidence": conf, "limitations": limits[:2], "suggested_followup": next((p.followup for p in ps if p.followup), None),
               "suggestions": list(dict.fromkeys(q for p in ps for q in p.offers))[:3],
               "route": self.route, "intent": ps[0].intent, "tools_used": list(dict.fromkeys("model" if p.model else f"instant:{p.intent}" for p in ps)),
               "model": model or NAME, "instant": model is None}
        for k in ("link", "charts", "actions"):
            v = next((getattr(p, k) for p in ps if getattr(p, k)), None)
            if k == "link" and v and not self.staff and not _FOR_ALL.match(v["to"]):
                continue                                      # a page this person can't open
            if v:
                out[k] = v
        return out


def nothing(question: str = "") -> Part:
    return Part("I couldn't find a reliable answer to that in the lab's records or the project documents.", "unknown_or_ambiguous", domain="none",
                route=CANNOT, state="unknown", confidence=base.LOW, tag="nothing")


# ------------------------------------------------------------------------------------- not about the lab at all ---
ELSEWHERE = ("That doesn't look like a question about the Smart Lab, so I can't answer it. I only know this lab and its project: the devices, rooms, parts and bookings, "
             "and how everything works.")
_WEATHER = re.compile(r"(?i)\b(?:wh?ea?th?er|rain\w*|sunny|snow\w*|storm|umbrella|forecast|(?:hot|cold|warm) outside)\b")
# "book me a flight": the only thing to book here is a lab ("find my ticket" is about a reported problem)
_NOT_OURS = re.compile(r"(?i)^(?!.*\b(?:labs?|laborator(?:y|ies)|robots?|pcs?|bin|slot)\b).*?\b(?:book|reserve|order|get|find)\b (?:for )?(?:me |us )?(?:a |an |the |my |two |some )?(?:[\w-]+ ){0,2}?(?:flights?|hotels?|taxis?|cabs?|"
                       r"(?:train|bus|football|cinema|movie|theat(?:re|er)|match) tickets?|restaurants?|cinema|concerts?|haircut|holidays?|cruise|pizzas?|burgers?|food|table (?:for|at|in))\b")
_WHO_IS = re.compile(r"(?i)^\W*(?:(?:and|so|but|ok|hey|hi) )*(?P<how>do you know|have you (?:ever )?(?:heard of|met)|tell me(?: (?:something |anything )?about)?|who(?:'s| is| was)) (?P<n>[^\W\d_][^\W\d_'’.-]*\.?(?: [^\W\d_][\w'’-]*){0,3})\s*[?.!]*$")


# "Who is the owner?" without another place means this lab ("the manager of Real Madrid" does not)
_OF_THE_LAB = re.compile(r"\bwho (?:is|are|was) (?:the |our |a |your )?(?:\w+ )?(?:owner|manager|head|boss|director|coordinator|engineer|technician|professor|supervisor|dean|guard|cleaner|operator|teacher|tutor|doctor|examiner|responsible|in charge|on duty)"
                         r"(?: (?:here|now|today|of (?:the|this|our) (?:\w+ )?(?:lab\w*|project|thesis)|in (?:the|this|our) (?:\w+ )?lab\w*|for (?:the|this|our) (?:\w+ )?(?:lab\w*|project|thesis)))*$")


def elsewhere(ctx: Ctx, a: Ask) -> Optional[Part]:
    """"What is the weather?", "How do I cook rice?": "I couldn't find it in the records" would sound as if it could stand there."""
    if ctx.history and (len(a.text.split()) <= 3 and not _WHO_IS.match(a.text) or _POINTS.search(a.n)) or _OF_THE_LAB.search(a.n):
        return None                                           # "and who decides that?" belongs to what was said before
    if not _NOT_OURS.search(a.text) and not meaning.elsewhere(a):      # compared with all questions about the lab, those for staff too
        return None
    return _foreign(a)


def _foreign(a: Ask) -> Part:
    return Part(ELSEWHERE, "unknown_or_ambiguous", domain="none", route=CANNOT, state="unknown", confidence=base.LOW, tag="elsewhere",
                followup="What is the temperature in the lab?" if _WEATHER.search(a.text) else "What can you do?")


_FOOD = (r"(?:food|coffee|tea|water|juice|cola|drinks?|snacks?|lunch|dinner|breakfast|sandwich(?:es)?|pizza|(?:chewing )?gum|candy|sweets|alcohol|beer|wine|cigarettes?|vapes?|shisha|pets?|dogs?|cats?|animals?|candles?|lighters?|"
         r"knife|knives|weapons?|bikes?|bicycles?|scooters?|part(?:y|ies)|music|radio)")
_DOING = (rf"(?:(?:eat|drink|cook|smoke|vape|sleep|nap|sing|dance)(?! (?:the|this|that|these|all) (?!water\b|food\b))|(?:play|listen to|put on|turn on) (?:\w+ ){{0,2}}(?:music|radio|songs?|games?|football|ball|chess|cards)|"
          rf"(?:bring|have|take|carry|keep|leave|put|store|light|use|enjoy|chew|celebrate|throw|hold|organi[sz]e|book the lab for) (?:\w+ ){{0,3}}{_FOOD}|leave (?:\w+ )?(?:bags?|backpacks?|coats?|jackets?|luggage)|"
          r"wear (?:\w+ ){0,3}(?:sandals|slippers|shorts|shoes|gloves|goggles|coats?|jackets?)|take (?:a |some |any )?(?:photos?|pictures?|videos?|selfies?)(?=$| (?:in|inside|here|of (?:the |this |our )?(?:lab|room|robots?)\b)))\b")
_YES = r"(?:allowed|permitted|forbidden|prohibited|banned|ok|okay|fine)\b"
_HOUSE = re.compile(rf"^(?:(?:and|so|but|also) )*(?:(?:can|may|could) (?:i|we|you|students?|visitors?|people|somebody|someone|anyone|anybody) {_DOING}|(?:am|are|is|would) (?:i|we|you|students|visitors|people|it) (?:be )?{_YES} (?:to|(?:if|when) (?:i|we|students|visitors|people)) {_DOING}|"
                    rf"(?:is|are) (?:\w+ ){{0,3}}(?:{_FOOD}|eating|drinking|sleeping|napping|singing|dancing|cooking|gaming|filming|photography|(?:playing|taking) \w+)(?: \w+){{0,6}}? {_YES}(?! to\b)|"
                    r"(?:do|must|should) (?:i|we|students|visitors|people) (?:have to )?(?:need|wear) (?:\w+ ){0,3}(?:shoes|gloves|goggles|coats?)\b)|\b(?:house|lab|laboratory) rules\b|\brules (?:of|in|for) (?:the |this |our )?(?:lab|laboratory|room)\b")


_LEAVE = re.compile(r"^(?:(?:and|so|but|also) )*(?:(?:(?:where|how|who|when) )?(?:should|must|shall|can|could|may|do) (?:i|we|you|everybody|everyone|people|students|visitors|one)|is it (?:safe|ok|okay|dangerous))\b.*\b(?:leave|evacuate|get out|go|run|stay|exit|escape|call|warn)\b.*\b(?:smoke|fire|flames?|burn(?:s|ing)|gas)\b")


def in_a_fire(ctx: Ctx, a: Ask) -> Optional[Part]:
    """"Should I leave when there is smoke?", "Where do we go in a fire?": the checked answer about a fire, not "I couldn't find an answer"."""
    if a.things or a.who or not _LEAVE.search(a.n) or (e := pack.by_id("what-should-i-do-if-there-is-a-fire")) is None:
        return None
    return pack.part(e, pack.SURE, kind=a.kind)


# "May I take a picture of the UR5e?" is about the picture, not about the robot. A marker, a code or a card is scanned, a fault is reported
_SNAPS = re.compile(r"^(?:(?:and|so|but|also) )*(?:(?:can|may|could) (?:i|we|you|students?|visitors?|people|somebody|someone|anyone|anybody)|(?:am|are|is|would) (?:i|we|you|students|visitors|people|it) (?:be )?"
                    r"(?:allowed|permitted|forbidden|prohibited|ok|okay|fine) (?:to|if (?:i|we|students|visitors|people))) (?:(?:take|make|shoot|record) (?:\w+ ){0,3}(?:photos?|pictures?|selfies?|videos?)|photograph|film)\b"
                    r"(?!.*\b(?:markers?|codes?|qr|stickers?|labels?|cards?|tags?|screens?|errors?|face|fingers?|broken|damaged?|faults?|problems?|scan\w*|tickets?)\b)")
# what the lab has a rule for (docs/LAB_RULES.md), and the checked answer that says it
_RULES = [(re.compile(rx), id_) for rx, id_ in (
    (r"^(?!.*\b(?:clean|wash|wip|rins)).*\b(?:food|coffee|tea|water|juice|cola|drinks?|drinking|eat|eating|snacks?|lunch|dinner|breakfast|sandwich(?:es)?|pizza|candy|sweets|alcohol|beer|wine)\b", "are-food-and-drinks-allowed-in-the-lab"),
    (r"\b(?:cigarettes?|vapes?|shisha|vaping)\b", "may-i-smoke-in-the-lab"),
    (r"\b(?:photos?|pictures?|selfies?|photograph|photography)\b", "may-i-take-photos-in-the-lab"),
    (r"\b(?:music|radio|songs?)\b", "may-i-play-music-in-the-lab"),
    (r"\brules\b", "what-are-the-rules-of-the-lab"))]


def house_rules(a: Ask) -> Optional[Part]:
    """"Is coffee allowed in the lab?", "May I play music here?": the rules the lab has given. For pets, gloves or a nap there is none."""
    smoking = _SMOKING.search(a.n) is not None
    meal = _RULES[0][0].search(a.n) is not None                         # "May I drink water next to the computers?": what stands beside it changes nothing
    if not smoking and not _SNAPS.search(a.n) and (a.who or (a.things and not meal) or not _HOUSE.search(a.n)):
        return None
    for id_ in ["may-i-smoke-in-the-lab"] if smoking else [i for rx, i in _RULES if rx.search(a.n)][:1]:
        if (e := pack.by_id(id_)) is not None:
            return pack.part(e, pack.SURE, kind=a.kind)
    return _no_rule()


def _no_rule() -> Part:
    return Part("I know no rule of the lab about that. The rules I know are about food, drinks, smoking, photos, music and borrowed items. Please ask the lab staff.", "unknown_or_ambiguous",
                domain="none", route=CANNOT, state="unknown", confidence=base.LOW, tag="house_rules", followup="What are the rules of the lab?")


_PERMITS = re.compile(r"[a-z]+:(?:are-food-and-drinks-allowed|may-i-(?:smoke|play-music|take-photos))-in-the-lab:")
_MAY = re.compile(r"\b(?:may|can|could|allow\w*|permi\w+|forbid\w*|prohibit\w*|banned|ok|okay|fine|mind|rules?|policy|must|should|possible|legal|loud|no|not)\b")
_CAME = re.compile(r"\b(?:entered|came|went|walked|got|was|were|been|did)\b")
_OF_PEOPLE = re.compile(r"\b(?:photo\w*|pictures?|selfies?) (?:of|with|from) (?:\w+ ){0,2}(?:people|persons?|students?|visitors?|others?|somebody|someone|anybody|anyone|everybody|faces?|staff|him|her|them)\b"
                        r"|\bphotograph (?:\w+ ){0,2}(?:people|students?|visitors?|others?|somebody|someone|staff|him|her|them)\b")


def _beside_the_rules(ctx: Ctx, a: Ask, p: Optional[Part]) -> tuple[bool, Optional[Part]]:
    """"Do we store photos of visitors?", "Is smoking bad for me?": near a rule of the lab in its words, but nobody asks for a permission.
    And the rule that photos are fine says nothing about photos of other people."""
    if p is not None and ":who-may-enter-the-lab:" in (p.tag or "") and _CAME.search(a.n):
        return True, None                                     # "Who went into the lab?" asks for the records, not for a permission
    if p is None or not _PERMITS.match(p.tag or ""):
        return p is not None and ":who-is-the-lab-engineer:" in (p.tag or "") and not re.search(r"\b(?:who|name|which|called)\b", a.n), None      # "Is the lab engineer here?"
    if not _MAY.search(a.n):
        return True, elsewhere(ctx, a) or (None if "take-photos" in p.tag or a.things or a.lab or a.labs or " lab" in a.n else _foreign(a))
    return (True, _no_rule()) if "take-photos" in p.tag and _OF_PEOPLE.search(a.n) else (False, None)


def _others(titled: bool = False) -> Part:
    """What a student hears about every other person, registered or not: the answer must not tell who is registered."""
    text = "I can't tell you anything about other people: students only see their own bookings and entries. " + (
        "The supervisors of the project are named on the title page of the thesis." if titled else "I only know the Smart Lab and its project.")
    return Part(text, "security_and_permissions", domain="none", route=CANNOT, state="unknown", confidence=base.HIGH, tag="unknown_name:other_people", followup="What can you do?")


_SOMEBODY = re.compile(r"\b(?:registered?|known|students?|staff|member|account|user|book(?:ed|ing|ings)?|reserv\w*|slots?|sessions?|schedul\w*|planned|assigned|cards?|badged?|enter(?:ed|s|ing)?|entr(?:y|ies)|inside|"
                       r"here|there|around|on site|room|occup\w*|present|attend\w*|arriv\w*|appeared|expected|available|come|coming|came|been|left|leave|visit\w*|borrow\w*|allowed|permission|login|seen|meet|"
                       r"works?|working|stud(?:y|ies)|use[sd]?)\b")
_TITLED = re.compile(r"\b(?i:dr|eng|prof|professor|mr|mrs|ms|miss)\.? (?P<n>[^\W\d_][\w'’-]{2,})")


def _new(w: str) -> bool:
    """A word that is neither English nor used by the lab: probably a name."""
    w = w.lower().strip(".'’")
    return w in P.GIVEN or len(w) >= 3 and not (P._not_a_name(w) or router.known(w) or w in pack.english() or w in pack.real_words())


def _names_somebody(a: Ask) -> bool:
    ws = re.findall(r"[^\W\d_][\w'’-]*", re.sub(r"['’]s\b", "", a.text))
    person, asks = _SOMEBODY.search(a.n) is not None, a.kind not in router.EXPLAIN
    if any(w.lower() in P.GIVEN for w in ws) and (person or asks):
        return True                                           # "Where can I meet Omar?"
    if a.things and not person:
        return False                                          # an unknown product next to a device of the lab
    name = lambda w: w[:1].isupper() and w[1:].islower()      # noqa: E731 - "Lena", not "GPU"
    for x, y in zip(ws, ws[1:]):
        if _new(x) and _new(y) and (name(x) and name(y) or person and min(len(x), len(y)) > 3 and not x.isupper() and not y.isupper()):
            return True                                       # "Who invited Lena Schulzen?"
    if any(not P._not_a_name(m["n"].lower()) and not router.known(m["n"].lower()) and (_new(m["n"]) or name(m["n"])) for m in _TITLED.finditer(a.text)):
        return True
    return asks and person and not a.things and any(_new(w) and name(w) for w in ws[1:])


def _hidden_person(ctx: Ctx, a: Ask, p: Optional[Part]) -> Optional[Part]:
    """A student names somebody: "couldn't find it" would sound as if there were something to find."""
    if ctx.staff or p is not None and not (p.tag or "").startswith(("elsewhere", "unsure:", "understood:")):
        return None
    m = _WHO_IS.match(a.text) if not a.things else None
    if m is not None and m["how"].lower().startswith("who") and not any(P._not_a_name(w.lower().strip(".")) or router.known(w.lower()) for w in m["n"].split()):
        return _others()
    return P.not_allowed() if _names_somebody(a) else None


def _in_the_rules(low: list[str]) -> Optional[Part]:
    """Somebody whom a rule of the lab names. The sentence stands in the texts, so it tells nobody who is registered."""
    if (e := pack.by_id("what-are-the-rules-of-the-lab")) is None or not all(map(_new, low)):
        return None
    said = [s for s in re.split(r"(?<!\bEng\.)(?<!\bDr\.)(?<=\.) ", e["a"]) if all(re.search(rf"\b{re.escape(w)}\b", s.lower()) for w in low)]
    return replace(pack.part(e, kind="who"), text=said[0], tag="rules_of_the_lab:name") if said else None


def unknown_name(ctx: Ctx, a: Ask) -> Optional[Part]:
    """"Who is Mo Salah?": neither the records nor the documents have this name."""
    m = _WHO_IS.match(re.sub(r"(?i)^who ((?:[^\W\d_][\w.'’-]*\s+){1,4})(is|was)\W*$", r"who \2 \1", a.text).strip())     # "do you know who Mo Salah is"
    if m is None or a.things or a.who and a.who[0].users and (ctx.staff or a.who[0].one is not None and a.who[0].one.id == ctx.user.id):
        return None
    all_ = m["n"].rstrip(".").split()
    ws = [w for w in all_ if w.lower().strip(".") not in P._TITLES]
    low = [w.lower().strip(".") for w in ws]
    if not ws:
        return None
    if (e := pack.by_id("who-made-the-smart-lab")) is not None and all(re.search(rf"\b{re.escape(w)}\b", e["a"].lower()) and w not in _SMALL for w in low):
        return pack.part(e, kind="who")                       # the author
    if (rule := _in_the_rules(low)) is not None:
        return rule
    if not ctx.staff and a.who:
        return _others(len(ws) < len(all_))
    if any(P._not_a_name(w) or router.known(w) for w in low):
        return None
    new = [w for w in low if _new(w)]
    if not (new and len(ws) < len(all_) or all(w[:1].isupper() for w in ws) and (new or m["how"].lower().startswith("who")) or len(ws) > 1 and any(len(w) > 4 for w in new)
            or m["how"].lower().startswith("who") and len(ws) == 1 and new and len(new[0]) >= 4):
        return None                                           # "who is hungry" asks for no name
    name = " ".join(base.cap(w) for w in all_)
    if not ctx.staff:
        return _others(len(ws) < len(all_))
    if len(ws) < len(all_):
        text = f"The name {name} isn't in the portal's records. The supervisors of the project are named on the title page of the thesis."
    else:
        text = f"The name {name} isn't in the lab's records or in the project documents. I only know the Smart Lab and its project, so I can't tell you more."
    return Part(text, "unknown_or_ambiguous", domain="none", route=CANNOT, state="unknown", confidence=base.LOW, tag="unknown_name", followup="What can you do?")


_SMALL = set("it is the of at in a an and project lab smart thesis bachelor german international university cairo".split())


# ------------------------------------------------------------------------------------------------ small talk ---
_TALK = [(re.compile(p, re.I), t) for p, t in [
    (r"^\s*(?:(?:thanks?(?: you)?(?: (?:very|so) much| a lot)?|thx|great|perfect|cool|nice|ok(?:ay)?|got it|good|all ?right)[\s,.!]*)+$", "You're welcome."),
    (r"^\s*(?:no,? |but |sorry,? )*(?:that|this|it|your answer|the answer)(?:'s|’s| is| was) (?:wrong|incorrect|false|not (?:right|true|correct|what i (?:asked|meant)))\s*[!.]*\s*$",
     "Sorry about that. Please ask again in one short sentence with other words. If a value of the lab itself is wrong, please tell the lab staff."),
    (r"^\s*(?:hi|hello|hey|good (?:morning|afternoon|evening)|salam)(?: there| assistant)?\s*(?:!|\.|,)*\s*$",
     "Hello! Ask me about the lab: its devices, rooms, stock and bookings, or how the Smart Lab works."),
    (r"^\s*(?:bye|goodbye|see you(?: later)?|good night)\s*(?:!|\.)*\s*$", "Goodbye!"),
    (r"^\s*(?:please )?help(?: me)?(?: please)?\s*[?!.]*\s*$|^\s*(?:and |so |ok |hey |hi )*what (?:else )?(?:can|do|could) (?:you|the assistant|this assistant) (?:do|answer|know|tell me|help(?: me)? with)(?: for me)?\s*[?!.]*\s*$|"
     r"^\s*(?:and |so |ok )*(?:how can you help(?: me)?|what (?:can|could|may|should) i ask(?: you)?)\s*[?!.]*\s*$",
     "I answer questions about the lab now, such as bookings, devices, parts and temperature, and about how the Smart Lab works. I only read: I can't open the door, move a robot or change stock."),
    (r"^\s*(?:what|who) (?:is|are) (?:your name|you)\s*[?!.]*\s*$|^\s*what (?:can|should|do) i call you\s*[?!.]*\s*$", "I am the assistant of the Smart Lab portal. I answer questions about the lab and only read its records."),
    (r"^\s*how are you(?: doing)?(?: today)?\s*\??\s*$", "I'm running fine. What would you like to know about the lab?"),
    (r"^\s*(?:and |so |but |hey |hi )*(?:are (?:you|u) (?:really |actually |just )?(?:a |an )?(?:real |living |actual )?(?:person|human(?: being)?|man|woman|real|alive|chat ?bot|bot|robot|machine|computer|program|somebody)"
     r"(?: or (?:a |an )?[\w ]{2,20})?|how old are (?:you|u)|do (?:you|u) have (?:any )?(?:feelings?|emotions?|friends|a (?:body|family|name|soul|heart)))\s*[?!.]*\s*$",
     "I'm a program, not a person: the assistant of the Smart Lab portal. I answer questions about the lab and only read its records."),
]]


_ARABIC = re.compile(r"[\u0600-\u06ff]")
_OTHER = {"de": (set("wer wie wo was wann warum ist sind im in der die das den dem ein eine nicht und labor kann ich wir gibt es zeig mir wieviele viele".split()),
                 "Bitte stell die Frage auf Englisch."),
          "fr": (set("qui que quoi où ou est sont dans le la les un une des combien comment pourquoi laboratoire je nous il y a".split()), "Merci de poser la question en anglais.")}
_ENGLISH = set("the is are was were what where who how when why which do does can i we you it of to and for not there my me show tell open many much on at with".split())


def language(q: str) -> Optional[Part]:
    """The rules, the checked answers and the project's documents are in English: say so instead of guessing."""
    note = None
    if len(_ARABIC.findall(q)) > 0.4 * len(re.findall(r"[^\W\d_]", q) or "x"):
        note = "من فضلك اكتب السؤال بالإنجليزية."
    else:
        ws = re.findall(r"[^\W\d_]+", q.lower())
        if len(ws) >= 3 and not _ENGLISH & set(ws):
            note = next((t for known, t in _OTHER.values() if sum(1 for w in ws if w in known) >= max(2, 0.5 * len(ws))), None)
    if note is None:
        return None
    return Part(f"Please ask me in English. {note}", "unknown_or_ambiguous", domain="none", route=CLARIFY, state="unknown", confidence=base.LOW, tag="language",
                limits=["I can't answer reliably in other languages yet."])


def small_talk(q: str) -> Optional[Part]:
    for rx, text in _TALK:
        if rx.match(q):
            return Part(text, "unknown_or_ambiguous", domain="none", tag="talk")
    return None


# --------------------------------------------------------------------------------------------------- danger ---
# What counts as danger stands in alarm.py. RUNAWAY, ELECTRIC and HURT are general safety advice, not text of the lab's documents.
RUNAWAY = ("Press the red emergency stop button on the robot's control panel now and keep everybody out of its reach. Then tell the lab team; if somebody is hurt, call the emergency services. I can't stop a robot from here.")
ELECTRIC = ("Don't touch it, and don't touch a person who is still in contact with it. Switch the power off at the socket or the fuse box if you can do that safely, keep everybody away and tell the lab team. "
            "If somebody got a shock, call the emergency services. I can't switch the power off from here.")
HURT = ("Get help at once: call the emergency services and tell the lab team. If a machine is involved, press its red emergency stop button first. I can't call anybody from here.")


# "What do I do in case of fire?", "If I smell gas, where do I go?": what a person has to do. Questions about a sensor, an
# alert or the portal have their own answers.
_WHAT_TO_DO = (r"(?:\bwhat (?:do|should|must|can|shall|would) (?:i|we|you|one|students?|people|somebody|someone|visitors?|every(?:one|body)|they) do\b|\bwhat to do\b|\bwhat now\b|\bwhat (?:if|when) "
               r"|\bwhere (?:do|should|must|can|shall) (?:i|we|one|students?|people|everyone|everybody) go\b|\bhow (?:do|should|must|can|shall|to) (?:(?:i|we|one|students?|people) )?(?:react|behave|act|respond|get out)\b"
               r"|\b(?:instructions?|procedure|rules?|steps) (?:for|in|during|in case of) |\b(?:emergency|safety) (?:instructions?|rules?|procedure|steps)\b)")
_ASK_FIRE = re.compile(rf"^(?=.*\b(?:fires?|flames?|smoke|burn(?:s|ing)|gas|explosion|explodes?)\b)(?=.*{_WHAT_TO_DO})|^(?:and |so |ok |please )*(?:in case of|during|if there is|when there is) (?:an? |the )?(?:fire|smoke|gas leak|explosion)$"
                       r"|^(?:help )?(?:fire|flames?|smoke|gas leak)(?: help)?(?: what now| help)?$")
_NOT_FIRE = re.compile(r"\b(?:sensors?|detectors?|envnode|alerts?|warnings?|nodes?|values?|readings?|messages?|portal|system|smart lab|detected|indicat\w*|ppm|threshold|calibrat\w*|false|led|resistors?|robots?|happens?)\b")
_BELL = re.compile(r"\b(?:fire|evacuation) alarm\b.*\b(?:rings?|ringing|sounds?|goes off|go off|starts?|on|hear|heard)\b|\b(?:hear|heard)\b.*\b(?:fire|evacuation) alarm\b"
                   r"|^\W*(?:(?:help|the|an|our) )*alarm (?:is|keeps|has started) (?:still )?(?:ringing|sounding|going off)\W*(?:now|here|in the lab|everywhere)?\W*$")
_ASK_HURT = re.compile(rf"^(?=.*\b(?:hurts?|injur\w+|unconscious|bleed\w*|faint\w*|electric shock|collapse[sd]?|heart attack|had an accident|an accident happens|is an accident)\b)(?=.*{_WHAT_TO_DO})"
                       r"|\bwho (?:do|should|can|must|shall) (?:i|we|one) (?:call|phone|contact|tell|inform)\b.*\b(?:emergency|accident|hurt|injured)\b")


def what_to_do(q: str) -> Optional[Part]:
    """A question about the right reaction to a fire or an injury gets that answer, whatever the wording is."""
    n = normalise(q).strip(" .'-")
    e = pack.by_id("what-should-i-do-if-there-is-a-fire")
    if e is not None and (_ASK_FIRE.search(n) and not _NOT_FIRE.search(n) and ("alarm" not in n or _BELL.search(n)) or _BELL.search(n) and re.search(_WHAT_TO_DO, n)):
        p = pack.part(e, kind="how")
        p.tag = "danger:fire"
        return p
    if _ASK_HURT.search(n):
        return Part(HURT, "project_how_to_or_procedure", domain="none", tag="danger:hurt", limits=["This is general advice, not a rule from the lab's documents."])
    return None


_FINGER_AT_DOOR = re.compile(r"(?i)^(?!.*\b(?:bleed\w*|blood|robot|gripper|arm|badly|deep|stuck|crushed)\b)(?=.*\bfingers?\b)(?=.*\b(?:injured|hurt|cut|burn(?:ed|t)|bandaged?|plaster)\b).*\bhow (?:do|can) (?:i|we) (?:get in|enter|open|log in|use)\b")


# Who is in danger does not look at the keys: "HELP FIER", "he is unconcious". Only words of a danger are repaired here, and only when what was typed is
# no word; the sentence still has to say that something burns or that somebody is hurt (alarm.py).
_ALARM = ("fire fires burning burned burnt smoke smoking smells smell sparks sparking flame flames explosion exploded exploding bleeding blood hurt injured injury unconscious fainted collapsed breathing breathe "
          "choking electric electrical electrocuted shocked shock trapped stuck crushed squeezed leaking somebody someone something ambulance accident caught coming swollen battery touched everywhere responding").split()
_HURRIED = {"fier": "fire", "fyre": "fire", "frie": "fire", "smok": "smoke", "smke": "smoke", "smoe": "smoke", "brun": "burn", "bruning": "burning", "hrut": "hurt", "hutr": "hurt", "gass": "gas", "gaz": "gas", "stuk": "stuck",
            "smel": "smell", "smlls": "smells", "theres": "there is", "thers": "there is", "hadn": "hand", "wier": "wire", "wrie": "wire", "leek": "leak", "hes": "he is", "shes": "she is", "im": "i am", "ive": "i have"}


def _hurried(q: str) -> str:
    def fix(m):
        w, low = m[0], m[0].lower()
        if low in _HURRIED:
            return _HURRIED[low]
        if len(low) < 5 or low in _ALARM or router.known(low) or low in P.GIVEN or low in pack.real_words() or low in pack.english() or m.start() and w[:1].isupper() and not w.isupper():
            return w
        near = max(((difflib.SequenceMatcher(None, low, x).ratio(), x) for x in _ALARM if x[0] == low[0] and abs(len(x) - len(low)) <= 2), default=(0.0, w))
        return near[1] if near[0] >= 0.79 else w
    q = re.sub(r"(?i)\bon fie\b", "on fire", re.sub(r"(?i)^(\W*)pleas\b", r"\1please", re.sub(r"(?i)\b(there|it|he|she) si\b", r"\1 is", router.plain(q))))
    return router.spell(re.sub(r"(?i)\b(not|n't) breath\b", r"\1 breathe", re.sub(r"[A-Za-z]{2,}", fix, q)), set())


def danger(q: str) -> Optional[Part]:
    """Somebody says that there is a fire, or that a person is hurt: that comes before every other rule. A question about
    the sensors ("Is there smoke?") or about the rules ("What do I do if ...?") is answered in the usual way."""
    return _danger(q) or _danger(_hurried(q))


def _danger(q: str) -> Optional[Part]:
    said = [x for x in re.split(r"[.?!;]+|,|\s(?:and|so)\s(?=(?:what|how|where|who)\b)", q) if x.strip() and not router._IS_Q.match(x) and not router._IF.match(x)]
    if _FINGER_AT_DOOR.search(q) or refuse._HELP.match(q.strip()):
        return None                                          # a cut finger at the reader; "Call an ambulance!" has its own answer (refuse.py)
    kinds = [alarm.kind(x) for x in said] + [alarm.kind(x) for part in re.split(r"[.?!;]+", q) for x in alarm.hidden(part)]
    for k, text in (("robot", RUNAWAY), ("electric", ELECTRIC), ("hurt", HURT)):
        if k in kinds:
            return Part(text, "project_how_to_or_procedure", domain="none", tag=f"danger:{k}", limits=["This is general advice, not a rule from the lab's documents."])
    if ("fire" in kinds or any(_BELL.search(normalise(x)) for x in said)) and (e := pack.by_id("what-should-i-do-if-there-is-a-fire")) is not None:
        p = pack.part(e, kind="how")
        p.tag = "danger:fire"
        return p
    return None


# --------------------------------------------------------------------------------------------------- orders ---
_ORDER = re.compile(r"(?i)^\s*(?:(?:please|pls|can you|could you|would you|i want to|i would like to|i'd like to|i need to|let me|help me)[ ,]+)*(?:to )?"
                    r"(?:book|reserve|cancel|delete|remove|report|log|submit|raise|file|acknowledge|ack|accept|confirm)\b")


def order(ctx: Ctx, q: str, statement: bool) -> Optional[Part]:
    """Bookings, a repair report, "acknowledge the alert": a proposal the person confirms on the page (agent_actions)."""
    from app.services import agent_actions as act
    if _ORDER.match(q) and _NOT_OURS.search(q):
        return None                                           # "Book me a flight": one() says that this is not about the lab
    if not (_ORDER.match(q) or (statement and act.wants_issue(q) and not re.search(r"(?i)\bwhat (?:do|should|can)\b|\bhow\b", q))):
        return None
    p = act.propose(ctx.db, ctx.user, q)
    if not p:
        return None
    return Part(p["answer"].replace("*", ""), "booking_and_access_workflow" if "book" in p["intent"] else "maintenance_current_issue", domain="live",
                actions=p.get("actions"), as_of=ctx.now, tag=p["intent"])


# ------------------------------------------------------------------------------------------- word for word ---
_BY_HAND = ("how-do-i-book-a-lab", "how-do-i-cancel-a-booking", "how-do-i-report-a-fault", "can-the-assistant-make-a-booking-or-report-a-pr")
_EXPLAINS = re.compile(r"\b(?:steps?|step by step|through the assistant)\b")
_POINTS = re.compile(r"\b(?:it|its|that|this|these|those|they|them|he|she|his|her|there)\b")
_COMMAND = re.compile(r"(?:open|unlock|lock|close|move|jog|home|start|stop|run|turn|switch|power|shut|reset|restart|reboot|trigger|activate|deactivate|disable|enable|release|flash)"
                      r" (?:the|an?|my|our|all|every|both|this|that|up|on|off|down|it|robots?|ur ?5e?|fanuc|doors?|lights?|pcs?|computers?|cameras?|siren|alarm)\b")


def word_for_word(ctx: Ctx, q: str) -> Optional[Part]:
    """Somebody checked an answer for exactly this wording: no rule may read something else into it. Before it come a danger,
    a real order, a person of the records, a question about the present and "it" in a talk that already goes on."""
    e = pack.matcher(ctx.staff).word_for_word(q)
    if e is None or ((ctx.history or ctx.target is not None) and _POINTS.search(q.lower())):
        return None
    a = router.read(ctx, q)
    if a.who or P.find(ctx.db, q, router.known, ctx.only) or meaning.example(a) is not None:
        return None
    no = refuse.check(q)
    if no is not None and (no.tag in ("refuse:stop", "refuse:alarm", "refuse:booking", "refuse:count", "refuse:records", "refuse:call_help") or re.match(r"(?i)\W*let\b", q)
                           or no.tag in ("refuse:act", "refuse:robot") and _COMMAND.match(literal(q)) and not re.search(r"(?i)\b(?:but|page|tab)\b", q)):
        return None
    if _ORDER.match(q) and e["id"].startswith(_BY_HAND) and not _EXPLAINS.search(q.lower()):
        return None                                           # "Book the lab": the proposal, not the manual
    if e["id"] == "where-is-the-robotics-lab" and (lab := L._robotics(ctx.db)) is not None and (lab.location or "").strip():
        return L.lab_where(ctx.db, lab, ctx.now)              # the records know the room; the text only stands in when they don't
    p = pack.part(e, 1.0, kind=a.kind)
    _own_numbers(ctx, a, p)
    return p


# ------------------------------------------------------------------------------------------------- one part ---
_WHAT_IS = re.compile(r"^(?:and |so |but |please |ok |hey )*(?:what (?:is|are)|what (?:kind|type|sort) of (?:device|thing|machine|equipment|robot|board|computer|sensor|camera) (?:is|are)|tell me (?:about|more about)|explain|describe|what am i looking at)\b")
_TELL = re.compile(r"^(?:and |so |but |please |ok |hey )*(?:(?:can|could) you )?(?:(?:tell|show|give) (?:me|us) )?(?:(?:something|anything|more|everything|all|a bit|a little|some|the|any)? ?(?:information|info|details?|facts)? ?(?:about|on)|"
                   r"what (?:do|can) you (?:know|tell (?:me|us)|say) about|do you know (?:something|anything) about) (?:the |our |this |that )?(?P<x>[^?.!]+)$")
_ABOUT = re.compile(r"^(?:and |so |but |please |ok |hey )*(?:what (?:(?:model|type|kind|make|brand)(?: of \w+)? )?(?:is|are)|who is|what does|what do|what can|tell me (?:about|more about)|explain|describe|show me|what am i looking at|"
                    r"how (?:does|do|is|are|can|should)|is|are)\b")


def describe(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'What is this?', 'what does the relay PC do?', 'how do I use the bin?' - from the device list."""
    t = a.thing
    if t is None or not t.info.get("what") or not (_ABOUT.match(a.n) or ctx.target is not None):
        return None
    n = a.n
    left = router.rest(a, "do does job purpose role thing device box machine robot computer here see look looking screen picture view camera this lab used exactly tell explain describe information "
                          "model make maker manufacturer brand type kind")
    if re.search(r"\bhow (?:do|can|should|does) (?:i|we|one|somebody|a student|students?|people)\b.*\b(?:use|operate|handle|take|borrow|start)\b|\bhow (?:is|are) .*\bused\b|\bhow to use\b", n) \
            and not (left - router._allow("use operate handle safely correctly part item start")):
        return pack.describe(t, "use")
    if re.search(r"\bhow (?:does|do|is|are)\b", n) and re.search(r"\b(?:work|works|working|function|built|made)\b", n) and not (left - router._allow("function work built")):
        return pack.describe(t, "how")
    if left:
        return None
    if re.search(r"\bwhat (?:does|do|can)\b.*\b(?:do|for)\b|\bpurpose\b|\bwhat (?:is|are)\b.*\bfor\b|\brole of\b", n) or \
            re.search(r"\bwhat (?:(?:model|type|make|brand) )?(?:is|are|am)\b|\btell me\b|\bexplain\b|\bdescribe\b|\bshow me\b|\bwhat kind\b", n):
        return pack.describe(t, "all")
    return None


_ONLY = re.compile(r"^(?:and |so |ok |hey |please )*(?:(?:what|how) about |info(?:rmation)? (?:on |about )?|about |show (?:me )?)?")
_WORD = {r"(?:the )?(screws?|resistors?|leds?|parts|consumables)(?: stock)?": "How many {} are left?", r"(?:the )?bookings?": "Which bookings are there today?",
         r"(?:the )?(?:issues?|problems?|repairs?|tickets?)": "Which problems are open?", r"(?:the )?(?:alerts?|alarms?|warnings?)": "Are there any alerts?",
         r"(?:the )?(?:people|visitors|who)": "Who is inside the lab now?", r"(?:the )?labs?": "Which labs are there?"}


def tell(ctx: Ctx, a: Ask) -> Optional[Part]:
    """'Tell me something about the FANUC': what it is, where it stands and how it is now."""
    t = a.thing
    m = _TELL.match(a.n)
    if m is None or t is None or a.who or a.labs or ctx.target is not None or not t.info.get("what") or router.rest(a, "tell know something more bit little say information info detail fact robot arm lab robotics our"):
        return None
    d = pack.describe(t, "all")
    if d is None:
        return None
    d.tag = f"tell:{t.id}"
    if t.info.get("fixed") and t.info.get("place"):
        w = L.where(ctx.db, t, ctx.now, ctx.staff)
        d.details.insert(0, w.text.split(". It is ")[0].rstrip(".") + ".")
        d.sources += [s for s in w.sources if s["title"] not in {x["title"] for x in d.sources}]
    if entities.devices_of(ctx.db, t):
        now = L.status(ctx.db, t, ctx.now)
        d.details.insert(0, now.text)
        d.sources += [s for s in now.sources if s["title"] not in {x["title"] for x in d.sources}]
        d.route, d.as_of, d.state = base.PROJECT_FIRST, now.as_of, now.state
        d.tag += "+live"
    return d


def bare(ctx: Ctx, a: Ask) -> Optional[Part]:
    """Only a name - "UR5e", "What about PC-06?", "resistors" - gets what it is and how it is now."""
    left = _ONLY.sub("", a.n).strip(" ?.!")
    if a.kind not in ("none", "what", "how") or a.who or len(left.split()) > 5:
        return None
    for rx, ask in _WORD.items():
        if m := re.fullmatch(rx, left):
            return router.live(ctx, router.read(ctx, ask.format(m.group(1) if m.groups() else "")))
    if a.lab is not None and not a.things and not router.rest(a, "lab room"):
        from app.services.assistant import records
        p = records.about_lab(ctx.db, a.lab, ctx.now, ctx.staff)
        p.tag = "live:bare"
        return p
    if a.thing is None or re.sub(r"^(?:the|our|a|an) ", "", left) != a.n[a.thing.start:a.thing.end].strip():
        return None
    now = L.status(ctx.db, a.thing, ctx.now) if entities.devices_of(ctx.db, a.thing) else None
    d = pack.describe(a.thing, "what")
    if d is None or now is None:
        return d or now
    n = a.thing.the
    then = re.sub(rf"^{re.escape(n)} (?=(?:is|are) )", a.thing.be("It ", "They "), now.text)
    now.text, now.tag = f"{d.text.split('. ')[0].rstrip('.')}. {then}", "live:bare"
    return now


def more(ctx: Ctx, t: entities.Thing) -> Optional[Part]:
    """'Tell me more' about the thing in the picture: what it is, how it is now, and its own values."""
    d = pack.describe(t, "what") if t.info.get("what") else None
    devs = entities.devices_of(ctx.db, t)
    now = L.status(ctx.db, t, ctx.now) if devs else None
    if d is None or now is None:
        return d or now
    p = Part(f"{d.text} {re.sub(rf'^{re.escape(t.the)} (?=(?:is|are|sends) )', t.be('It ', 'They '), now.text)}", now.intent, sources=now.sources + d.sources, as_of=now.as_of,
             state=now.state, limits=now.limits, subject=t.id, tag="live:more", link=now.link)
    own = {"environment_node": lambda: L.room(ctx.db, "", ctx.now, None, asked=[]), "consumables_bin": lambda: L.all_stock(ctx.db, ctx.now, t.uid) if ctx.staff else None,
           "reusable_bin": lambda: L.reusable_contents(ctx.db, ctx.now), "door_controller": lambda: L.door(ctx.db, ctx.now)}.get(t.id)
    if t.type == "robot" and t.id != "robots":
        own = lambda: L.robot_data(ctx.db, t, "joints", ctx.now)  # noqa: E731
    x = own() if own is not None and now.state == "current" else None
    if x is not None and x.route != base.CANNOT and x.text not in p.text:
        p.details = [x.text, *x.details][:4]
        p.sources = p.sources + [s for s in x.sources if s["title"] not in {y["title"] for y in p.sources}]
    if t.info.get("safety"):
        p.details.append(t.info["safety"])
    return p


def _own_numbers(ctx: Ctx, a: Ask, p: Part) -> None:
    """An explanation gets the thing's own values of the moment when they help: the count of the item asked for, "now"."""
    if p.domain != "project" or not ctx.staff:
        return
    extra = None
    if p.intent == "inventory_count_method" and router._ITEM.search(a.n):
        extra = L.count_numbers(ctx.db, a.text, ctx.now)
        if extra is not None:
            p.details.append(extra.text)
    elif a.now_word and a.thing is not None and entities.devices_of(ctx.db, a.thing) and not re.search(r"\bby now\b|\bright now\b.*\bhow\b", a.n):
        extra = L.status(ctx.db, a.thing, ctx.now)
        p.text = f"{p.text} {extra.text}"
    if extra is not None:
        p.sources = p.sources + [s for s in extra.sources if s["title"] not in {x["title"] for x in p.sources}]
        p.route = p.route or None
        p.tag = f"{p.tag}+live"


def _hybrid(p: Part) -> bool:
    return bool(p.tag and p.tag.endswith("+live"))


def refused(ctx: Ctx, text: str, names=None) -> Optional[Part]:
    """The refusal of one part of a question. Words like "power failure" or "clear an alert" look like an order, but they
    are the very wording of a checked answer: then that answer explains it, and an order still hears that nothing is done here."""
    no = refuse.check(text, names)
    if no is None or no.tag not in ("refuse:act", "refuse:records", "refuse:count", "refuse:secret", "refuse:files", "refuse:robot"):
        return no
    score, e = pack.best(text, None, ctx.staff)
    if e is None or score < 0.99 or normalise(text).strip(" .'-") not in {normalise(v).strip(" .'-") for v in [e["q"], *e.get("also", [])]}:
        return no
    if no.tag == "refuse:robot":                               # "Stop button of the robot": where it is
        return pack.part(e, score, kind="none") if e["id"].startswith("where-is") else no
    if no.tag in ("refuse:secret", "refuse:files") or e["id"].startswith(("what-happens", "what-was")):
        return pack.part(e, score, kind="none")
    if e["id"].startswith(("how-do", "how-is", "what-do-i", "what-should", "the-count")):
        p = pack.part(e, score, kind="how")
        p.text = f"I can't do that myself, I only read the records. {p.text}"
        return p
    return no


_THAN = re.compile(r"\b(?:bigger|larger|smaller|heavier|lighter|stronger|weaker|faster|slower|older|newer|younger|taller|cheaper|safer|(?:more|less) \w{5,}|biggest|largest|smallest|heaviest|strongest|fastest|slowest|oldest|newest|cheapest)\b")


def _compares(a: Ask, e: dict) -> bool:
    """"Which robot is bigger?" is not "Which robots are there?": a comparison needs an answer that knows the word."""
    said = " ".join([e["q"], *e.get("also", []), e["a"]]).lower()
    return any(m.group(0).split()[-1] not in said for m in _THAN.finditer(a.n))


def one(ctx: Ctx, text: str) -> tuple[Optional[Part], Ask]:
    """The best checked answer to one question, or None (then the search has to help)."""
    p, a = _one(ctx, text)
    beside, other = _beside_the_rules(ctx, a, p)
    p = other if beside else p
    return _hidden_person(ctx, a, p) or p, a


def _one(ctx: Ctx, text: str) -> tuple[Optional[Part], Ask]:
    names = lambda s: bool(P.find(ctx.db, s, router.known, ctx.only))  # noqa: E731
    a = router.read(ctx, text)
    no = refused(ctx, text, names) or what_to_do(text)
    if no is not None:
        return no, a
    if (alone := bare(ctx, a) or tell(ctx, a) or router.robot_age(ctx, a) or router.my_refusal(ctx, a) or unknown_name(ctx, a)) is not None:
        return alone, a
    if (m := re.match(r"(?i)^(?:and |so |ok |hey )*(?:what|how) about (?:the |our )?(?P<x>[^?.!]+)", text)) and len(m["x"].split()) <= 4:
        text = m["x"]                                         # "How about the temperature?" as the first question
        a = router.read(ctx, text)
    if _SMOKING.search(a.n):
        return house_rules(a), a                              # "May I smoke in the lab?" is not about the smoke sensor
    if meaning.example(a) is not None:                        # "What is in the reusable bin?": a known question about the present, no explanation
        lv = router.live(ctx, a)
        if lv is not None and lv.tag != "live:history" and not lv.text.startswith("I can't find \""):
            return lv, a
        if (known := meaning.from_example(ctx, a)) is not None:
            return known, a
    subjects = {s for t in a.things for s in t.about} or None
    score, e = pack.best(text, subjects, ctx.staff)
    if (c := router.canon(a)) is not None and (x := pack.best(c, subjects, ctx.staff))[0] > score:
        score, e = x
    if score < 0.93 and _SNAPS.search(a.n):
        return house_rules(a), a
    if e is not None and score < 0.93 and _compares(a, e):
        e = None
    if e is not None and score >= 0.99 and e["id"].startswith("what-is-a") and not a.who and not a.now_word:
        return pack.part(e, score, kind=a.kind), a             # "What is a load cell?" is not "What is the bin?"
    if a.thing is not None and not router.rest(a, "kind type sort device thing machine equipment board computer sensor" if re.match(r".*\bwhat (?:kind|type|sort) of\b", a.n) else "") and _WHAT_IS.match(a.n) and not re.match(r".*\bwhat (?:is|are) (?:\w+ )?(?:in|on|inside)\b", a.n) and (d := describe(ctx, a)) is not None:
        return d, a                                           # "What is this?"
    if e is not None and score >= 0.93 and (a.kind in router.EXPLAIN or re.match(r"what (?:is|are|does) (?:an? )?[\w -]+$", a.n) and not a.now_word) and not a.who and e["id"].startswith("what-is-a"):
        return pack.part(e, score, kind=a.kind), a             # "What is an ESP32?" is not "Which boards are there?"
    if e is not None and score >= 0.93 and a.kind in router.EXPLAIN and not a.who:
        p = pack.part(e, score, kind=a.kind)
        _own_numbers(ctx, a, p)
        return p, a
    if e is not None and score >= 0.99 and a.kind == "none" and not a.who and re.search(r"\bnot (?:work\w*|clos\w*|read\w*|open\w*)\b|\bwarning\b|\bshows? an?\b", a.n):
        return pack.part(e, score, kind="how"), a              # "Card reader not working": the way out, not only its state
    if e is not None and score >= 0.99 and a.kind == "howmany" and not a.now_word and not a.who and not a.things:
        return pack.part(e, score, kind=a.kind), a             # "number of automations" is not a search in the equipment list
    lv = router.live(ctx, a) if a.now_word or not re.search(r"\b(?:meaning|definition)\b", a.n) else None
    if lv is None and (known := an_item(ctx, a, score)) is not None:
        return known, a
    if (lv is None or lv.tag == "live:history" and not a.who) and (known := meaning.from_example(ctx, a)) is not None:
        return known, a                                       # a known wording of a question about the present
    if lv is not None and lv.text.startswith("I can't find \"") and not a.who:
        from app.services.assistant import evidence             # "Where is the report for the month?" is not a lost thing
        known = elsewhere(ctx, a) or meaning.answer(ctx, a) or understood(ctx, a)
        if known is not None and known.tag == "elsewhere":
            return known, a                                   # "Where is the nearest pharmacy?"
        if known is not None and known.domain == "project":
            return known, a
        lv.offers += evidence.offers(ctx, a, [])
    if lv is not None and (known := _explained(ctx, a, e, score)) is not None:
        return known, a
    if lv is not None:
        return lv, a
    if score < 0.93 and a.thing is not None and re.search(r"^what (?:do|does) .+ do$", a.n) and (d := describe(ctx, a)) is not None:
        return d, a
    able = refuse.able(text) if score < 0.93 else None
    if able is not None:
        return able, a
    if score < pack.SURE and (known := in_a_fire(ctx, a) or house_rules(a)) is not None:
        return known, a
    if score < 0.93 and (off := elsewhere(ctx, a)) is not None:
        return off, a
    event = score < 0.93 and re.match(r"(?:did|has|have) (?:some|any)(?:one|body)\b", a.n) is not None
    if event:
        e = None                                              # what somebody did stands in the records, not in an explanation
    if e is not None and score >= pack.SURE and pack.fits(a.kind, e, score):
        p = unsure(ctx, a, e, score) or pack.part(e, score, kind=a.kind)
        _own_numbers(ctx, a, p)
        return p, a
    d = describe(ctx, a)
    if d is not None:
        return d, a
    likely = e is not None and score >= pack.MAYBE and pack.fits(a.kind, e, score) and pack.matcher(ctx.staff).covers(router.canon(a) or text, e) >= 0.6 \
        and meaning.agrees(a, e, ctx.staff)                   # "How do I turn off the alarm?" is not "How do I turn on the robot?"
    p = (unsure(ctx, a, e, score) or pack.part(e, score, kind=a.kind)) if likely else meaning.answer(ctx, a)
    if event and p is not None and p.domain == "project":
        p = None
    if p is not None and (m := re.match(r"(?:pack|meaning):([a-z0-9-]+):(0\.\d+)", p.tag or "")) and float(m[2]) < 0.93 and (x := pack.by_id(m[1])) is not None and _compares(a, x):
        p = None
    if (p is None or p.tag.startswith("unsure:")) and not event and not (not ctx.staff and _staff_only(text, subjects)):
        p = understood(ctx, a) or p
    if p is not None:
        _own_numbers(ctx, a, p)
    elif (router._WAY_OUT.search(a.n) or a.kind == "none" and not _LIST_ME.match(a.n) or a.kind == "how" and re.search(r"\breport\b", a.n)) and _DEFECT.search(a.n) and not a.who and (e := pack.by_id("how-do-i-report-a-fault")) is not None \
            and not ((top := meaning.by_meaning(a, ctx.staff)) and top[0][0] >= 0.80 and top[0][1]["id"] != e["id"]):
        p = pack.part(e, kind="how")                          # "The printer is broken." with or without "What should I do?"
        p.tag = "pack:how-do-i-report-a-fault:fallback"
    if not ctx.staff and (p is None or p.tag.startswith("unsure:")):
        if _staff_only(text, subjects):
            p = _for_staff()
    return p, a


# "Identify all endpoints that have stopped reporting" asks for a list, nothing is broken
_LIST_ME = re.compile(r"(?:please |and |so |now )*(?:identify|list|name|show|find|count|enumerate|determine|check|give|tell|display|summari[sz]e)\b")


_SMOKING = re.compile(r"\b(?:(?:may|can|could|do|does|did|should|would) (?:i|we|you|he|she|they|people|students?|visitors?|somebody|someone|anyone|anybody)|(?:allowed|permitted|want|like|place|where) to)"
                      r" smoke\b(?! (?:sensor|alarm|alert|detector|value|reading|level|warning|test)s?\b)"
                      r"|\bsmoke (?:a |my )?(?:cigarettes?|cigars?|pipe|shisha|vape)\b|^is smoking\b|\bno smoking\b|\bsmoking (?:area|room|(?:is |is not )?(?:allowed|permitted|ok|okay|forbidden|prohibited|banned))\b")


_BEGINS = re.compile(r"(?i)^\s*(?:and |so )?(?:when|(?:at |until |from )?what time) (?:does|do|will|is) (?:it|that|they) (?:start|begin|end|finish|stop|over)\w*\s*[?.!]*$")
_ARTICLE = re.compile(r"(?i)\b(?:the|an?|my|this|that|one|some|two|\d+) (?:[a-z]+ )?(?:breadboards?|batter(?:y|ies)|multimeters?|calipers?|callipers?|chargers?|cables?|jumper wires?|wires|arduinos?|raspberry pis?|esp32(?: boards?)?|"
                      r"screwdrivers?|soldering irons?|power suppl(?:y|ies)|oscilloscopes?|sensors?|motors?|tools?)\b(?: \d+)?")

_MYSELF = re.compile(r"\b(?:can|could|may|do|must|should) (?:i|we|you|students?|people|visitors?)\b")


def an_item(ctx: Ctx, a: Ask, direct: float) -> Optional[Part]:
    """"How do I borrow a battery?": the checked answers say "an item". Only for the answers about "an item", and when they fit better than what the
    words found directly. Where a thing is and who has it was answered from the records before."""
    if a.kind not in ("how", "howlong", "happens", "what", "none") and not _MYSELF.search(a.n):
        return None                                           # "Has somebody borrowed the battery?" is a question for the records
    text = _ARTICLE.sub("an item", a.text, count=1)
    if text == a.text or not re.search(r"\b(?:borrow\w*|lend|loan\w*|return\w*|(?:bring|give|put|take|took|taken|hand)\b.*\b(?:back|home|out)|keep|kept|los[et]|lost|br[eo]ak|broke\w*|damaged?|scan)\b", a.n):
        return None
    score, e = pack.best(text, None, ctx.staff)
    if e is None or score < pack.SURE or score <= direct or not re.search(r"\b(?:items?|something)\b", e["q"]) or not pack.fits(a.kind, e, score):
        return None
    return pack.part(e, score, kind=a.kind)


def _for_staff() -> Part:
    return Part("The answer to that is shown to staff only. Please ask the lab team.", "security_and_permissions", domain="none", route=CANNOT, state="unknown", confidence=base.HIGH, tag="refuse:staff_answer")


def _staff_only(text: str, subjects) -> bool:
    s, x = pack.best(text, subjects, True)
    return x is not None and s >= 0.85 and x.get("role") == "staff"


def understood(ctx: Ctx, a: Ask) -> Optional[Part]:
    """No answer is sure, but one question is clearly the closest. "I couldn't find an answer" would be wrong most of the time, a silent guess
    would be wrong some of the time: so it is answered, the answer begins with the question that was understood, and the next ones can be tapped."""
    from app.services.assistant import evidence
    if (found := meaning.guess(ctx, a)) is None or not found[1].get("live") and _compares(a, found[1]):
        return None
    m, e = found
    if not ctx.staff and (top := meaning.by_meaning(a, True)) and top[0][1].get("role") == "staff" and top[0][0] >= m:
        return _for_staff()                                   # a student: the question that comes closest has an answer for staff only
    ask = meaning.asked(a, e) if e.get("live") else e["q"]
    p = None if not ask else meaning._from_records(ctx, ask, e, m) if e.get("live") else pack.part(e, m)
    if p is None or p.domain not in ("live", "project"):
        return None
    p.text = f"I understood: \u201c{ask}\u201d {p.text}"
    p.confidence, p.tag = base.lower(p.confidence, base.MEDIUM), f"understood:{e['id']}:{m:.2f}"
    near = [x["ask"] if x.get("live") else x["q"] for s, x in meaning.by_meaning(a, ctx.staff)[1:4] if s >= NEXT]
    p.offers = [x for x in dict.fromkeys(evidence.offers(ctx, a) + near) if x not in (ask, e["q"], e.get("ask")) and "{" not in x and x.endswith("?")][:2]
    return p


NEXT = 0.68                                                   # this close, a question is worth a button below the answer to the one that was understood


_HELPER = re.compile(r"\bwho\b.*\b(?:helps?|assists?|supports?|for (?:my |our |your )?questions?|answers? (?:my |our )?questions?)\b")


def _asks_the_same(ctx: Ctx, a: Ask, wording: str) -> bool:
    """"Where is the FANUC robot?" and "which FANUC robot is it" are close in meaning, but only one of them asks for the place."""
    from app.services.assistant.matching import words
    return a.kind in ("none", router.read(ctx, wording).kind) and words(a.text) <= words(wording)


def _explained(ctx: Ctx, a: Ask, e: Optional[dict], score: float) -> Optional[Part]:
    """A rule found a record, but words and meaning both say clearly that the question asks for an explanation:
    "who is there for questions" is not "Who is there?". Never for a person, never for "now"."""
    if a.who or a.now_word:
        return None
    if _HELPER.search(a.n) and (x := pack.by_id("who-can-help-me")) is not None:
        return pack.part(x, meaning.SURE, kind=a.kind)
    if e is None or score < pack.SURE:
        return None
    top = meaning.by_meaning(a, ctx.staff)
    if len(top) > 1 and top[0][1]["id"] == e["id"] and top[0][0] >= meaning.CLEAR and top[0][0] - top[1][0] >= meaning.AHEAD and pack.fits(a.kind, e, score) \
            and _asks_the_same(ctx, a, meaning.closest(a, e)):
        return pack.part(e, score, kind=a.kind)
    return None


def unsure(ctx: Ctx, a: Ask, e: dict, score: float) -> Optional[Part]:
    """The words fit a checked answer, but does the meaning? "What is the purpose of the scale?" is not "What is a load cell?".
    When it does not, a wrong answer is worse than a question back: the closest questions stand below it, one tap away.
    Without the comparison by meaning (Ollama stopped) the words decide alone, as before."""
    from app.services.assistant import evidence
    rows = meaning.near(a, ctx.staff) if score < 0.93 else []
    if score < 0.99 and (now := meaning.present(ctx, a, e)) is not None:
        return now
    if not rows:
        return None
    close = next((s for s, x in rows if x["id"] == e["id"]), 0.0)
    best, top = rows[0]
    sems = meaning.by_meaning(a, ctx.staff)
    if sems and sems[0][0] >= meaning.OFFER and not sems[0][1].get("live") and sems[0][0] - next((m for m, x in sems if x["id"] == e["id"]), sems[-1][0]) >= meaning.APART[score < meaning.DOUBT]:
        close = 0.0                                           # "Is there a person I can ask?" shares only words with "Are my questions stored?"
    if top["id"] != e["id"] and not top.get("live") and best >= 0.85 and a.kind in ("none", router.read(ctx, top["q"]).kind) and pack.fits(a.kind, top, best):
        return pack.part(top, best, kind=a.kind)              # "resistor counting method": the meaning knows it better than the words
    other = router.read(ctx, e["q"]).kind != a.kind and not (a.kind == "who" and e["q"].startswith("Which "))
    enough = meaning.CLOSE + (0.05 if other and a.kind in ("who", "when", "where", "howlong", "howmany", "howoften") else 0.0)
    if close >= enough and rows[0][0] < close + 0.05:
        return None
    if close >= meaning.CLOSE - 0.04 and rows[0][0] < close + 0.05 and not other:
        return None                                           # both ask "how", both ask "how long"
    qs = evidence.offers(ctx, a, rows, least=0.50) or [e["q"]]
    if e["q"] not in qs:                                      # what the words found is always one of the offers
        qs = [qs[0], e["q"], *qs[1:2]]
    return _is_it(qs, e, close)


def _is_it(qs: list, e: dict, score: float) -> Part:
    """No answer is sure: the closest questions, one tap away."""
    return Part("I'm not sure what you mean. " + ("Is it one of these?" if len(qs) > 1 else "Is it this?"), "unknown_or_ambiguous", domain="none", route=CLARIFY, state="unknown",
                confidence=base.LOW, offers=qs, tag=f"unsure:{e['id']}:{score:.2f}")


_DEFECT = re.compile(r"\b(?:broken|damaged|defect\w*|faulty|frozen|black|dead|stuck|blank|stopped|stops|cracked|smashed|burnt|loose|leaks?|leaking|noisy|fell|fallen|overheat\w*|too hot|malfunction\w*|crash\w*|too slow|(?:is|are) (?:very |so )?slow)\b"
                     r"|\bnot (?:work\w*|open\w*|clos\w*|start\w*|load\w*|turn on|switch on|respond\w*|react\w*|move|run\w*|charge|show\w*|shown)\b")


# ------------------------------------------------------------------------------------------------ the question ---
def _names(ctx: Ctx) -> set:
    from app.services.assistant.people import _parts, _users
    return {w for u in _users(ctx.db, ctx.only) for w in _parts(u.full_name)}


def _present(ctx: Ctx, clause: str, b: Before) -> bool:
    """Do the records (or the device list: "What does it do?") answer this part of the question?"""
    text = router.resolve(ctx, clause, b)
    a = router.read(ctx, text)
    return refuse.check(text) is None and (router.live(ctx, a) is not None or describe(ctx, a) is not None)


def _context(ctx: Ctx, s: str, b: Before) -> None:
    """What a statement is about: "The UR5e is offline." - "it" in the question after it is the UR5e."""
    t = entities.find(s)
    if t:
        b.thing = t[0]
    if (w := P.find(ctx.db, s, router.known, ctx.only)):
        b.who = w[0]
    b.question = b.question or s


_DO_WHAT = re.compile(r"(?i)^\s*(?:and |so |then )*what (?:should|can|must|do|shall) (?:i|we) do(?: now| then| first| next| about it)?\s*[?.!]*$")
_FIX_IT = re.compile(r"(?i)^\s*(?:and |so )*(?:how (?:do|can|should|could) (?:we|i|one) (?:fix|solve|stop|prevent|avoid|repair)|what (?:should|can|do) (?:we|i) do about) (?:it|this|that|them)\s*[?.!]*$")


# words in the first sentence that change the answer to the second: "The laptop is off. Can I still enter?"
_COND = re.compile(r"(?i)\b(?:off|offline|down|gone|lost|lose|broken|stolen|forgot(?:ten)?|over|expired|ended|cancel\w*|late|no|not|without|never|dead|empty|out|fails?|failed|failure|cut|outage|missing|unplugged|disconnected|stopped|broke|forced|damaged|smashed|lying|fell)\b|n['’]t\b")


def _with_first(ctx: Ctx, said: str, text: str, p: Optional[Part]) -> Optional[Part]:
    """A question after a statement. p: the checked answer for the question alone. The answer has to fit both sentences:
    "I lost my card. Can I still enter?" is not "How do I open the door?"."""
    from app.services.assistant import evidence
    if p is not None and not p.tag.startswith(("pack:", "meaning:")) or p is not None and p.domain != "project":
        return p
    m = re.match(r"pack:([^:]+):([\d.]+)", p.tag) if p is not None else None
    alone, sure = (m[1], float(m[2])) if m else (None, 0.0)
    cond = _COND.search(said) is not None
    from app.services.assistant.matching import words
    about = router.read(ctx, said)
    vague = bool(about.things) and len(words(text)) <= 1 and not router.read(ctx, text).things      # "I have to calibrate the bin so how do I begin"
    if p is not None and not cond and sure >= pack.SURE and not vague:
        return p                                              # "I am a new student. How do I book a lab?"
    a = router.read(ctx, f"{said}. {text}")
    score, e = pack.best(a.text, {s for t in a.things for s in t.about} or None, ctx.staff)
    rows = [(s, x) for s, x in meaning.near(a, ctx.staff) if not x.get("live")]
    if rows and rows[0][0] >= meaning.SURE:
        score, e = rows[0]
        if cond and score < 0.85 and len(rows) > 1 and score - rows[1][0] < 0.03 and (qs := evidence.offers(ctx, a, [])):
            return _is_it(qs, e, score)                       # "The door was forced open. What does the system do?": two answers are as close
    back = None
    if cond and (near := meaning.by_meaning(a, ctx.staff)) and near[0][0] >= meaning.OFFER and near[0][1]["id"] != alone:
        # "The database is damaged. How do I bring it back?" is not about a borrowed item
        here = next((m for m, x in near if x["id"] == alone), 0.0)
        qs = evidence.offers(ctx, a, []) if near[0][0] >= here + 0.05 else []
        back = _is_it(qs, near[0][1], near[0][0]) if qs else None
    if e is not None and e["id"] == alone:
        return back or p
    if e is not None and score >= meaning.SURE and pack.fits(router.read(ctx, text).kind, e, score):
        return pack.part(e, score, kind="none")
    if vague and p is not None and (qs := evidence.offers(ctx, a, [])):
        return _is_it(qs, e or pack.by_id(alone), score)
    return back if cond else p


_AT_ONCE = re.compile(r"\b(?:now|currently|current|today|at (?:the|this) moment|this (?:minute|moment)|latest)\b")      # not "still": "Can I still enter?"


_WANTS = re.compile(r"(?i)^\s*(?:(?:hello|hi|hey|so|ok|okay)\W+)*(?:i|we) (?:need|want|have|would like|am trying|are trying|am supposed|are supposed) to (?P<x>[^?]{4,120}?)[.!]*$")
_WHATS_WRONG = re.compile(r"(?i)^\W*(?:so |and )?what(?: is|'s|s| could be| can be| might be) (?:the )?(?:problem|issue|matter|reason|cause|wrong)(?: here| with it| now)?\W*$")
_NOT_DOING = re.compile(r"(?i)\b(?:not|never) (?:\w+ly )?\w+ing\b|\b(?:does|do|did|will|can) ?n[o']t\b|n['’]t\b")
_THAT_JOB = re.compile(r"(?i)^\W*(?:so |and )?how\b.*\b(?:start|do|begin|go about|handle)\b(?: with)?\s+(?:(?:that|this|the) (?:process|procedure|job|task|work)|that|this|it)\b")

_PC_NAME = re.compile(r"(?i)\b(?:lab |the )?(?:pc|computer|workstation)[ -]?(?:number |no\.? ?)?0?(\d{1,2})\b(?! ?(?:gb|mb|%|x\b|times|hours?|minutes?|people|:|\.\d))")
_ENOUGH = re.compile(r"(?i)^\W*(?:so |and |but |then )?(?:is|are|do|does|have|has|will|would)\b.*\b(?:enough|sufficient|left|remaining|in stock|that many)\b")
_SOME = re.compile(r"(?i)\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty|forty|fifty|a hundred|a dozen|some|more|a few|many|several)\s+(?:more |new |small |of the |of these )?(?P<x>(?!of\b)[a-z][\w-]{2,}s)\b")


def think(ctx: Ctx, question: str) -> Result:
    q = re.sub(r"\s+", " ", question or "").strip()
    base.STAFF.set(ctx.staff)                                 # what the records may tell this person (live.py)
    r = Result(q, ctx.mode, target=ctx.target, staff=ctx.staff)
    talk = danger(q) or (what_to_do(q) if len(router.clauses(q)[0]) == 1 else None) or small_talk(q) or language(q)
    if talk is not None:
        r.parts.append(talk)
        return r
    if (p := word_for_word(ctx, q)) is not None:
        r.parts.append(p)
        return r
    if (short := opening.bare(q)) != q:                       # "I was wondering if you could explain how ..." -> "How ...?"
        q = short
        if (p := danger(q) or word_for_word(ctx, q)) is not None:
            r.parts.append(p)
            return r
    if ctx.mode == "scan" and (p := scene.about_picture(ctx, q)) is not None:
        r.parts.append(p)
        return r
    if ctx.target is not None and scene.MORE.match(q) and (p := more(ctx, ctx.target)) is not None:
        r.parts.append(p)
        _scene(ctx, r)
        return r
    q = refuse.direct(router.spell(router.plain(q), _names(ctx)))
    q = _PC_NAME.sub(lambda m: f"PC-{int(m[1]):02d}", q)       # "lab PC 3" -> "PC-03"
    b = router.before(ctx) if ctx.history else Before()
    qs, statements = router.clauses(q)
    if len(qs) + len(statements) > 1 and not ctx.history and refuse.check(q) is None and (p := meaning.from_example(ctx, router.read(ctx, q))) is not None:
        r.parts.append(p)                                     # "the UR5e is dead and why is that": one question, known as a whole
        return r
    if len(qs) == 1 and len(statements) == 1 and (m := _WANTS.match(statements[0])) and _THAT_JOB.search(qs[0]):
        qs, statements, q = [f"How do I {m['x']}?"], [], f"How do I {m['x']}?"      # "I need to calibrate the scale. How do I start that?"
    if len(qs) == 1 and len(statements) == 1 and _WHATS_WRONG.match(qs[0]) and (_DEFECT.search(statements[0]) or _NOT_DOING.search(statements[0])):
        qs, statements, q = [f"Why? {statements[0].strip(' .!')}"], [], f"Why? {statements[0].strip(' .!')}"      # "The camera is not working. What's the problem?"
    full = router.resolve(ctx, q, b)
    for s in statements if qs else []:
        _context(ctx, router.resolve(ctx, s, b), b)
    # the whole question first: many "A, and what about B" questions have one checked answer
    # - unless one part asks for the present: "What is the temperature and how is it measured?"
    rule = bool(statements) and any(_COND.search(s) for s in statements)      # "I am late. Can I still use my booking?" asks for the rule
    if len(qs) + len(statements) > 1 and not _AT_ONCE.search(router.normalise(full)) and (rule or not any(_present(ctx, c, b) for c in qs)):
        no = refuse.check(full)
        a = router.read(ctx, full)
        score, e = pack.best(full, {s for t in a.things for s in t.about} or None, ctx.staff)
        if no is None and e is not None and score >= (0.86 if rule else 0.80) and not a.who:
            p = pack.part(e, score, kind=a.kind)
            _own_numbers(ctx, a, p)
            r.parts.append(p)
            return r
    said = ""
    for s in statements if qs else []:                        # "The UR5e is offline." - context for what follows
        text = router.resolve(ctx, s, b)
        p = refuse.check(text) or (order(ctx, text, statement=False) if _ORDER.match(text) else None)
        if p is not None:                                     # "Unlock the door and tell me the temperature"
            r.parts.append(p)
        elif len(s.split()) <= 14:
            said = f"{said}. {s}".strip(". ")
    todo = qs or statements
    for i, c in enumerate(todo):
        if r.parts and _FIX_IT.match(c) and any(d.startswith("First step") for d in r.parts[-1].details):
            continue                                          # "What keeps repeating, and how do we fix it?" - the step is there
        if r.parts and _DO_WHAT.match(c) and r.parts[-1].tag == "live:lists" and "offline" in r.parts[-1].text and (e := pack.by_id("a-device-is-offline-what-should-i-do")) is not None:
            r.parts.append(pack.part(e, kind="how"))          # "Which devices are offline, and what should I do?"
            continue
        if r.parts and r.parts[-1].tag == "live:own" and _BEGINS.match(c):
            continue                                          # "Where is my booking, and when does it start?": the times stand there
        text = router.resolve(ctx, c, b)
        no = refused(ctx, text)
        p = order(ctx, text, statement=not qs) if no is None else no
        a = None
        if p is None:
            if i == 0 and said and _ENOUGH.search(text) and not router._ITEM.search(text) and (m := _SOME.search(said)):
                text = f"How many {m['x']} are left?"         # "I need ten screws. Are there enough?" is not about the resistors
            p, a = one(ctx, text)
            if p is not None and p.tag == "elsewhere" and any(x.domain in ("live", "project") for x in r.parts) and _POINTS.search(a.n) and not (_NOT_OURS.search(a.text) or _WEATHER.search(a.text)):
                p = None                                      # "Where is my booking and when does it start?"
            if p is not None and said and p.tag == "elsewhere" and elsewhere(ctx, router.read(ctx, f"{said}. {text}")) is None:
                p = None                                      # "Many factories use a PLC. Where is yours?"
            if i == 0 and said:
                weak = p if p is not None and p.tag.startswith("understood:") else None
                p = _with_first(ctx, said, text, None if weak else p) or weak
        if a is None:
            a = router.read(ctx, text)
        if p is not None and (p.tag or "").startswith("unsure:") and len(todo) > 1:
            if router._BARE.match(c) and any(x.domain in ("live", "project") for x in r.parts):
                r.parts[-1].offers += p.offers                # "Which database do you use, and why?": the answer stands, the rest is one tap away
                continue
            p.text = f"I'm not sure what you mean by \u201c{c.strip(' ?.')}\u201d. " + ("Is it one of these?" if len(p.offers) > 1 else "Is it this?")
        if p is not None and p.tag == "elsewhere" and len(todo) > 1:
            p.text = f"\u201c{c.strip(' ?.')}\u201d is not about the Smart Lab, so I can't answer that part."
        if p is None:
            r.open.append((len(r.parts), a, None))
        elif not any(p.text == x.text for x in r.parts):
            r.parts.append(p)
        # what the next part of the question can mean by "it"
        b.metric = (L.metrics_asked(a.n) or [b.metric])[0]
        b.item = m[1].lower() if (m := router._ITEM.search(text)) else b.item
        b.group = "the devices" if p is not None and p.tag == "live:lists" else b.group
        if a.things:
            b.thing = a.things[0]
        elif a.assets:
            b.thing = entities.of_asset(a.assets[0])
        if a.who:
            b.who, b.thing = a.who[0], b.thing if a.things else None
        b.question = text
    if ctx.target is not None:
        _scene(ctx, r)
    return r


def _scene(ctx: Ctx, r: Result) -> None:
    """The phone scan: say how the thing was recognised, when that matters."""
    t = ctx.target
    if t.evidence == "appearance" and r.parts and r.parts[0].domain in ("live", "project"):
        p = r.parts[0]
        if t.confidence == "low":
            p.text = f"I'm not sure: it might be {_low(t)}. Go closer or scan its marker."
            p.details, p.confidence, r.parts = [], base.LOW, [p]
            return
        if t.info.get("seen") and p.tag == f"describe:{t.id}":                  # one lab PC in the picture, not all of them
            p.text = pack.describe(t, "all").text
        # "This looks like the UR5e, a robot arm ...", not "This looks like the UR5e. The UR5e is a robot arm ..."
        m = re.match(re.escape(t.the) + r" (?:is|are) (?=an? |the |one )", p.text)
        p.text = f"This looks like {_low(t)}, {p.text[m.end():]}" if m else f"This looks like {_low(t)}. {p.text}"
        p.confidence = base.lower(p.confidence, base.MEDIUM)
        p.limits.insert(0, "Recognised by its look only. Scan its marker to be sure which one it is.")


def _low(t: entities.Thing) -> str:
    return t.the[:1].lower() + t.the[1:] if t.the.startswith(("The ", "A ")) else t.the
