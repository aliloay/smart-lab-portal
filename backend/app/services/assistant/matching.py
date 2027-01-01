"""
Does a question ask the same thing as a checked answer? (29 Dec 2026)

Word matching between a question and the wordings of the checked answers (docs/faq, built into pack.json). Standard
library only, so the portal and the knowledge service (tools/knowledge) use the very same rules. No language model.

A match needs three things: the same content words (rare words count more), the same kind of question ("where" is not
"when", "how many" is not "how") and the same subject ("the door" is not "the bin"). A question that only shares some
words gets no answer from here and goes on to the search.
"""
from __future__ import annotations

import difflib
import math
import re
from collections import Counter
from functools import lru_cache
from typing import Iterable, Optional

# ------------------------------------------------------------------ words ---
_PHRASES = [(re.compile(p), r) for p, r in [
    (r"[’`´]", "'"),
    (r"\b(what|where|how|who|when)'?s\b", r"\1 is"),
    (r"\bwi[- ]?fi\b|\bwlan\b", "wifi"),
    (r"\bhow (?:do|can|could) (?:i|we|one) (?:get to|find|reach) (?=(?:the |our )?(?:[a-z]+ ){0,2}lab(?:orator(?:y|ies))?s? *[?.!]* *$)", "where is "),
    (r"\bur[- ]?5[- ]?e?\b", "ur5e"),
    (r"\besp[- ]?32[- ]?cams?\b|\bdoor cam(?:era)?s?\b|\bcamera at the door\b", "doorcamera"),
    (r"\besp[- ]?32'?s?\b", "esp32"),
    (r"\bqr[- ]?codes?\b|\bqrs\b", "qr"),
    (r"\b(?:two|2)[- ]?factors?\b|\b2[- ]?fa\b|\b(?:two|2)[- ]?steps?\b", "twofactor"),
    (r"\b(?:lost|loses|lose|losing|without|has no|have no) (?:its |the |a |any )?(?:network |internet )?connection\b"
     r"|\bconnection (?:is |was |gets )?(?:lost|broken|down|interrupted)\b", "disconnected"),
    (r"\bfinger[- ]?prints?\b|\bfingers?\b", "finger"),
    (r"\b(?:operational|functional|functioning|up and running)\b", "working"),
    (r"\bin (?:a )?(?:good|proper|perfect|working) (?:condition|shape|order|state)\b", "working"),
    (r"^ *(?:please )?(?:confirm|check|verify|give me|read out) (?=(?:the |our )?(?:current )?(?:temperature|humidity|gas|smoke|air)\b)", "what is "),
    (r"\b(?:rfid|nfc|id)[- ]?cards?\b", "card"),
    (r"\b(?:sign|log)(?:ed|ged|ing|ging|s)?[- ](?:in|on)(?:to)?\b|\blog(?:in|on)s?\b", "signin"),
    (r"\bsign(?:ed|ing)?[- ]up\b", "signup"),
    (r"\b(?:security|surveillance|cctv|ceiling|ip) cam(?:era)?s?\b|\bcctv\b|\bseccam\w*\b|\bcams?\b", "camera"),
    (r"\b(?:graphics?|video)[- ]?(?:cards?|processors?)\b|\bgpus?\b", "gpu"),
    (r"\bprocessors?\b|\bcpus?\b", "cpu"),
    (r"\b(?:workstations?|computers?|desktops?|pcs)\b", "pc"),
    (r"\blaborator(?:y|ies)\b|\blabs\b", "lab"),
    (r"\btemps?\b", "temperature"),
    (r"\b(?:language|ai|llm)[- ]models?\b|\bllms?\b", "model"),
    (r"\bchat ?bots?\b|\bai[- ]assistants?\b|\bvirtual assistant\b", "assistant"),
    (r"\bload[- ]?cells?\b|\bweighing (?:scale|platform|plate)s?\b", "scale"),
    (r"\bconsumables?[- ]?(?:smart[- ]?)?(?:bin|box|node|station|scale|tray)s?\b|\b(?:parts|resistor|screw)s?[- ]bins?\b",
     "consumablesbin"),
    (r"\breus(?:e|able)s?[- ]?(?:smart[- ]?)?(?:item(?:s)? )?(?:bin|box|node|dock|station)s?\b|\bborrow(?:ing)? (?:bin|box)\b",
     "reusablebin"),
    (r"\benvironment(?:al)?[- ]?(?:node|sensors?|board|station|monitor(?:ing)?|unit|box)\b|\bsensor (?:node|box(?:es)?|station)\b", "envnode"),
    (r"\b(?:master )?(?:door )?master[- ]?(?:door[- ]?)?(?:esp32|node|board|controller)\b|\b(?:master )?door[- ]?(?:controller|master|node|board|esp32)\b|\besp32 (?:of|at|for|in) the door\b", "doorcontroller"),
    (r"\bdigital[- ]?twins?\b|\b3d[- ](?:copy|copies|models?|twins?)\b", "twin"),
    (r"\bset[- ]?up\b", "setup"),
    (r"\bhow come\b", "why"),
    (r"\b(?:what|which) time\b", "when"),
    (r"\bco ?(?:2|₂)\b|\bcarbon dioxide\b", "co2"),
    (r"\be-?mails?\b", "email"),
    (r"\bn8n\b", "automation"),
    (r"\bcan(?:'t|not)\b", "can not"), (r"\bwon't\b", "will not"), (r"n't\b", " not"),
]]

