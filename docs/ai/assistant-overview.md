# AI assistants: overview

Since 29 December 2026 one engine answers all of them: [assistant-engine.md](assistant-engine.md). The tab only decides which source is asked first.

| Assistant | Who | Where | What it answers |
|---|---|---|---|
| **Lab data** | Staff, admins | AI bubble / Operations pages · `POST /api/ai/ask` | The state of the lab from the records: who is recorded inside, environment, devices, stock, issues, bookings, numbers over a time. "How" and "why" questions are answered from the checked answers. |
| **Student assistant** | Students | `POST /api/ai/student/ask` | How to book, QR codes, face registration, their own bookings, the state of the devices; no names, alerts or stock |
| **Project knowledge** | Staff | The same bubble · `POST /api/ai/ask` with `source: "project"` | How the system works and what was tested, from checked answers and the project documents, with plain source names. Adds live values when the question is about now. |
| **Scan the lab** | Staff | Phone camera page · `POST /api/scan/ask` | Questions about the equipment in view: what it is, what it does, where it belongs, its state now |
| **Talk** (voice) | Signed-in users | `/api/voice/transcribe`, `/api/voice/speak` | Speech in and out through the local voice service (faster-whisper + Piper); the text goes through the normal assistant |

Typical questions: "Who is in the lab?", "What is running low?", "Show the recent activity", "Compare this week with last week", "Give me today's summary", "How to make the UR5e better?" (answered from that device's records), "Where is the UR5e?", "How do we count screws?".

Nearly all everyday questions are answered **without a language model**, from the records or from the checked answers in [docs/faq](../faq/README.md). When neither fits, the assistant says that it has no reliable answer. A model that writes is optional and off (`AI_WRITER_MODEL`).

See: [assistant-engine.md](assistant-engine.md) · [agent-architecture.md](agent-architecture.md) · [model-configuration.md](model-configuration.md) · [knowledge-and-context.md](knowledge-and-context.md) · [tool-integrations.md](tool-integrations.md) · [security-and-limitations.md](security-and-limitations.md) · design notes: [AI_ASSISTANT.md](../AI_ASSISTANT.md).
