---
type: "source-mirror"
source_kind: "documentation"
source_path: "docs/OFFLINE_TEST_2026-10-27.md"
source_hash: "0efd4b9ff692545ae4ad8fda05a7df67f96bc16909c7e6aca612f1385ce4b58b"
generated: true
updated: "2026-12-29T21:38:20+02:00"
---
> Read-only mirror of `docs/OFFLINE_TEST_2026-10-27.md` - edit the original in the repository, not this note.

Systems: none

## Related
- [[backend_app_core_config.py]] - mentioned by docs
- [[backend_app_services_ai.py]] - mentioned by docs

# Offline acceptance test (P8) - how to run it

Status 2026-12-29: **the services passed 28 rounds in a row with the internet disconnected (27 minutes), in a run of
30 minutes with the four nodes switched on. The first three rounds of that run failed, because helper programs on the
laptop had not been started yet, so the criterion "30 minutes without a failed round" is not met to the letter.**

## Second run of 29 December 2026 (live portal and four nodes, Wi-Fi off, 30 minutes)
The nodes stood on a bench at home, on the laboratory router. There were no cameras, robots or laboratory PCs.

| | |
|---|---|
| Time | 18:51:28 to 19:21:28, 31 rounds |
| Internet | not reachable in any round |
| Checks | 13 of 13 passed in 28 of 31 rounds; from 18:54 on in every round |
| Failed rounds | the first three: project knowledge, voice and OPC UA were not running yet (in the third only voice) |
| Nodes | door, environment, consumables and reusables online in all 181 samples (one every 10 s) |
| Longest silence of a node | environment 10 s, consumables 5 s, door 30 s, reusables 65 s |
| Language model on the laptop | answered 7 of 7 questions, median 9.1 s (6.4 to 26.4 s) |
| Used during the run | 3 entries granted, 2 refused (finger not presented in time), stock counts, flame and smoke alarms |

What this run does not show:
- The containers and the language model server were already running when the internet was disconnected. A cold start
  without the internet was not tried.
- The answers of the language model were counted and timed; whether they were correct was not checked here.
- Cameras, robots and laboratory PCs were not part of it.

## First run of 29 December 2026 (live portal, Wi-Fi off, ten minutes)
| | |
|---|---|
| Rounds | 12, between 17:33 and 17:44 |
| Internet | not reachable in any round (two public addresses and one name lookup tried each time) |
| Checks | 13 of 13 passed in every round |

What this run does not show:
- It checks the services on the laptop. No node, camera or robot was part of it.
- The question to the lab assistant was answered from the database, without the language model. The project
  knowledge check is a lookup, also without a model.
- It took ten minutes and not the 30 of the pass criteria below.

Earlier, on 2026-10-27: dry run on the isolated copy with the internet up, 12 of 13 checks passed, labelled
"NOT AN OFFLINE TEST". The one failure (text-to-speech 503) happened while the local AI benchmark was loading the CPU.

## What is already enforced in code (verified by reading the code, not by an offline run)
- Lab AI: local only, no silent fallback to an online service
  (`provider()` in backend/app/services/ai.py). The assistant uses Ollama at `OLLAMA_URL` (this laptop).
- Project knowledge: tools/knowledge (local index, local embeddings via Ollama).
- Voice: faster-whisper with `local_files_only` (VOICE_OFFLINE=1) + Piper - both on this laptop.
- Browser: Content-Security-Policy allows only the portal itself (no CDN, no external fonts).

## Steps (owner, about 35 minutes)
1. Start everything as usual (`launch.bat`) and wait until the portal opens. **Stop any benchmark.**
2. Keep the Ethernet cable to Smart_Lab connected; **turn Wi-Fi off** (the Vodafone connection is the internet).
3. In a terminal in the project folder:
   `py -I tools\offline\offline_check.py --minutes 30`
   (asks for your admin e-mail and password at a hidden prompt; nothing is stored)
4. Each minute prints e.g. `13/13 pass  OFFLINE-VERIFIED round`. At the end:
   `"verdict": "OFFLINE VERIFIED"` and the file `backups\offline_check_<time>.json`.
5. Turn Wi-Fi back on.

## Pass criteria
- every round OFFLINE (the script checks 1.1.1.1:443, 8.8.8.8:53 and a DNS lookup - all must fail);
- all checks pass in every round: portal health, sign-in, summary, AI status, a lab AI answer (not a cloud model),
  project knowledge lookup, voice status, speak -> transcribe round trip, scan registry + a marker image, xlsx report
  export, OPC UA port 4840, Ollama 11434;
- 30 minutes without a failed round. Any failure: the JSON names the check and its error.

