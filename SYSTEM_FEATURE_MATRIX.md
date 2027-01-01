# System feature matrix

Classification on 10 Nov 2026, updated on 30 Dec 2026: **Implemented and verified** (tested in software and/or recorded on hardware) · **Implemented, not fully tested** · **Partially implemented** · **Prototype** · **Proposed** · **Deprecated** · **Unverified**.

| Capability | Status | Evidence |
|---|---|---|
| Two-factor door access (QR/NFC + fingerprint/face) | Implemented and verified | Bench log 5 Oct 2026; access audit records; backend tests |
| Fail-secure lock, relay boot fix | Implemented and verified | Owner test 8 Nov 2026 |
| Booking with time-bound QR credentials | Implemented and verified | Backend tests; portal |
| Session traceability (entry; exit only when observed) | Implemented and verified | Backend tests; trace pages |
| Camera person detection (YOLO26s) and tracking | Implemented and verified | 462 vision tests; benchmark; lab recordings; later recordings with lower recall ([result](docs/benchmarks/person-detection-later-recordings-2026-12-29/README.md)) |
| Access ↔ camera cross-check (no door entry, more seen than entered) | Implemented and verified | Lab recording 7 Oct 2026; backend tests |
| Identity association (door, face, look evidence) | Implemented, not fully tested | Lab runs; accuracy not formally measured |
| Two-camera name sharing | Implemented, not fully tested | Simulation tests only |
| Equipment zones (moved, missing, motion) | Implemented and verified | Vision tests; lab |
| Environment monitoring (DHT22, PIR, MQ-2, flame) | Implemented and verified (bench) | Bench log 5 Oct 2026; range/distance not measured |
| Consumables weighing and counting | Implemented and verified (bench) | Noise 0.025 g; changes of stock booked; accuracy against a reference not measured |
| Reusables NFC check-out with servo lid | Implemented and verified (bench) | 6 of 6 loan and return cycles; wrong takes and scans without an item reported on 29 Dec 2026 |
| Unified portal (operations, labs, security, equipment, inventory, reports) | Implemented and verified | Frontend build; e2e scripts; lab use |
| Lab PC monitoring, screen wall, screen sharing, exam mode | Implemented, not fully tested | 45 PC-agent tests; lab day 4 Nov 2026; PowerShell kit only syntax-checked |
| UR5e digital twin (read-only) | Implemented and verified | Lab recording and photo, Oct 2026; 51 robot tests |
| FANUC twin (read-only) | Implemented, live-verified twice | 14 Oct 2026, about 3 samples/s; 24 Nov 2026, about 58 minutes; J2/J3 coupling to confirm by pose |
| Robot motion control | Proposed (guarded, unavailable) | Adapters stay UNAVAILABLE until commissioning sign-off |
| AI lab assistant (local, tool-calling, instant answers) | Implemented and verified | Backend tests; local runs |
| Knowledge agent over the Obsidian vault | Implemented and verified | 115 tests; live answer 8 Nov 2026 |
| Voice in/out (local) | Implemented, not fully tested | Local runs; one speaker at home on 30 Dec 2026: 19 of 20 questions with every key word right; other speakers and laboratory noise not tested |
| n8n automation (27 workflow exports) | Implemented and verified (exports, endpoints) | Endpoint cross-check; earlier live runs |
| Phone Scan the lab (AR overlays) | Implemented, not fully tested | Headless phone-size test; real phone not measured |
| Offline operation (no internet) | Implemented, tested in part | 30-minute run on 29 Dec 2026 with the four nodes: 28 of 31 rounds complete, not the all-rounds pass that was set before the run; cameras and robots not covered |
| OPC UA server | Partially implemented | Loopback only |
| PLC integration, MQTT broker, Raspberry Pi | Proposed (early design only) | Not in the running system |
