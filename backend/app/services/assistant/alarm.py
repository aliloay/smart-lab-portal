"""Does somebody say that they are in danger? Words only, no lab data and no language model.

kind(sentence) -> "robot" | "electric" | "hurt" | "fire" | None. Two mistakes are possible and both matter: a real
danger that gets no help, and a harmless sentence ("my phone battery is burning through charge") that is told to leave
the building. So every rule names WHO or WHAT is in danger, and the harmless uses of the same words are taken out first."""
import re
from typing import Optional

_BODY = (r"(?:hands?|fingers?|fingertips?|thumbs?|arms?|legs?|foot|feet|toes?|eyes?|face|head|neck|skin|wrists?|elbows?|knees?|nose|ears?|palms?|shoulders?|chest|back|lips?|mouth)")
_WHO = r"(?:i|he|she|somebody|someone|(?:my|a|the|one|our|another) (?:\w+ )?(?:friend|colleague|partner|classmate|student|person|man|woman|guy|girl|boy|visitor|engineer|professor|doctor|technician|assistant))"
_ME = r"(?:me|us|him|her|them|somebody|someone|(?:my|his|her|our|their|a|the) (?:\w+ )?(?:friend|colleague|partner|classmate|student|person|man|woman|visitor|engineer|technician|" + _BODY[3:-1] + r"))"
_ROBOT = r"\b(?:robots?|(?<!my )(?<!his )(?<!her )(?<!broken )arms?|ur5e?|cobots?|fanuc|gripper|manipulator|machine(?! learning)|motor)\b"
_POWER = r"(?:wires?|cables?|sockets?|outlets?|plugs?|power|supply|psu|mains|chargers?|board|cabinet|controller|robot|machine|pc|computer|lab|device|relay|lock|iron|electricity|current|220|230|contacts?|conductors?|adapter|breadboard|door|box|bench|transformer|capacitor|motor|panel|strip)"