_STOP = set("""a an the is are was were be been being am do does did of in on at to for from by with about into onto over
and or as my me i we our us you your he she it its this that these those they them their there here any some someone
please tell show give explain describe want know like just really actually exactly currently now right today moment
which what who whom whose where when why how can could should would will shall may might must have has had get gets got
let lets also then than so if while still ever yet kind sort type thing things way ways work works working use used using
happen happens happened mean means does's s t re ll ve d m vs etc ok okay hi hello hey thanks thank number many much""".split())

_SYN = {}
for _canon, _words in {
    "open": "unlock unlocks unlocked unlocking opens opened opening",
    "book": "booking bookings booked books reserve reserved reserves reservation reservations",
    "borrow": "borrows borrowed borrowing lend lends loan loans checkout",
    "return": "returns returned returning",
    "broken": "defect defects defective faulty damaged damage damages",
    "issue": "issues problem problems fault faults trouble ticket tickets",
    "repair": "repairs repaired fix fixes fixed fixing solve solves solved",
    "fail": "fails failed failing failure failures crash crashes crashed disconnect disconnects disconnected unplugged dies",
    "offline": "unreachable disconnected",
    "accurate": "accuracy exact precise precision exactness correctness",
    "calculate": "calculates calculated calculation compute computes computed determine determined estimated",
    "count": "counts counted counting",
    "weight": "mass weigh weighs weighed weighing weights",
    "piece": "pieces unit units",
    "part": "parts component components consumable consumables",
    "stock": "inventory",
    "screw": "screws bolt bolts", "resistor": "resistors",
    "person": "people persons human humans somebody someone anybody everybody everyone",
    "picture": "pictures image images photo photos frame frames",
    "video": "videos footage",
    "gas": "gases smoke", "flame": "fire flames",
    "node": "nodes board boards",
    "device": "devices equipment instrument instruments",
    "robot": "robots arm arms",
    "report": "reports reported reporting",
    "warning": "warnings alarm alarms alert alerts",
    "notify": "notified notification notifications notifies",
    "student": "students", "staff": "engineer",
    "internet": "online-access cloud",
    "database": "databases db", "backup": "backups backed",
    "password": "passwords passphrase",
    "allowed": "permission permissions permitted allow allows",
    "fast": "quick quickly speed slow slowly rapidly", "often": "frequently frequency interval",
    "camera": "cameras", "sensor": "sensors", "door": "doors entrance", "marker": "markers", "workflow": "workflows", "automation": "automations",
    "automatic": "automated automatically",
    "detection": "detector detectors detect detects detected detecting",
    "identify": "identified identity identities identifies recognise recognised recognize recognized recognises recognizes",
    "test": "tests tested testing verify verified verification validated validation",
    "leave": "leaves leaving left exit exits exited",
    "safe": "safety safely safer precaution precautions careful carefully dangerous danger dangers hazard hazards hazardous",
    "enter": "enters entered entering entry entries",
    "live": "current", "shutdown": "shut", "server": "backend servers", "portal": "frontend website webpage webapp site",
}.items():
    for _w in _words.split():
        _SYN[_w] = _canon

