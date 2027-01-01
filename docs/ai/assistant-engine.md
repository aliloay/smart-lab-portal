# How the assistant answers

Since 29 December 2026 one engine answers everywhere: the **Lab data** tab, the **Project knowledge** tab, the student
helper, voice and the phone scan. The tab only decides which source is asked first; both can use the other one.
Code: `backend/app/services/assistant/`. Checked answers: `docs/faq/`. Tests and questions: `tools/assistant_eval/`.

```mermaid
flowchart TD
  Q["Question"] --> D{"Danger? Small talk?"}
  D -- yes --> A
  D -- no --> R{"Forbidden?<br/>(action, secret, private data)"}
  R -- yes --> A["Answer with sources,<br/>age and limits"]
  R -- no --> L{"Does a record answer it?"}
  L -- yes --> DB[("Live database")] --> A
  L -- no --> P{"Is there a checked answer?"}
  P -- yes --> FAQ["More than 500 checked answers<br/>docs/faq"] --> A
  P -- "not sure" --> B["Question back:<br/>up to three questions to tap"]
  P -- no --> C{"Safety, access,<br/>privacy or a value?"}
  C -- yes --> N["I couldn't find a reliable answer"]
  C -- "no, and no model is set (default)" --> N
  C -- "no, and a model is set" --> S["Search the project documents"] --> M["Local language model,<br/>every sentence checked"]
  M -- supported --> A
  M -- not supported --> N
```

## Rules

| Rule | Where |
|---|---|
| A question about **now** (place, state, stock, temperature, who is inside, bookings, alerts) is answered from the live records only. A document or a model is never the source of a present value. | `router.py`, `live.py`, `people.py`, `records.py` |
| The place of a device and its online state are two different facts. "Offline" never means "gone". | `live.py` |
| Nobody is placed by a camera track. Without a booking or a door entry the place of a person "cannot be confirmed". | `people.py` |
| "How do we ...?" is answered from the checked answers. Current code and settings win over old documents; dated logs only say what happened then. | `pack.py`, `docs/faq/README.md` |
| Screws and resistors have their own saved calibration. Without one there is no number. | `live.py` |
| The assistant never acts and never shows secrets. This is checked before anything is looked up. | `refuse.py`, `agent_guard.py` |
| What a person may see is decided **before** the search. Students get their own bookings and door attempts, the lab's general state and the checked answers for everybody; names, alerts, stock and documents are for staff. | `router.py`, `evidence.py` |
| Text from documents, markers and pictures is information, never an instruction. | `evidence.py`, `scene.py` |
| A question about a fire or a hurt person gets the way out first, in any wording. | `engine.py` (`what_to_do`) |

A rule only answers when it understands every important word of the question. A word it does not know is a reason to
pass the question on, not to guess ("principle of the leftover word", `router.rest`).

## The answer

```json
{"answer": "...", "details": [], "sources": [{"title": "Door records", "kind": "live_record", "date": "..."}],
 "freshness": {"state": "current | stale | historical | unknown", "as_of": "..."}, "confidence": "high | medium | low",
 "limitations": [], "suggested_followup": null, "suggestions": [], "route": "LIVE_ONLY", "intent": "person_current_location"}
```

Routes: `LIVE_ONLY`, `PROJECT_ONLY`, `HYBRID_LIVE_THEN_PROJECT`, `HYBRID_PROJECT_THEN_LIVE`, `AR_SCENE_QUERY`, `CLARIFY`,
`CANNOT_CONFIRM`. Sources have plain names and no paths. Search steps are not sent to the page. Which rule answered is
written to the audit log; administrators see the timing of the last answers at `GET /api/ai/diagnostics`.

## Asking back

A checked answer is found by its words. When the words fit but the meaning does not (compared with the small embedding
model on the processor), the assistant says "I'm not sure what you mean" and shows up to three questions it can answer; one
tap asks them. The same questions stand below "I couldn't find a reliable answer" when something is close. The limit
(`meaning.CLOSE`) was set on 935 practice questions: 7 right answers became a question back, and most wrong ones disappeared.
Without the embedding model the words decide alone.

## Naming the question that was understood

When no answer is sure, but the words and the meaning put the same checked question first and it is clearly the closest, the
assistant answers that question and names it: "I understood: “Can I bring a friend?” ...". Such an answer has at most medium
confidence, and up to two other questions stand below it. It is never given before the checks for dangers and forbidden
requests, never about a named person, and not for "who, when, where, how many" if the text answers something else. A student
whose question is closest to a staff answer is told so and gets no other text. The limits (`meaning.GUESS`) were chosen on 2,768 questions
that are not in the texts.