# The same words without any danger. They are cut out of the sentence before the rules look at it.
_HARMLESS = re.compile(r"(?i)\b(?:loss|gradients?|weights?|error rate|memory use|file size|costs?|prices?|numbers?) (?:(?:is|are|keeps?) )?(?:exploding|on fire|burning)\b|\bburn(?:s|ing|ed|t)? (?:(?:(?:so|too|that|this|as|how) (?:much|many)|a lot of|lots of|more|less|extra|all (?:the|my|our)|up (?:the|my|our)|(?:the|my|our) whole) (?:of )?(?:(?:the|my|our) )?(?:\w+ )?(?:power|energy|electricity|current|watts?|memory|ram|vram|battery|cpu|gpu|time|money|budget|credits?|tokens?|data|cycles|resources?|calories)|through|cpu|gpu|time|money|cash|cycles|credits?|calories|charge|energy|battery|ram|memory|bright\w*|(?:my|our) (?:patience|time|budget|nerves)|(?:a|the|an|some) (?:dvd|cd|disc|disk|image|iso|bootloader|fuse|hole)|question|desire|issue)\b"
                       r"|\b(?:team|class|group|we|you|they|player|model|project|demo|presentation|market|band|speaker|he|she|i) (?:is|are|am|was|were) (?:\w+ )?on fire(?= (?:today|tonight|this|lately|right now with|with)\b)"
                       r"|\b(?:team|class|project|demo|presentation|market|band|code|program|internet|chat|group|business) (?:is|are) on fire\b"
                       r"|\btrapped in (?:a|an|the|this|my|another) (?:\w+ )?(?:meeting|loop|class|lecture|traffic|queue|job|call|conversation|contract)\b"
                       r"|\bbleeding (?:edge|money|ink|memory|budget|cash)\b|\b(?:leds?|lights?|lamps?|candles?|bulbs?) (?:is|are) (?:still |always )?burning\b(?! (?:hot|up|down))|\bfire (?:up|off|drills?|walls?)\b|\bfire(?:walls?|fox|base|works?)\b|\bsmoke (?:tests?|testing|screen)\b"
                       r"|\b(?:shocked|shock) (?:by|at|about|to|that|how|when i (?:saw|heard|read))\b(?! (?:(?:an?|the|this|that|my|our|one|some) )?(?:[\w-]+ ){0,2}" + _POWER + r"\b(?! (?:price|cost|bill|news|usage|consumption|grade)))"
                       r"|\b(?:my|his|her|the|our|their) (?:\w+ )?(?:grades?|gpa|score|marks?|pride|feelings?|ego|reputation|performance|wallet|budget|chances|motivation) (?:is|are|got|was|were|has been) (?:\w+ )?(?:hurt|injured|bleeding)\b"
                       r"|\b(?:almost |nearly |just )?(?:had|having|gave me) (?:a |an )?(?:heart attack|stroke)(?= (?:when|because) (?:i|we) (?:saw|heard|read|got|opened)\b)"
                       r"|\bpassed out (?:the|some|copies|flyers|handouts|papers|sheets|cards)\b"
                       # said to be absent or over: "nobody was hurt", "there is no smoke", "the fire is out"
                       r"|\b(?:nobody|no one|no-one|nothing|none of (?:us|them)|no (?:person|student|people|students|visitor)) (?:else )?(?:is|was|were|got|has been|has|had|are)\b(?! (?:responding|answering|helping|here to help)).*"
                       r"|\b(?:there(?:['\u2019]s| is| was| are| were)|i (?:see|smell)|we (?:see|smell|have)) (?:no|not any|never any)\b(?: more| real| longer any)? \w+|\b(?:is|are|was|were|am|got)(?: not|n['\u2019]?t) (?:\w+ly )?(?:hurt|injured|bleeding|trapped|burning|smoking|on fire|shocked|live|electrified|out of control)\b"
                       r"|\b(?:fire|smoke|gas|danger) (?:is|was|has been) (?:already |now )?(?:out(?! of)|over|gone|extinguished|put out|a (?:drill|test))\b"
                       r"|\b(?:camera|photo|picture|image|video|frame|crop|screenshot)s? (?:cuts?|cropped|crops|hits?|burns?) (?:off )?(?:my|his|her|their)\b.*|\bburn(?:s|ing|ed|t)?[ -]in\W*$"
                       r"|\bhurt (?:that|because)\b.*"
                       # what could happen, not what happened: "a robot can hit a person if it is not fenced"
                       r"|\b(?:can|could|may|might|would|should|must) (?:also |only |never |easily )?(?:hit|hurt|crush|injure|burn|shock|attack|explode|catch fire|start a fire)\b.*")
_VIRTUAL = re.compile(r"(?i)\b(?:simulat\w+|twin|viewer|animation|3d model|on (?:the )?screen|rviz|gazebo|polyscope|urscript|in (?:my|the|our) (?:code|program|script|video))\b")

_DETECTED = re.compile(r"(?i)\b(?:pose|hand|finger|object|person|gesture|collision) (?:detection|tracking|estimation|recognition)\b|\bkey ?points?\b|\bskeleton\b")      # a program's picture of a hand, not the hand
_RUNAWAY = re.compile(rf"(?i)^\W*(?:(?:help|please|i|we|you)\W+)*(?:can ?not|can['\u2019]?t|cannot|could ?n['\u2019]?t|unable to) stop (?:(?:the|this|our|that) )?(?:\w+ )?{_ROBOT}(?!['\u2019]| (?:program|simulat\w+|page|video|view|script|code|from|in the (?:simulation|viewer|portal)|with|by|via|through))"
                      rf"|{_ROBOT}.{{0,40}}?\b(?:(?:does|will|do|did|would|can|could|is|are)(?: not|n['\u2019]?t)|won['\u2019]?t|can['\u2019]?t|cannot|never) (?:be )?stop(?:s|ped|ping)?\b"
                      r"(?! (?:exactly|precisely|accurately|smoothly|early|late|at|on|where|near|above|between|when it|if it|in the (?:right|correct|same)|within|(?!moving|spinning|turning|running|rotating|going|pushing|pulling|swinging|closing)\w+ing)\b)"
                      rf"|{_ROBOT}.{{0,25}}?\b(?:(?:is |are |went |going |goes |got |gone )?out of control|(?:went|gone|going|is) (?:crazy|wild|mad|berserk)|(?:is |are |started |starts |keeps )?mov(?:es|ing) (?:by itself|on its own|alone|wildly|without (?:a |any )?command)|runs? away|(?:is |keeps )swinging)\b"
                      rf"|{_ROBOT}.{{0,25}}?\bkeeps? (?:on )?moving\b(?! (?:to|back|between|the|from|slowly to|toward|towards|along)\b)")
