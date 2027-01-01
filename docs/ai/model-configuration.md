# Model configuration

Settings in `backend/app/core/config.py`, set through `.env`. "In the lab" is what the laptop uses since 21 November 2026.

| Variable | Default | In the lab | Meaning |
|---|---|---|---|
| `AI_PROVIDER` | `auto` | `auto` | **100 % local** (owner requirement, 26 Oct 2026): always Ollama; there is no online provider. `off` = no assistant |
| `AI_WRITER_MODEL` | `off` | (new) | Model that may write an answer when there is no record and no checked answer. With `off` the assistant says that it has no reliable answer. `qwen3.5:2b` was the best of the installed models, but only 4 of its 14 answers to everyday questions were useful (30 December 2026) |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | `qwen2.5:1.5b` | Summaries of open issues and of the week |
| `OLLAMA_STUDENT_MODEL` | `qwen2.5:1.5b` | `qwen2.5:1.5b` | Older student helper; keep it the same as above, so that only one is loaded |
| `AI_EMBED_MODEL` | `nomic-embed-text` | `nomic-embed-text` | Compares a question with the checked answers by meaning, always on the processor. Empty = compare words only |
| `OLLAMA_GPU_POLICY` | `gpu` | `auto` | `auto` = ask the camera-first gate before every answer (see below) |
| `OLLAMA_CPU_ONLY` | `false` | `false` | `true` = always the processor, whatever the gate says |
| `OLLAMA_KEEP_ALIVE` | `30m` | `4h` | How long a model stays loaded (the writing model: always 15 minutes, because it needs up to 2.8 GB) |
| `AI_STUDENT_ENABLED` | `true` | `true` | Student assistant on/off |

## How little the model does

Most questions never reach a language model: the live records and the checked answers reply in a fraction of a second and
do not depend on the graphics card. When neither of them has an answer, the assistant says so. A model writes only if
`AI_WRITER_MODEL` names one, and never about safety, access, privacy or a value ([assistant-engine.md](assistant-engine.md)).
The summaries of open issues and of the week still use `OLLAMA_MODEL`.

## Processor or graphics card

The gate (`tools/knowledge/gpu_gate.py`, part of the knowledge service) decides for both assistants:

- A camera or the phone scan is analysing: the model runs on the processor and is taken off the card.
- Everything has been quiet for two minutes: the model may use the card. One that is loaded on the processor is moved.
- The gate does not answer: the processor.

`tools/knowledge/config.json` holds the settings of the gate: `llm_gpu_policy` (`auto`, or `cpu` for "never the card") and
`camera_ports`. The first answer after a move waits for the loading of the model.

Knowledge service on the command line and for the n8n knowledge jobs: `model` / `agent_model` in
`tools/knowledge/config.json` (`qwen3:1.7b` since 21 November 2026). The portal does not use it any more.

Measurements: [21 November 2026](../benchmarks/LOCAL_MODEL_BENCHMARK_2026-11-21.md) (seven models),
[30 December 2026](../benchmarks/ASSISTANT_UPGRADE_2026-12-30.md) (installed models, cameras on and off).
