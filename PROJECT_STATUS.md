# Project status (31 December 2026)

| Area | State |
|---|---|
| Software stack (portal, API, database, backups) | Running live; backend suite of the running version, 30 Dec 2026: 2,654 passed; of the final version in this repository, 31 Dec 2026: 2,717 passed |
| Door access | Working; 1N4007 across the lock fitted 29 Nov 2026, 22/22 bench unlock-relock cycles (portal-1.3 on the board; portal-1.4 with the audit fixes compiled, not flashed yet) |
| Environment node | Bench-verified sensors; deployed (env-0.1.1 on the board) |
| Consumables node | In use (bin-0.9.1 on the board, both glasses calibrated: renews a stale Wi-Fi connection; one check lost no packets in 30 minutes, another lost 14 of 600 during ten of these minutes; still open, see KNOWN_ISSUES); guided calibration in the portal |
| Reusables node | Working (reuse-mod-0.13.4 on the board): every change of weight is named and shown at once, alarm when the lid is opened by hand; 104 g reference read 104.0 g; weight decides every take and return; 6/6 bench take/return; lid pulled by a fishing line since 30 Dec 2026 |
| Cameras and presence verification | Working in the lab with both cameras floor-calibrated; name handoff for hidden feet or a left view is open |
| Robot twins | UR5e working (read-only); FANUC ER-4iA live-monitored read-only at GIU on 24 Nov 2026, pose check open |
| AI assistants and knowledge agent | Working locally |
| n8n workflows | 27 exports (24 for the laboratory, 3 for the knowledge base); live instance configured |
| Phone AR | Working in tests; real-phone measurement open |
| Offline operation | 30-minute run on 29 Dec 2026 with the four nodes: 28 of 31 rounds passed, the first three before all helper programs were started ([result](docs/OFFLINE_TEST_2026-10-27.md)); cameras and robots not covered |
| Phase | Development finished; hand-in of the thesis on 5 January 2027. Remaining work is calibration, measurement and records ([docs/defense/](docs/defense/OPTIMIZATION_AND_REMAINING_WORK.md)) |
| Repository | Documentation release; clean-clone launch verified 10 Nov 2026 ([report](GITHUB_FINAL_RELEASE_REPORT.md)) |

Feature-by-feature: [SYSTEM_FEATURE_MATRIX.md](SYSTEM_FEATURE_MATRIX.md) · open items: [KNOWN_ISSUES.md](KNOWN_ISSUES.md).