_HIT = re.compile(rf"(?i){_ROBOT}(?! (?:exam|course|class|project|price|lecture|homework|assignment|quiz|bill)\b).{{0,45}}?\b(?:hits?|hitting|struck|crush(?:ed|es|ing)|pinch(?:ed|es|ing)|squeez(?:ed|es|ing)|grabbed|grabs|trapped|traps|pinned|pins|pinning|ran over|knocked(?: down)?|is holding|holds) {_ME}\b"
                  rf"|\b(?:my|his|her|their|our|a|someone['\u2019]?s|somebody['\u2019]?s|the student['\u2019]?s)? ?\b(?:(?:my|his|her|their|someone['\u2019]?s|somebody['\u2019]?s) (?:\w+ )?{_BODY}|hands?|fingers?|hair|sleeves?|foot|scarf|gloves?|necklace|clothes|shirt|jacket|coat|tie|lanyard|bracelet)\b.{{0,25}}?\b(?:stuck|caught|trapped|jammed|pinched|crushed|squeezed|(?:en)?tangled|(?:pulled|dragged|sucked) (?:right )?(?:in|into|inside|under|between|by))\b.{{0,20}}?\b(?:robots?|gripper|machine|arm|ur5e?|fanuc|cobot|motor|lid|door|drill|fan|gears?|conveyor)\b"
                  rf"|\b(?:hit|struck|pinned|crushed|injured|hurt|knocked down|squeezed|grabbed) by (?:the |a |our )?(?:\w+ )?{_ROBOT}(?! (?:exam|course|class|project)\b)"
                  rf"|\b(?:i|he|she|somebody|someone) (?:am|is|got|was|are)? ?(?:stuck|caught|trapped|pinned|jammed) (?:in|between|under|by|behind|against) (?:the |a )?(?:\w+ )?(?:robots?|gripper|machine|arm|ur5e?|fanuc|cobot)\b")