# Words of wordy questions that say little about the topic ("What is the process for ...", "Can you provide instructions
# on how to properly ..."): they count hardly at all, wherever they stand.
_FILLER = """process procedure provide provided guide guidance instruction proper properly specific specifically type types role significance
importance important ensure help helps session sessions correct correctly overview brief step steps include included including detail detailed details
information example typical typically general various different certain exactly possible need needs needed necessary require required requires
purpose main basic simple short give given take taken make made allow facilitate support assist assistance regarding order first best future
additional perform follow following place placed during within available access process processes currently lab laboratory portal system project smart
student staff user able available provide provides handle handles manage manages through via properly significance university""".split()

# Pairs of things people do that are each other's opposite: a question about the one never gets the answer about the other.
_AGAINST = [("return", "borrow"), ("cancel", "book"), ("cancell", "book"), ("refill", "withdraw"), ("remov", "add"), ("leav", "enter"), ("stop", "start"), ("clos", "open")]

# Things of the same kind: what is right for the one is mostly wrong for the other.
_SIBLINGS = [frozenset({"consumables_bin", "reusable_bin"}), frozenset({"ur5e", "fanuc"}), frozenset({"door_controller", "door_camera", "environment_node", "consumables_bin", "reusable_bin"})]

# Words that mean nearly the same in a question: they count, but a little less than the same word.
_NEAR = [set(g.split()) for g in (
    "fail offline stop off down break", "accurate reliable trust good correct wrong", "calculate count estimate",
    "issue broken repair", "open enter access", "network wifi router connection", "part piece item stock",
    "store save keep record", "person name identify", "allowed may", "part screw resistor", "email notify message",
    "test measure result", "start begin launch run", "bin consumablesbin scale", "bin reusablebin", "envnode sensor",
    "doorcontroller door", "workflow automation", "camera picture", "book schedule slot appointment", "report request", "phone mobile tablet smartphone",
)]


def normalise(text: str) -> str:
    s = " " + (text or "").lower() + " "
    for p, r in _PHRASES:
        s = p.sub(r, s)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%.' -]+", " ", s)).strip()


@lru_cache(maxsize=32768)                      # more than all wordings of the checked answers together
def plain(text: str) -> str:
    return normalise(text).strip(" .'-")


def stem(w: str) -> str:
    if len(w) <= 3 or any(c.isdigit() for c in w):
        return w
    for suf, rep, least in (("ies", "y", 4), ("sses", "ss", 5), ("ments", "", 7), ("ment", "", 7), ("ings", "", 6),
                            ("ing", "", 6), ("ions", "", 7), ("ion", "", 6), ("ed", "", 5), ("es", "e", 5), ("ly", "", 6)):
        if w.endswith(suf) and len(w) >= least:
            w = w[: len(w) - len(suf)] + rep
            break
    else:
        if w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "ls":
        w = w[:-1]
    return w[:-1] if w.endswith("e") and len(w) > 3 else w


_POLITE = re.compile(r"^(?:(?:please|pls|hey|hi|hello|ok|okay|so|and|excuse me|sorry)[ ,!.]+)+|[ ,]+(?:please|pls|thanks|thank you)$")


@lru_cache(maxsize=32768)
def literal(text: str) -> str:
    """The wording itself, every small word included; only case, punctuation and "please" or "hey" do not count."""
    s = re.sub(r"[^\w%' -]+", " ", re.sub(r"[’`´]", "'", (text or "").lower()))
    s = re.sub(r"\s+", " ", s.replace("-", " ")).strip(" '")
    return _POLITE.sub("", s).strip()


