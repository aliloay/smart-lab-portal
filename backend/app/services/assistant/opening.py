"""Polite openings are not part of the question (30 Dec 2026).

"I was wondering if you could explain how the smoke sensor works" asks "How does the smoke sensor work?". The checked answers and the
rules know the short form, so the opening is taken off before anything is compared. What says something about the case stays:
"I smell gas, ...", "I'm late, ...", "my card is lost, ...", and who asks when it is about what that person may do. No language model.
"""
from __future__ import annotations

import re

_SOFT = r"(?:(?:please|kindly|maybe|perhaps|quickly|briefly|shortly|just|also|really|only|actually|exactly)[\s,]+)*"
_SAY = (r"(?:tell (?:me|us)|explain|describe|clarify|let (?:me|us) know(?! (?:when|if|once|as soon))|help (?:me|us) (?:to )?understand|inform (?:me|us)|show (?:me|us)"
        r"|give (?:me|us) an idea(?: of)?)(?: to (?:me|us))?")
_ASK = re.compile(r"(?i)" + _SOFT + r"(?:(?:could|can|would|will) (?:you|someone|somebody|anyone|anybody) " + _SOFT + _SAY +
                  r"|if (?:you|someone|somebody|anyone) (?:could|can|would|might) " + _SOFT + _SAY +
                  r"|(?:i|we)(?: was| were| am| are|['’]m|['’]re) " + _SOFT + r"(?:wondering|curious|asking myself|interested)(?: (?:to know|in|about))?"
                  r"|(?:(?:i|we)(?:['’]d| would)|would) " + _SOFT + r"(?:like|love) to (?:know|understand|learn|ask(?: you)?|hear|find out)"
                  r"|(?:(?:i|we) )?" + _SOFT + r"(?:want|need|have|wanted|wish) to (?:know|understand|learn|ask(?: you)?|find out)"
                  r"|what (?:i|we) (?:want|need|would like) to know is"
                  r"|(?:i|we)(?: have|['’]ve(?: got)?| got) (?:an?|one|another|some) (?:quick |small |short |simple )?questions?(?: for you)?(?: about)?"
                  r"|do(?:es)? (?:you|anyone|anybody|someone|somebody) (?:happen to )?know|any idea|my question is|(?:a |one |another )?(?:quick|small|short|last|simple) question(?: about)?|" + _SAY +
                  r")\b[\s,:;.\u2013-]+(?:(?:right )?now[\s,:]+|something[\s,:]+|in (?:simple|easy|plain|your own|a few|one|two|three) (?:words|terms|english|sentences?)[\s,:]+)?" + _SOFT)
_ROLE = (r"(?:[\w'-]+ ){0,3}?(?:visitor|guest|student|beginner|newcomer|freshman|professor|lecturer|teacher|examiner|technician|engineer|researcher|user|member|colleague"
         r"|assistant|supervisor|admin|administrator|manager|parent|journalist|reviewer|outsider|developer|intern|tutor|newbie)(?: here| of (?:the|this|your) (?:lab|team)| at giu)?")
_WHO_I_AM = re.compile(r"(?i)(?:(?:hi|hello|hey|good (?:morning|afternoon|evening)|excuse me|sorry|ok|okay|so|well|and|but)\b[\s,.:!-]*"
                       r"|(?:just )?(?:curious|wondering|out of curiosity)[\s,.:!-]+"
                       r"|for (?:an?|my|our) (?:(?:bachelor|master|bsc|msc|final|oral|written|own|short)(?:['’]?s)? )*(?:thesis(?: viva| defen[cs]e| presentation| chapter)?|viva|paper|presentation|homework|assignment|essay|poster|slides|interview)\b[\s,.:;-]*"
                       r"|(?P<role>(?:as (?:an?|the|your) " + _ROLE + r"|(?:i|we)(?: am| are|['’]m|['’]re) (?:just )?(?:an?|the|your|only a) " + _ROLE + r"|visitor|student)\b(?:[\s,.;:!-]+(?:(?:and|so|but) )?|$))"
                       r"|(?:i|we)(?: am| are|['’]m|['’]re) (?:just )?(?:new(?: (?:here|to (?:this|the|your) \w+))?|curious|visiting(?: (?:the lab|today))?|not an? expert|here for the first time"
                       r"|(?:writing|preparing(?: for)?) (?:an?|my|our) (?:thesis|paper|report|presentation|viva|essay))\b[\s,.;:!-]+(?:(?:and|so|but) )?)")