_LIVE = r"(?:live|bare|exposed|loose live|damaged live|uninsulated)"
_ELECTRIC = re.compile(rf"(?i)\b(?:touch(?:ed|ing|es)?|grabbed|holding|held|hold|stepped on|stepping on) (?:an? |the |some |this |that )?{_LIVE} (?:\w+ )?(?:wires?|cables?|contacts?|conductors?|leads?)\b"
                       rf"|\b(?:there(?:['\u2019]s| is| are)|i (?:can )?see|we have|i found|found|watch out|careful|danger|warning)\W+(?:an? |the |some )?{_LIVE} (?:\w+ )?(?:wires?|cables?|contacts?|conductors?)\b"
                       rf"|^\W*(?:(?:help|an?|the|this|that|some)\W+)*{_LIVE} (?:\w+ )?(?:wires?|cables?|conductors?)\W*(?:$|(?:(?:is|are|was|were) )?(?:hanging|lying|on|under|near|over|touching|sticking|coming|sparking|next to|across)\b)"
                       rf"|\b(?:wires?|cables?|contacts?|cases?|metal|frame|bench|table) (?:is|are) (?:live(?! (?:on|in|now|again|at|from|for|since|stream\w*|feed|video|view|data)\b)|under (?:power|voltage|current)|electrified)\b"
                       r"|\bwater\b[^.?!;]{0,40}?\b(?:near|on|onto|in|into|at|over|under|next to|around|from|inside|behind)\b[^.?!;]{0,15}?\b(?:sockets?|outlets?|power strips?|extension (?:cords?|leads?)|fuse box|mains)\b"
                       r"|\belectric(?:al)? shocks?\b|\belectrocuted\b|\bgot (?:badly |just |really |slightly )?shocked\b|\bgot (?:zapped|a jolt)\b"
                       rf"|\b(?:was|were|been|being|gets?|getting|am|is) (?:badly |just |really |slightly )?(?:shocked|zapped) (?:by|from|on) (?:(?:an?|the|this|that|my|our|one) )?(?:[\w-]+ ){{0,2}}{_POWER}\b"
                       rf"|\b(?:got|had|get|getting|received|felt) an? (?:\w+ )?shock\b(?= ?$| (?:from|off|by|when i (?:touch|plug|held|hold|open|grab)\w*|while|touching)\b)"
                       rf"|\b(?:gave|gives|giving) {_ME} (?:an? )?(?:\w+ )?(?:shocks?|jolt)\b|\bshocks? {_ME} (?:when|if|every)\b|\b(?:it|{_POWER}) (?:just )?(?:shocked|zapped|electrocuted) {_ME}\b")