@lru_cache(maxsize=32768)
def words(text: str) -> frozenset:
    """The content words of a text: normalised, common words dropped, synonyms joined, endings cut."""
    out = set()
    for w in re.findall(r"[a-z0-9%]+", normalise(text)):
        if w in _STOP or (len(w) < 2 and not w.isdigit()):
            continue
        w = _SYN.get(w, w)
        if w not in _STOP:
            out.add(stem(w))
    return frozenset(out)


_EMPTY = set("a an the is are was were be been do does did of to and or as s t please ok okay hi hello hey".split())


@lru_cache(maxsize=32768)
def all_words(text: str) -> frozenset:
    """Nearly every word, small ones included: tells short questions apart that share their one content word."""
    return frozenset(stem(_SYN.get(w, w)) for w in re.findall(r"[a-z0-9%]+", normalise(text)) if w not in _EMPTY)


# --------------------------------------------------------- kind of question ---
_KINDS = [(k, re.compile(p)) for k, p in [
    ("happens", r"\bwhat (?:happens?|will happen|would happen|if|occurs?)\b|\bwhat (?:does|do|will) .{2,40}? do (?:when|if|after)\b"
                r"|^(?:when|if) .+,? (?:what|does|do|is|are|will|can) "),
    ("howmany", r"\bhow (?:many|much(?! time))\b|\bnumber of\b|\bhow few\b"),
    ("howlong", r"\bhow long\b|\bhow much time\b|\bhow many (?:seconds|minutes|hours|days)\b"),
    ("howoften", r"\bhow (?:often|frequently)\b|\bupdate rate\b|\binterval\b"),
    ("howfast", r"\bhow (?:fast|quick(?:ly)?|slow(?:ly)?)\b|\bspeed\b|\bresponse time\b|\blatency\b"),
    ("howgood", r"\bhow (?:accurate|exact|precise|reliable|good|well|safe|certain|sure|up to date|fresh)\b|\baccuracy\b"),
    ("why", r"\bwhy\b|\breason (?:for|why|that)\b|\bwhat for\b"),
    ("where", r"\bwhere\b|\b(?:which|what) (?:room|floor|building|place|corner)\b|\blocation of\b"),
    ("when", r"\bwhen\b|\bsince when\b|\buntil when\b|\bwhat (?:day|date)\b"),
    ("who", r"\bwho(?:se|m)?\b|\bwhich (?:person|people|student)\b"),
    ("how", r"\bhow\b|\bsteps?\b|\bprocedure\b|\bprocess (?:for|of|to)\b|\binstructions?\b"),
    ("what", r"\bwhat\b|\bwhich\b|\bexplain\b|\bdescribe\b|\bdefine\b|\bmeaning of\b|\btell me about\b|\blist\b|\bshow\b"),
    ("yesno", r"^(?:is|are|am|was|were|can|could|do|does|did|has|have|had|may|must|should|will|would)\b"),
]]


@lru_cache(maxsize=32768)
def kind(text: str) -> str:
    """where / when / who / why / how / howmany / howlong / howoften / howfast / howgood / happens / what / yesno / none"""
    s = normalise(text)
    s = re.sub(r"^(?:please|hey|hi|hello|ok|so|and|but|well)[ ,]+", "", s)
    s = re.sub(r"^(?:(?:can|could|would|will) you |i (?:want|would like|need) to know |do you know |tell me |explain (?=how|why|what|when|where))"
               r"(?:please )?(?:tell me |explain |show me )?", "", s)
    if _KINDS[0][1].search(s):
        return "happens"
    best = None
    for k, p in _KINDS[1:]:
        m = p.search(s)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), k)
    return best[1] if best else "none"


