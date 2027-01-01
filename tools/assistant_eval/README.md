# Test questions for the assistant

Everything here runs against a private copy with an invented laboratory, never against the live portal.

| File | Task |
|---|---|
| `questions/*.jsonl` | the questions: wording, expected route, facts that must be there, facts that must not |
| `questions/CORRECTIONS.md` | every change after the freeze of 29 December 2026, with the reason |
| `fixture.py` | fills the test database (`day`, `screws`, `stale`, `hazard`, `empty`); `beat` keeps its devices reporting |
| `offline.py` | asks the engine directly, without a language model (about a minute for all questions) |
| `run_eval.py` | asks a running copy over HTTP; refuses the ports of the live portal |
| `score.py` | judges the answers and lists the wrong ones (`--show wrong`) |
| `passage_bench.py` | do the passages found for a question hold the expected facts? |
| `embed_compare.py` | compares embedding models for matching by meaning |
| `bench_models.py` | compares language models on questions without a checked answer |
| `fake_cameras.py`, `gpu_switch_test.py` | invented cameras and the test of the camera-first rule for the graphics card |
| `bench_speed.py`, `vision_load.py` | speed of the language models on the processor and on the card, alone and while one or two camera detectors work |
| `compare.py` | old and new version side by side: every question with both answers, right or wrong, and the time |
| `older_52.jsonl` | the 52 questions of the comparison of November 2026, judged against today's records |
| `ar_pictures.py`, `decode_qr.mjs` | the phone scan with real lab pictures: detector, marker reading, card and answer |
| `make_clip.py` | makes the camera clips for the browser test `frontend/e2e/scan_measure.mjs` |

Two browser tests belong to it: `frontend/e2e/assistant_window.mjs` (both tabs and the student window, computer and phone
size) and `frontend/e2e/scan_measure.mjs` (camera pictures, time of a look, position of the label after turning the phone).
On the phone page an administrator finds the same measurements under "Measured speed".

After building a new search index, run `py tools/knowledge/agent.py --prepare` once; otherwise the first questions wait.

A question row:

```json
{"id": "door-03", "category": "door", "split": "dev", "user_question": "How does two-factor door authentication work?",
 "paraphrases": ["Explain the two steps at the door"], "tabs": ["lab", "project"], "role": "staff", "scenario": "day",
 "expected_route": ["PROJECT_KNOWLEDGE"], "expected_intent": ["door_authentication"],
 "expected_facts": ["Step 1 card or QR code names the person", "Step 2 must belong to the same person"],
 "check": {"all": ["\\bQR\\b|card", "finger|face", "same|match"], "none": ["backend (opens|unlocks) the door"]}}
```

`expected_facts` is what a person would check; `check` is the same as regular expressions for `score.py` (`|` separates
allowed wordings). `split: holdout` questions are only used for the final run and never to improve the assistant.
`scenario` is the state of the invented laboratory (`fixture.py`). All people in the questions are invented.
