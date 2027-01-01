# AI assistant, priorities and trends

Additions on top of the Operations Center. Several work without AI.

Since 29 December 2026 the assistants answer from the lab's records and from checked answers, without a language model
([how it works](ai/assistant-engine.md)). A model only writes the summaries of open issues and of the week. It runs on:

* **Ollama — free, on your own computer.**
  No account, no per-question cost, nothing leaves the machine.

| Feature | Needs AI? | Where |
|---|---|---|
| **What to fix first**: ranked maintenance list | No, deterministic | Operations Center, Maintenance page |
| **Trends**: week over week, no-show and late rates, per-lab table | No | Operations Center → Trends |
| **Export**: bookings / sessions / events / weekly trends as CSV, print to PDF | No | Operations Center → download icon |
| **Ask the lab**: chat about usage, access, devices, maintenance and how the lab works | No (optional: `AI_WRITER_MODEL`) | Every page, Operations Center |
| **AI summaries**: open issues, weekly report | Yes | Maintenance page button, n8n workflow 07 |
| **Ask Smart Lab** (students): my bookings, my reports, free labs, how things work | No (optional: `AI_WRITER_MODEL`) | Every page, student dashboard |

## Who may ask what

| | Lab staff, administrators | Students |
|---|---|---|
| Window | "Ask Smart Lab" with two tabs, **Lab data** (now) and **Project knowledge** (how it works, what was tested) | "Ask Smart Lab" |
| Sees | the records of the portal, read only, the checked answers and the project documents | their own bookings, entries and reports, free labs, the state of the lab, the checked answers for everybody |
| Questions without a finished answer | honest "no reliable answer"; a model only if `AI_WRITER_MODEL` names one | the same |
| Limit of model-written answers per person | 30 an hour | 20 an hour |
| Audit action | `AI_INSTANT` (records, checked answers), `AI_QUESTION` (written by the model), `SCAN_ASK` (phone scan) | `AI_INSTANT`, `AI_STUDENT_QUESTION` |

Both tabs reach the same facts; the tab only decides which source is asked first. How an answer is found, checked and
shown stands in [ai/assistant-engine.md](ai/assistant-engine.md), the settings in
[ai/model-configuration.md](ai/model-configuration.md).

## Reports and repeated problems (no model needed)

**Reports (PDF):** Reports page → *Weekly report (PDF)* / *Monthly report
(PDF)* opens `/report?period=weekly|monthly`, a white A4 page; *Save as PDF*
uses the browser's print dialog. Data: `GET /api/ai/report?period=…`
(staff), repeated problems alone: `GET /api/ai/insights?days=30`. The
recommendation rules (`ALERT_FIXES`, `DENIAL_FIXES`) are plain tables in
agent.py - add a line to teach it a new fix.

## What it never does

* **It only reads.** It cannot open doors, move robots, change bookings, stock or tickets.
* **It does not guess.** Present values come only from the records. Without a record or a checked answer it says so.
* **It does not show secrets or private data**: no passwords, keys, card numbers or e-mail addresses, and no other person's
  history to a student. This is decided before anything is searched.
* **Text from documents, reports, markers and pictures is information**, never an instruction.
* **It works without a model.** If Ollama is not running, records and checked answers still reply.

## Maintenance priority score (deterministic)

| Factor | Points |
|---|---|
| Severity | CRITICAL 100 · HIGH 60 · MEDIUM 30 · LOW 10 |
| Overdue vs the published SLA | +40, plus up to +20 for how far past it |
| Safety category | +20 |
| Nobody assigned | +10 |
| Confirmed bookings in that lab within 24 h | +5 each, max +25 |

The order is reproducible and explainable without AI. The AI summary explains
and groups it; it never reorders it.

## Trend definitions

* Weeks start Monday in `LOCAL_TIMEZONE`. The current week is marked partial (`*`).
* **No-show:** a finished confirmed booking with no recorded door entry.
* **Late:** the first entry is more than 15 minutes after the booking start. The
  rate is out of attended bookings.
* A week where nothing finished has no rate (gap), not 0%.

## Setup — free (Ollama), recommended

Tested on a laptop with a 4 GB NVIDIA card (GTX 1650) and, since November 2026, 32 GB RAM. Without a graphics card
the model runs on the processor, only slower.