_SAME = {
    frozenset(p): v for *p, v in [
        ("what", "none", 0.0), ("what", "how", 0.05), ("what", "howgood", 0.05), ("what", "howfast", 0.05),
        ("what", "howmany", 0.06), ("what", "howoften", 0.05), ("what", "howlong", 0.06), ("what", "happens", 0.05),
        ("what", "yesno", 0.05), ("what", "who", 0.05), ("what", "when", 0.12), ("what", "why", 0.10), ("what", "where", 0.16),
        ("how", "none", 0.02), ("how", "why", 0.12), ("how", "howgood", 0.10), ("how", "happens", 0.06), ("how", "yesno", 0.06),
        ("how", "howfast", 0.12), ("how", "howmany", 0.20), ("how", "howoften", 0.12), ("how", "howlong", 0.14),
        ("yesno", "happens", 0.05), ("yesno", "none", 0.02), ("yesno", "howgood", 0.05), ("yesno", "why", 0.06),
        ("yesno", "when", 0.08), ("yesno", "who", 0.06), ("yesno", "howlong", 0.10), ("yesno", "howmany", 0.10),
        ("happens", "none", 0.03), ("happens", "why", 0.12), ("happens", "when", 0.12), ("howfast", "howlong", 0.05),
        ("howlong", "when", 0.08), ("howoften", "when", 0.08), ("howfast", "howgood", 0.12), ("howfast", "howoften", 0.10),
    ]}


def kind_gap(a: str, b: str) -> float:
    if a == b:
        return 0.0
    v = _SAME.get(frozenset((a, b)))
    if v is not None:
        return v
    return 0.03 if "none" in (a, b) else 0.28


_NEG = re.compile(r"\b(?:not|never|no|cannot|without|isn't|doesn't|don't|nobody|nothing)\b")


def negated(text: str) -> bool:
    return bool(_NEG.search(normalise(text)))