_SMALL = re.compile(r"(?i)\W*(?:hi|hello|hey|good \w+|excuse me|sorry|ok|okay|so|well|and|but)\W*$")
_STYLE = re.compile(r"(?i)[\s,.;-]*\b(?:(?:in|with|using) (?:very |more )?(?:simple|easy|plain|basic|normal|your own|other) (?:english|words|terms|language|sentences?)|in (?:a few|one|two|three) (?:short |simple )?(?:words|sentences?))[\s?.!]*$")
_THANKS = re.compile(r"(?i)[\s,.;-]*\b(?:please|thanks|thank you|thx|cheers)(?: in advance| a lot| so much| very much)?[\s?.!]*$")
_Q = re.compile(r"(?i)(?:how|what|why|when|where|who|whom|whose|which|whether|if|is|are|was|were|am|can|could|does|do|did|has|have|had|will|would|should|may|must)\b")
_MAY = re.compile(r"(?i)\b(?:may|can|could|must|should|do|am|are) (?:i|we)\b|\b(?:i|we) (?:may|can|could|must|should|am|are|need|have)\b|\ballowed\b|\bmy\b")
_AUX = "is|are|was|were|am|can|could|may|must|should|will|would|does|do|did|has|have|had"
_NO = r"(?!(?:that|which|who|what|where|when|whether|if|and|or|because|by|for|to)\b)"
_NAME = rf"(?:{_NO}[\w'-]+ ){{0,5}}?{_NO}[\w'-]+"
_IF = re.compile(rf"(?i)^(?:whether|if)(?: or not)? (?P<s>{_NAME}) (?P<x>{_AUX}) (?P<r>.+)$")
_TURNED = re.compile(rf"(?i)^(?P<w>what|who|where|why|when|how(?: (?!many\b|much\b)\w+)?) (?P<s>(?!(?:{_AUX})\b)(?:(?:the|an?|my|your|our|this|that|these|those|both|all|two|three)\b {_NAME}|it|they|he|she|we|you|i|(?-i:[A-Z])[\w-]+)) "
                     r"(?P<x>is|are|was|were|can|could|will|should|must)(?P<r> .+)?$")
_WE = re.compile(rf"(?i)^(?:(?P<w>(?:what|which|how)(?: (?!(?:{_AUX})\b)\w+)?|where|when|why|whether|if) (?P<s>i|we|you|they)|(?P<w2>how|where|when|why|whether|if) (?P<s2>people|students?|visitors|staff)) "
                 r"(?:(?P<x>is|are|was|were|am|can|could|will|should|must|may) )?(?P<r>\w.*)$")
_ONE = re.compile(r"(?i)^(?:whether|if) (?P<s>it|he|she|(?:the|an?|my|your|our|this|that) (?:[\w'-]+ ){0,2}?[\w'-]+) (?P<v>[a-z]{2,}[a-rt-z]s|[a-z]+es) (?P<r>.+)$")
_KNOW = re.compile(r"(?i)know|understand|learn|find out|curious|interested|idea|clarify|inform|wondering|ask")


def direct(q: str) -> str:
    """"whether the scale is right" -> "is the scale right"; "why the bin is offline" -> "why is the bin offline"."""
    if (m := _IF.match(q)):
        s, x, r = m["s"], m["x"].lower(), m["r"]
        if x in ("have", "has") and re.match(r"(?i)to\b", r):
            return f"{'does' if x == 'has' else 'do'} {s} have {r}"
        return f"{x} {s} {r}"
    if (m := _WE.match(q)):                                   # "where I find the code" -> "where do I find the code"
        w, s = m["w"] or m["w2"], m["s"] or m["s2"]
        return f"{'' if w.lower() in ('whether', 'if') else w + ' '}{m['x'] or 'do'} {s} {m['r']}"
    if (m := _ONE.match(q)):                                  # "whether the AI needs the graphics card" -> "does the AI need ..."
        return f"does {m['s']} {m['v'][:-2] if re.search(r'(?:o|ch|sh|x|ss)es$', m['v']) else m['v'][:-1]} {m['r']}"
    if (m := _TURNED.match(q)) and not (m["r"] and m["w"].lower() in ("what", "who")
                                        and not re.match(r"(?i) (?:and|or|for|in|of|on|at|here|now|like|simply|exactly|actually|really|about|called|made|doing)\b", m["r"])):
        return f"{m['w']} {m['x']} {m['s']}{m['r'] or ''}"
    return q


def bare(question: str) -> str:
    """The question without its opening. Unchanged when no known opening stands there."""
    whole = question.strip()
    q, last, known, role = whole, "", False, False
    for _ in range(6):
        if (m := _ASK.match(q)):
            last, q, known = m.group(0), q[m.end():], True
        elif (m := _WHO_I_AM.match(q)) and (_ASK.match(q[m.end():]) or _WHO_I_AM.match(q[m.end():]) or _Q.match(q[m.end():])):
            q, known, role = q[m.end():], known or not _SMALL.match(m.group(0)), role or bool(m["role"])
        else:
            break
    if not known or role and _MAY.search(q):                  # "and why?" belongs to the talk before; "I am a student, may I ...?" is about students
        return question if role else _plain_end(question)
    q = _STYLE.sub("", _THANKS.sub("", q)).strip(" ,.;:-?!")
    if len(q.split()) < 2:
        return question
    if not _Q.match(q):                                       # "please explain the door": the thing itself, not a question
        said = re.search(r"(?i)(?:" + _SAY + r")", last)
        verb = "tell me" if not said or _KNOW.search(said.group(0)) else said.group(0)
        verb += " about" if re.search(r"(?i)\b(?:about|in|curious|interested)\W*$", last) and verb == "tell me" and not q.lower().startswith("about ") else ""
        out = f"{verb} {q}" if last else q + ("?" if whole.endswith("?") else "")
        return question if out.lower() == whole.strip(" ?.!").lower() else out
    q = direct(q)
    return q[:1].upper() + q[1:] + "?"


def _plain_end(question: str) -> str:
    """"What does the door do, in simple words?" -> "What does the door do?" """
    cut = _STYLE.sub("", _THANKS.sub("", question.strip()))
    return cut.strip(" ,.;:-?!") + "?" if cut != _THANKS.sub("", question.strip()) and _Q.match(cut) and len(cut.split()) > 2 else question

