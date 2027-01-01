# Smart Lab FAQ: the checked answers of the assistant

Short, checked answers to the questions people ask most. Both tabs of the assistant (Lab data and Project knowledge)
use them **directly, without a language model**. A question that fits neither a record nor a checked answer gets "I couldn't
find a reliable answer".

## How an entry is written

    Defaults: title=Consumables-bin counting method | kind=CURRENT_CODE | date=2026-12-29 | intent=inventory_count_method | about=consumables_bin

    ## Q: How do we count screws?
    Also asked: other wordings, separated by commas
    **A:** The answer in one line, one to three short sentences. The first sentence answers the question.
    More: an optional extra fact | another one
    Meta: title=... | kind=... | date=...          (only what differs from the last "Defaults:" line)
    Meta: role=staff                                 (students never get this answer)
    Source: `path/of/the/evidence`

- `title` is the only source name a person sees, so it is a plain name and never a path. `Source:` is for us: the file
  that proves the answer. The page never shows it.
- `kind` says what stands behind the answer: `CURRENT_CODE`, `CURRENT_CONFIG`, `LIVE_DB`, `TESTED`, `DOCUMENTED`,
  `HISTORICAL`, `OWNER_REPORTED` or `PROPOSAL`.
- `intent` and `about` tell the assistant which question type and which part of the lab the entry is for.
- **No values that change.** Stock, temperatures, who is inside and which device is online come from the records at the
  moment of the question.
- No names of people, no addresses, no passwords, no commands. The only exception are the two people to ask about borrowed
  items, because the [rules of the lab](../LAB_RULES.md) name them.
- When a source changes, change the answer in the same commit, then run `py tools/knowledge/build_pack.py`. A test fails
  when the built file is older than these pages.

## Files
| File | Topics |
|---|---|
| [lab-and-access.md](lab-and-access.md) | the lab and its rules, the door, accounts |
| [visits-and-bookings.md](visits-and-bookings.md) | bookings, a visit step by step, borrowing, reporting a fault |
| [consumables-bin.md](consumables-bin.md) | counting by weight, calibration |
| [environment-node.md](environment-node.md) | temperature, humidity, gas, flame, motion |
| [robots-and-pcs.md](robots-and-pcs.md) | UR5e, FANUC, digital twin, lab PCs, relay |
| [cameras-ar-ai.md](cameras-ar-ai.md) | security cameras, phone scan |
| [devices-and-esp32.md](devices-and-esp32.md) | the ESP32 boards, offline rules, network |
| [assistant-and-gpu.md](assistant-and-gpu.md) | the assistant, its models, the graphics card |
| [automation-reports-backups.md](automation-reports-backups.md) | automations, reports, backups |
| [architecture-and-security.md](architecture-and-security.md) | how the system is built, data protection, limits |
| [tests-and-results.md](tests-and-results.md) | what was measured, when and where |
| [troubleshooting.md](troubleshooting.md) | common problems |