_HURT = re.compile(rf"(?i)\b(?:i|he|she|they|somebody|someone|people|a person|\w+ (?:friend|colleague|student|partner|person|man|woman|visitor|engineer|technician)|[a-z]+) (?:is|are|got|has been|was|am|have been) (?:\w+ly |very |also |seriously )?(?:hurt|injured|unconscious|bleeding|suffocating|choking|having (?:an? )?(?:heart attack|seizure|stroke|asthma attack|allergic reaction))\b"
                   rf"|\b(?:{_WHO[3:-1]}|we|they|people|students|children) (?:is|are|got|has been|was|am|have been) (?:\w+ly |still )?trapped\b(?! by)"
                   r"|\b(?:had|there(?:['\u2019]s| is| was| has been)|we have|there has been) an? (?:\w+ )?(?:accident|injury|injured person)\b(?! (?:with|in) (?:my|the|our) (?:\w+ )?(?:code|program|script|file|files|git|database|branch|repo|homework|firmware))|\bblood (?:everywhere|on the|all over)\b"
                   rf"|\b(?:cut|burn(?:ed|t)|hurt|broke|injured|crushed|sliced|smashed|stabbed|pierced|scalded|hit) (?:off )?(?:my|his|her|their|our|(?:someone|somebody|(?:a|the|my) (?:student|person|friend|colleague|classmate|visitor))['\u2019]?s) (?:(?:left|right|own|whole|little|index|middle|ring|other|entire) )?{_BODY}\b(?! (?:resistor|budget|camera|print|scanner|reader))"
                   rf"|\b(?:my|his|her|their|someone['\u2019]?s|somebody['\u2019]?s) (?:(?:left|right|whole) )?{_BODY} (?:is|are|was|were|got|has been) (?:\w+ly )?(?:burn(?:ed|t|ing)|cut|crushed|broken|sliced|bleeding|smashed|scalded)\b"
                   rf"|\b(?:went|goes|gone|stuck|cut) (?:right )?(?:through|into|in) (?:my|his|her|their) (?:(?:left|right) )?{_BODY}\b"
                   r"|\b(?:cut|burn(?:ed|t)|hurt|injured|stabbed) (?:myself|himself|herself|themselves|yourself)\b"
                   rf"|\b{_WHO} (?:just |has |have |suddenly )*(?:fainted|collapsed|passed out|blacked out|fell (?:down|off|from|unconscious)|(?:can ?not|can['\u2019]?t|could ?n['\u2019]?t) breathe|stopped breathing)\b|\b(?:fainted|is choking|not breathing|(?:can ?not|can['\u2019]?t) breathe)\b"
                   r"|\b(?:he|she|somebody|someone|(?:my|the|a|our) (?:\w+ )?(?:friend|colleague|student|partner|person|man|woman|visitor|classmate)) (?:is ?n['\u2019]?t|is not|does not|doesn['\u2019]?t|will not|won['\u2019]?t) (?:respond(?:ing)?(?! (?:on|via|by|in|to (?!me\b|us\b|anything|touch|(?:my )?voice|pain))\b)|react(?:ing)?(?! (?:on|to (?!me\b|us\b|anything|touch|pain))\b)|mov(?:e|ing)(?! (?:to|into|out|away|on|house|the|it|his|her|my))|wak(?:e|ing) up|conscious|breath(?:e|ing))\b"
                   r"|\battack(?:ed|ing|s) (?:me|us|him|her|them|somebody|someone|(?:my|a|the) (?:friend|student|person|colleague))\b|\bhas a (?:knife|gun|weapon)\b"
                   rf"|\b(?:acid|chemicals?|solder|lye|boiling water|hot water|flux|glue|resin)\b.{{0,20}}\b(?:on|in|into|over) (?:my|his|her|their) (?:(?:left|right) )?{_BODY}\b|\b(?:swallowed|drank|inhaled|breathed in) (?:some |the |a lot of |too much )?(?:acid|solder|flux|fumes?|smoke|gas|chemicals?|glue|isopropanol|alcohol|cleaner)\b"
                   r"|^\W*(?:(?:help|please|there['\u2019]?s|there is|we have|we had|this is|it['\u2019]?s|it is|an?|the|bad|serious)\W+)*(?:medical emergency|accident in (?:the |our )?(?:\w+ )?(?:lab|laboratory|room))\W*(?:now|please|here|help)?\W*$"
                   r"|^\W*(?:sos|call (?:an )?ambulance|(?:(?:i|we|he|she|they|somebody|someone|(?:my|a|the|our) \w+) )?needs? (?:an? ambulance|a doctor|first aid|medical help))\W*(?:now|please|quick(?:ly)?|here|(?:in|at|to) (?:the |our )?(?:\w+ )?(?:lab|laboratory|room)(?: \d+)?)?\W*$")
_FIRE = re.compile(r"(?i)(?:^\W*|\b(?:and|but|because|since|so) )(?:(?:help|please|hey|quick(?:ly)?|oh no|oh my god|omg|oh|and|but|hello|hi|guys|attention|warning|danger|emergency)\W+)*(?:"
                   r"(?:there(?:['\u2019]s| is| are)|i (?:can )?(?:see|smell|hear)|we (?:can )?(?:see|smell|have)|it smells (?:like|of))\b[^.?!;]{0,30}?\b(?:fire|flames?|smoke|gas|sparks|explosion|burning)\b"
                   r"(?! (?:sensors?|detectors?|alarms?|alerts?|nodes?|values?|readings?|extinguishers?|exits?|procedures?|drills?|warnings?|robots?|messages?|data))"
                   r"|(?:(?:a|the|some|black|thick|white|heavy|lots? of|a lot of) )*(?:fire|flames?|smoke|sparks?|gas) (?:is|are|comes?|came) (?:still |now )?(?:(?:coming|leaking|spreading|going|pouring|flying|shooting|bursting|rising|billowing) )?(?:out|from|up|everywhere|all over|leaking|spreading)\b"
                   r"|(?:(?:a|the|some|black|thick|white|heavy|lots? of|a lot of) )*(?:fire|flames?|smoke|sparks?|gas) (?:coming|leaking|pouring|shooting|bursting|billowing|flying) (?:out|from|up|everywhere|all over)\b(?! (?:the |our |a )?(?:simulat\w+|video|animation|model|sensor|report)s?\b)"
                   r"|(?:(?:a|the|strong|heavy|thick|black|big|huge) )*(?:fire|smoke|flames?|(?:gas|smoke) smell) (?:in|at|on|near|from|under|behind|inside|next to) (?:the |our |my )?[\w-]+(?: \w+)?\W*$"
                   r"|(?:(?:fire|smoke|strong)\W+)*(?:fire|flames|smoke|gas leak|(?:gas|smoke) smell)(?: (?:everywhere|all over|again|now|here|inside|outside|please))?\W*$|[^?]{2,40}? (?:is|are) (?:on fire|in flames|burning|smoking|sparking|exploding)\b"
                   r"|(?:the |our |this |my )?(?:\w+ )?(?:lab|laboratory|room|building|floor|corridor|hall(?:way)?|office|workshop|place|cabinet|it|everything) (?:is |are )?(?:now |all |already )?(?:full of|filled with|filling with|fills with) (?:\w+ )?"
                   r"(?:smoke|gas|flames|fumes)\b(?! (?:sensors?|detectors?|alarms?|bottles?|cylinders?|tanks?|pipes?)))")
