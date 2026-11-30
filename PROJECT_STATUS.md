# Project status (30 November 2026)

| Area | State |
|---|---|
| Software stack (portal, API, database, backups) | Running live; backend suite over 1,070 tests passing (30 Nov 2026) |
| Door access | Working; 1N4007 across the lock fitted 29 Nov 2026, 22/22 bench unlock-relock cycles (portal-1.3 on the board; portal-1.4 with the audit fixes compiled, not flashed yet) |
| Environment node | Bench-verified sensors; deployed (env-0.1.1 on the board) |
| Consumables node | In use (bin-0.6); guided calibration in the portal |
| Reusables node | Working (reuse-mod-0.10 on the board, 0.11 compiled): 104 g reference read 104.0 g; weight decides every take and return; 6/6 bench take/return |
| Cameras and presence verification | Working in the lab with both cameras floor-calibrated; name handoff for hidden feet or a left view is open |
| Robot twins | UR5e working (read-only); FANUC ER-4iA live-monitored read-only at GIU on 24 Nov 2026, pose check open |
| AI assistants and knowledge agent | Working locally |
| n8n workflows | 23 exports; live instance configured |
| Phone AR | Working in tests; real-phone measurement open |
| Offline operation | Designed and code-verified; formal offline run open |
| Phase | Optimisation: no new features; remaining work is calibration, measurement and records ([docs/defense/](docs/defense/OPTIMIZATION_AND_REMAINING_WORK.md)) |
| Repository | Documentation release; clean-clone launch verified 10 Nov 2026 ([report](GITHUB_FINAL_RELEASE_REPORT.md)) |

Feature-by-feature: [SYSTEM_FEATURE_MATRIX.md](SYSTEM_FEATURE_MATRIX.md) · open items: [KNOWN_ISSUES.md](KNOWN_ISSUES.md).