# ------------------------------------------------------------------ matcher ---
class Matcher:
    """All wordings of all checked answers. `best(question, subjects)` gives the closest answers with a score 0..1."""

    def __init__(self, entries: Iterable[dict], real: Iterable[str] = (), right: Iterable[str] = ()):
        """`real`: words the project's documents use, `right`: correct English words. The typing help leaves both alone."""
        self.entries = list(entries)
        self.real = {stem(_SYN.get(w, w)) for w in real}
        self.right = self.real | {stem(_SYN.get(w, w)) for w in right}
        self.exact: dict = {}                            # the very wordings somebody checked
        self.same: dict = {}                             # the same, with every small word
        self.rows = []                                   # (entry index, wording, words, kind, negated)
        df: Counter = Counter()
        for i, e in enumerate(self.entries):
            seen = set()
            for v in [e["q"], *e.get("also", [])]:
                w = words(v)
                self.exact.setdefault(plain(v), i)
                self.same.setdefault(literal(v), i)
                if w and (w, kind(v)) not in seen:
                    seen.add((w, kind(v)))
                    k = kind(v)
                    self.rows.append((i, v, w, kind(e["q"]) if k == "none" else k, negated(v)))
            for w in set().union(*[words(v) for v in [e["q"], *e.get("also", [])]] or [set()]):
                df[w] += 1
        self.having: dict = {}                           # word -> the rows that have it: only these are compared
        for k, r in enumerate(self.rows):
            for w in r[2]:
                self.having.setdefault(w, []).append(k)
        n = max(1, len(self.entries))
        self.idf = {w: math.log(1 + n / c) for w, c in df.items()}
        self.unknown = math.log(1 + n)                   # a word no checked answer knows weighs the most
        self.filler = {stem(_SYN.get(w, w)) for w in _FILLER}
        self.vocab = [w for w in df if len(w) >= 4]
        self.near = {}
        for g in _NEAR:
            st = {stem(_SYN.get(w, w)) for w in g}
            for w in st:
                self.near.setdefault(w, set()).update(st - {w})

    def word_for_word(self, question: str) -> Optional[dict]:
        """The answer that has exactly this wording, or None."""
        i = self.same.get(literal(question))
        return self.entries[i] if i is not None else None

    def _spell(self, w: str) -> str:
        """A typing mistake in a longer word: the closest known word, if it is very close."""
        if w in self.idf or w in self.right or len(w) < 5 or any(c.isdigit() for c in w):
            return w
        m = difflib.get_close_matches(w, self.vocab, n=1, cutoff=0.84)
        return m[0] if m else w

    def strange(self, question: str) -> bool:
        """Is the very thing the question asks about a word that no checked answer has? ("What does the watchdog of the
        boards do?" is not "Which boards are there?", however many of the other words fit.)"""
        for w in re.findall(r"[a-z0-9%]+", normalise(question)):
            if w not in _STOP and words(w):
                x = self._spell(next(iter(words(w))))
                if x in self.filler:                         # "the specific safety rules": not what is asked about
                    continue
                return x not in self.idf and not self.near.get(x)
        return False

    def _w(self, w: str) -> float:
        x = self.idf.get(w, self.unknown)
        return min(x, 0.9) if w in self.filler else x

    def score(self, q_words: frozenset, row_words: frozenset) -> float:
        def cover(a, b):
            total = got = 0.0
            for w in a:
                x = self._w(w)
                total += x
                if w in b:
                    got += x
                elif self.near.get(w) and self.near[w] & b:
                    got += 0.7 * x
            return got / total if total else 0.0
        cq, cv = cover(q_words, row_words), cover(row_words, q_words)
        return 0.0 if not cq or not cv else (1 + 0.8) * cq * cv / (0.8 * cv + cq)     # the asker's words count a bit more

    def covers(self, question: str, entry: dict) -> float:
        """How much of what the question is about does the closest wording of this answer have? 0..1, padding words left out."""
        q = frozenset(self._spell(w) for w in words(question)) - self.filler
        if "maintenance" in (entry.get("about") or ()):      # reporting a fault is the same for every thing, also for a chair
            q = frozenset(w for w in q if w in self.idf)
        i = next((k for k, e in enumerate(self.entries) if e["id"] == entry["id"]), None)
        total = sum(self._w(w) for w in q)
        if not total or i is None:
            return 1.0
        return max((sum(self._w(w) * (1.0 if w in vw else 0.7 if self.near.get(w, set()) & vw else 0.0) for w in q) / total
                    for k, _, vw, _, _ in self.rows if k == i), default=0.0)

    def best(self, question: str, subjects: Optional[set] = None, n: int = 3) -> list:
        """[(score, entry, wording)] best first, one row per answer. `subjects`: what the question is about, when that
        is known ("ur5e", "door"): an answer about something else is pushed down, one about the same thing up."""
        qw = frozenset(self._spell(w) for w in words(question))
        if not qw:                                           # "How do I get in?" has only small words
            i = self.exact.get(plain(question))
            return [(1.0, self.entries[i], question)] if i is not None else []
        qk, qn, qa, same = kind(question), negated(question), all_words(question), plain(question)
        core = qw - self.filler
        core |= {x for w in core for x in self.near.get(w, ())}
        small = {1: 0.5, 2: 0.3}.get(len(qw), 0.15)      # the fewer content words, the more the small words count
        top: dict = {}
        exact = self.same.get(literal(question), self.exact.get(same))      # "is not at zero" and "is at zero" are the same without the small words
        for k in sorted({k for w in core or qw for k in self.having.get(w, ())}):
            i, v, vw, vk, vn = self.rows[k]
            if not (qw & vw):                                   # "How many ... in the lab": two such questions may have nothing else in common
                continue
            s = self.score(qw, vw)
            if s < 0.3:
                continue
            va = all_words(v)
            s = (1 - small) * s + small * 2 * len(qa & va) / (len(qa) + len(va))
            s -= kind_gap(qk, vk)
            if qn != vn:
                s -= 0.10
            if any((x in qw) != (x in vw) and (y in qw or y in vw) for x, y in _AGAINST):
                s -= 0.15
            if subjects:
                about = set(self.entries[i].get("about") or ())
                if about & subjects:
                    s += 0.04
                elif about and not (about & {"troubleshooting", "tests"}):
                    s -= 0.12
                if any((x & subjects) and (x & about) and not (x & subjects & about) for x in _SIBLINGS):
                    s -= 0.25                                # the other bin, the other robot
            s = 1.0 if exact == i else min(s, 0.99) if exact is not None else s
            if i not in top or s > top[i][0]:
                top[i] = (s, v)
        out = sorted(((min(s, 1.0), self.entries[i], v) for i, (s, v) in top.items()), key=lambda x: -x[0])
        return out[:n]