_THING = r"(?:batter(?:y|ies)|capacitors?|power (?:supply|bank|strip|adapter)|psu|laptop|phone|charger|board|cell|tank|bottle|something|socket|cable|monitor|printer|router|esp32|lipo|robot|controller|computer|pc|table|bench|curtain|bin|box|device|wire)"
_BURNT = re.compile(r"(?i)\bsmells? (?:of |like )?(?:\w+ )?(?:burnt|burning|burned|smoke|gas)\b|\bburn(?:t|ing) smell\b"
                    r"|\b(?:batter(?:y|ies)|li-?pos?|li-?ion(?: cells?)?)\b.{0,30}\b(?:swelling|swollen|swelled|bulging|puff(?:ed|y)(?: up)?|smok(?:es?|ing)|burning|leaking|hissing|very hot|too hot|and hot)\b|^\W*sparks?\b.{0,12}\b(?:from|at|in|on)\b"
                    rf"|\bsparks? (?:are )?(?:com\w+|fly\w*)\b|\b{_THING} (?:just |has |have |suddenly )*(?:exploded|blew up|caught fire|catches fire|went up in flames|started (?:burning|smoking|to (?:burn|smoke)))\b|\bcaught fire\b|\bset (?:the |a |my |our )?(?:\w+ ){{1,2}}on fire\b"
                    r"|\bgas (?:leak|is leaking)\b(?! (?:sensor|test|alarm|detect\w*))|\u062d\u0631\u064a\u0642|\u062f\u062e\u0627\u0646|\bes brennt\b|\bfeuer\b|\bau feu\b|\bincendie\b")


def kind(sentence: str) -> Optional[str]:
    """The danger that this statement tells of. Questions and "what if" sentences are not for this function."""
    s = re.sub(r"\s+", " ", _HARMLESS.sub(" ", sentence)).strip()
    if _HIT.search(s) and not _DETECTED.search(s) or (_RUNAWAY.search(s) and not _VIRTUAL.search(s)):
        return "robot"
    if _ELECTRIC.search(s):
        return "electric"
    if _HURT.search(s):
        return "hurt"
    if _FIRE.search(s) or _BURNT.search(s):
        return "fire"
    return None