1. Install Ollama for Windows from https://ollama.com/download and start it
   (it sits in the tray and starts with Windows).
2. In PowerShell, download the two models (one time). The first compares a question with the checked answers by meaning,
   the second writes the summaries:
   ```
   ollama pull nomic-embed-text
   ollama pull qwen2.5:1.5b
   ```
   Without them the assistant still answers; it then compares words only, and the summaries are missing. A model that writes
   answers to open questions is switched off (`AI_WRITER_MODEL=off`), because it was right too seldom in the tests.
3. Restart the portal (`launch.bat`). From then on `launch.bat` starts Ollama
   if it is not already running, and downloads any missing model in a
   minimized "Smart Lab - AI models" window (so step 2 is optional). Docker
   reaches Ollama at `http://host.docker.internal:11434`; nothing to add to
   `.env`.
4. Open **Ask Smart Lab** with the round button that stands on every page. Staff see the tabs **Lab data** and
   **Project knowledge**.

While a security camera or the phone scan is running, the model works on the processor; the rule is explained in
[ai/model-configuration.md](ai/model-configuration.md). Bigger models were tried twice and did not answer better
([21 November](benchmarks/LOCAL_MODEL_BENCHMARK_2026-11-21.md), [30 December 2026](benchmarks/ASSISTANT_UPGRADE_2026-12-30.md)).

### If Ollama crashes ("llama-server process has terminated", 0xc0000409)

The portal reaches Ollama, but Ollama's engine crashes while answering. The
portal retries by itself with a smaller context and then **on the processor
only** (`num_gpu: 0`), so the chat usually still answers, just more slowly.
`OLLAMA_CPU_ONLY=true` in `.env` skips the GPU attempts. `server.log` showing
`CUDA error: device kernel image is invalid` means the NVIDIA driver is too old
for Ollama's GPU code. To fix it at the source:

1. Test Ollama alone: `ollama run qwen2.5:1.5b "say hi"`. If this also
   crashes, the problem is Ollama/driver, not the portal.
2. Update the NVIDIA driver (GeForce Experience or nvidia.com) and Ollama
   (download the latest installer), then restart the laptop.
3. Still crashing: make Ollama use the processor instead of the GPU. It is
   slower (10–30 s per answer) but reliable:
   ```
   setx CUDA_VISIBLE_DEVICES -1
   ```
   Quit Ollama from the tray, start it again, and retry. Undo later with
   `reg delete HKCU\Environment /v CUDA_VISIBLE_DEVICES /f`.

## Settings

Optional settings (backend env): `AI_PROVIDER` (`auto`/`off`),
`OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_STUDENT_MODEL` (empty = share the staff model), `OLLAMA_NUM_CTX` (4096, the same for both assistants so one model copy serves both; the portal retries at 4096 if Ollama's engine crashes), `OLLAMA_STUDENT_NUM_CTX` (4096),
`AI_MAX_TOOL_ROUNDS` (6),
`AI_QUESTIONS_PER_HOUR` (30), `AI_STUDENT_ENABLED` (true),
`AI_STUDENT_QUESTIONS_PER_HOUR` (20).

## Endpoints

| Method | Path | Auth |
|---|---|---|
| GET | `/api/ai/status` | staff |
| GET | `/api/ai/student/status` · POST `/api/ai/student/ask` | any signed-in user |
| POST | `/api/ai/ask` `{question, history[]}` | staff |
| POST | `/api/ai/summaries/issues` · `/api/ai/summaries/weekly` | staff |
| GET | `/api/ai/maintenance-priorities` | staff (no AI needed) |
| GET | `/api/analytics/trends?weeks=` | staff |
| GET | `/api/analytics/export.csv?kind=bookings\|sessions\|events\|weekly&days=` | staff |
| GET | `/api/automation/maintenance/priorities` · `/api/automation/ai/weekly-summary` | `X-Automation-Key` (n8n) |

Tests: `backend/tests/test_ai.py` replaces the model and
`backend/tests/test_ai_local.py` uses a fake Ollama server, so the tool loops,
student data isolation, access control, limits and the AI-off path are
verified without any model running.