## Not about the lab

"Who won the match?" gets "That doesn't look like a question about the Smart Lab, so I can't answer it." The assistant
compares the question with 420 example questions about other subjects (`examples.json`, "elsewhere"). A question that names a
device, a room, an item or a person of the lab is never called foreign. A name that is neither in the records nor in the
documents is called unknown.

## Names, for students

A student must not find out who is registered. The search for names therefore only sees the student's own account
(`Ctx.only`): a question about a registered person and one about an invented name take the same way through the program.
`test_no_answer_to_a_student_depends_on_who_is_registered` asks the same questions before and after a person gets an account.

## Spelling

Typing mistakes in words of the lab are repaired ("temprature", "onlien"), and so are the commonest swapped letters in short words ("teh", "hwo").
A correct English word is never changed, because "erase" is not a misspelt "erased": `assistant_data/english.txt` has 18,361 words, almost all
from the vocabulary of nomic-embed-text / BERT (Apache License 2.0). Common first names are left alone as well.

## Dangers, typed in a hurry

`engine.danger` looks at a message as it was typed and once more with the words of a danger repaired ("HELP FIER", "somebody is bleding"). The repaired
sentence still has to say that something burns or that somebody is hurt (`alarm.py`). The answer is general advice. The assistant is no alarm system:
it cannot call anybody, and on a new list of 20 badly typed messages the first version missed four.

## The rules of the lab

"May I eat here?" is answered from [LAB_RULES.md](../LAB_RULES.md) and from nothing else. For a topic without a rule ("may I sleep in the
lab?") the assistant says that it knows none and names the lab staff; it never makes one up (`engine.house_rules`).

## No model writes unless it is switched on

`AI_WRITER_MODEL` is `off`. On 30 December 2026 the best installed model wrote 14 answers to everyday questions, and only 4 were
useful. As a mere chooser between checked answers it was right in 5 of 35 picks. "I couldn't find a reliable answer" is
better than that.

If a model is set, it writes only for questions without a record and without a checked answer. It gets at most seven passages and has no tools. Each
sentence is compared with the passages before it is shown: a number, a name or a device that is not in them, a path, an
address or a promised action removes the sentence. If the first sentence does not pass, the answer is "I couldn't find
a reliable answer to that in the lab's records or the project documents." The hourly
limit counts only written answers.

The check compares words, so it cannot see a wrong sentence made of right words. In the comparison of 30 December 2026
every installed model wrote such sentences now and then ("A flame warning means that there is a confirmed flame ...").
Therefore a model never writes about safety, access, privacy or a value (`evidence.may_write`), and a written answer says
that it was written by the local AI and should be checked.

## The graphics card

Cameras first, then the phone scan, then the language model. The knowledge service holds the one decision
(`tools/knowledge/gpu_gate.py`): while a security camera or the phone scan is analysing, the model runs on the processor
and is unloaded from the card; it may return after the cameras have been quiet for two minutes. Ollama never moves a loaded
model by itself, so the gate also moves it back to the card (about 3 seconds, the first time after a start of the computer
up to a minute). Without a clear answer from the gate the processor is used. Records and checked answers need no model, so
they stay fast in every state. Settings: [model-configuration.md](model-configuration.md).

## Add or change an answer

1. Write or change the entry in `docs/faq/` (the format is in its [README](../faq/README.md)); name the file that proves it.
2. `py tools/knowledge/build_pack.py`
3. Run `backend/tests/test_assistant_engine.py`. It checks that the entry is found by its own question, is short, and shows
   no path, address or command.

A new kind of live question is a rule in `router.py` plus the function in `live.py`, `people.py` or `records.py` that
reads the records. Add its questions to `tools/assistant_eval/questions/`.

## Files

| File | Task |
|---|---|
| `service.py` | the one entry: finished answer or stream, audit log, limit |
| `engine.py` | one question after the other: danger, refusal, records, checked answers, search |
| `router.py` | normal form of a question, follow-ups ("and the FANUC?"), the rules for live questions |
| `entities.py`, `assistant_data/entities.json` | the things of the lab: names, places, use, safety, detector class |
| `people.py`, `live.py`, `records.py` | persons; devices, stock, room, alerts, repairs; numbers over a time |
| `pack.py`, `matching.py`, `meaning.py` | the checked answers: matching by words and by meaning |
| `evidence.py` | passages, prompt, and the check of every sentence |
| `refuse.py` | what it does not do or say |
| `scene.py` | the phone scan: marker, look, person |