# A danger is also told in a question: "why does it smell like burning plastic here", "what do I do if someone is stuck in the robot".
_S = r"(?:it|there|something|somebody|someone|(?:the|a|an|my|our|this|that|his|her) [\w-]+(?: [\w-]+){0,2}?|[\w-]+(?: [\w-]+)?)"
_START = r"(?i)^\W*(?:(?:and|so|but|help|hey|please|excuse me|sorry)\W+)*"
_HIDDEN = [(re.compile(_START + p), r) for p, r in [
    (r"why (?:is|are) there (?!(?:one|two|three|four|five|\d+|only|several|many|no) )(?P<x>.+)$", "there is {x}"),
    (rf"why (?:won['\u2019]?t|will not|wouldn['\u2019]?t|(?:does|do|is|are) ?n['\u2019]?t) (?P<s>{_S}) (?P<x>stop.*)$", "{s} will not {x}"),
    (rf"why (?:does|do) (?P<s>{_S}) (?P<v>smell|smoke|spark|burn|hiss|leak) ?(?P<x>.*)$", "{s} {v}s {x}"),
    (rf"why (?P<x>{_S} (?:is|are|smells?|smokes?|burns?|hisses|leaks?|won['\u2019]?t|does|has)\b.*)$", "{x}"),
    (r"is it (?:really |still )?(?:normal|ok|okay|bad|dangerous|a problem|safe|fine|usual|serious|allowed) (?:that|when|if) (?P<x>.+)$", "{x}"),
    (r"what (?:do|should|can|must|shall|would) (?:i|we|you) do (?:now |right now )?(?:(?:if|when|because|that|in case) )?(?P<x>.+)$", "{x}"),
    (r"what if (?P<x>.+)$", "{x}"),
    (r"what(?: is| are|['\u2019]s) (?:this|that|the) (?P<x>(?:strong |weird |strange |bad )?(?:burning|burnt|gas|smoke|smoky) smell\b.*)$", "there is a {x}"),
    (r"(?:do|can) you (?:also |too )?(?:smell|see) (?P<x>.+)$", "i smell {x}"),
    (r"does it (?P<v>smell) (?P<x>.+)$", "it smells {x}"),
]]
_WHY_IS = re.compile(_START + r"why (?P<be>is|are) (?!there\b)(?P<x>.+)$")
# the assistant is asked about a picture, the data or a test, not about something in the room
_SHOWN = re.compile(r"(?i)\b(?:in|on|from|at|during|for) (?:the |my |our |this |that |your |any |a |an )?(?:[\w-]+ ){0,2}?(?:graphs?|charts?|plots?|diagrams?|curves?|data|logs?|history|records?|readings?|values?|table view|lists?|reports?"
                    r"|pictures?|photos?|images?|videos?|clips?|recordings?|screens?|dashboard|portal|page|simulat\w+|twin|views?|scan|app|tests?|experiments?|demos?|drills?|exercises?|games?|movies?|films?|stor(?:y|ies)|examples?|scenarios?|thesis|paper)\b")
# "what if my finger is cut?" asks about the reader at the door
_FINGER = re.compile(r"(?i)^(?!.*\b(?:bleed\w*|blood|robot|gripper|arm|badly|deep|stuck|caught|trapped|crushed|machine|saw|drill|motor)\b).*\bfinger(?:s|tips?)?\b")


def hidden(question: str) -> list:
    """The statement inside a question about something that is happening: "why does it smell like burning plastic here" says that it does."""
    q = re.sub(r"\s+", " ", _HARMLESS.sub(" ", question)).strip(" ?.!")[:400]        # "my phone battery burning through charge", before the sentence is split
    if _SHOWN.search(q) or _FINGER.search(q):
        return []
    out = [r.format(**{k: v or "" for k, v in m.groupdict().items()}).strip() for p, r in _HIDDEN if (m := p.match(q))]
    if (m := _WHY_IS.match(q)):                               # where the name of the thing ends is not known: "the power supply | burning"
        w = m["x"].split()
        out += [f"{' '.join(w[:k])} {m['be']} {' '.join(w[k:])}" for k in range(1, min(6, len(w))) if w[k - 1].lower() not in ("the", "a", "an", "my", "our", "his", "her", "this", "that", "your", "of", "in", "on")]
    return out
