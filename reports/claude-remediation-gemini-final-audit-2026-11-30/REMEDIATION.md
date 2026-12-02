# Remediation of the Gemini final audit (616b998, 30 Nov 2026)

Source: `reports/gemini-final-audit-616b998-2026-11-30/` (38 findings). Each finding was checked against the code
before any change. Snapshot before the work: git tag `pre-gemini-fixes-20261130`, database dump
`backups/pre_gemini_fixes_20261130.dump` (git-ignored). Live after the work: backend and frontend `6304684`.

Firmware: all changed sketches compile (Master `portal-1.4` 55 %, Reusable `reuse-mod-0.11` 79 %, Consumable 74 %,
ESP32-CAM 88 % on core 3.2.1). **None is flashed** - every board was switched off. Flash them at the next bench session
(`compile --build-path <fresh> -u -p COMx`, then read the `[BOOT]` version line).

| ID | Sev. | Status | What was done / why not |
|---|---|---|---|
| AUD-01 | critical | **fixed** | Face server `/enroll` and `/train` need the device key or the entrance camera's address (`FACE_ENROLL_TRUSTED_IPS`, default 192.168.1.150 - the ESP32-CAM forwards frames without a key and could not be reflashed). A keyless sample unlike the person already enrolled under that name is refused. Backend sends the key on every call. Tests: face server 24, backend enrolment. Live at the next `launch.bat` (native service). |
| AUD-02 | critical | **fixed, not flashed** | Master: with `BACKEND_ENABLED` a non-portal QR is refused (offline fallback stays card + fingerprint). |
| AUD-03 | important | **fixed, not flashed** | ESP32-CAM `/status`: snprintf length clamped to the buffer. |
| AUD-04 | important | **fixed, not flashed** | Reusable bin: a weight change in the quiet period stays pending and is reported when quiet; a cycle's own change is dropped on returning to IDLE. |
| AUD-05 | important | **fixed, not flashed** | Reusable bin: scale and lid keep updating during the 30 s tag wait. |
| AUD-06 | important | **fixed, not flashed** | Reusable bin: PN532 self-check every 30 s, SAMConfig refresh, I2C restart when silent; fault flag follows. |
| AUD-07 | important | **fixed, not flashed** | Master: modem sleep off right after `WiFi.begin`; Core-0 task retries Wi-Fi every 15 s and re-applies no-sleep. |
| AUD-08 | minor | **fixed, not flashed** | Consumable bin: tare/cal check `wait_ready_timeout` first. (The `_PENDING_TARE` part was not reproduced.) |
| AUD-09 | critical | **fixed** | Camera port limited to 5100-5109 at registration and when connecting; out-of-range stored ports never receive the key. Test added. |
| AUD-10 | critical | **fixed** | Production refuses `change-me` placeholders and short keys (live `.env` checked first: real values). |
| AUD-11 | critical | **fixed** | A swap never closes a loan older than the scanned item (created after the take), nor one the weight already told apart (different kind, both masses known). Test added. |
| AUD-12 | important | **fixed** | Hand-taken item returned no longer closes another kind's loan; swap returns are weighed against the item that went in. Test added. |
| AUD-13 | important | **fixed** (partly wrong) | Stored weight updated before every early return. The publish part was wrong: the route always publishes. Test added. |
| AUD-14 | important | **fixed** | One 15 % tolerance everywhere; closest fit over all subset sizes (fewer items only on a near tie). Test added. |
| AUD-15 | important | **fixed** | AI guard checks every clause; "Do ..." is an order; PCs, bins, lids, servo, cameras are targets; output/echo/paste count as disclosure. Test added; normal questions still pass. |
| AUD-16 | minor | **fixed (row lock)** | Take request row locked on completion. The warm-up thread exit-139 at shutdown was not changed (only with `APPEARANCE_WARMUP=1`, at teardown). |
| AUD-17 | important | **fixed** | Watch page sends the ETag; an unchanged screen is a 304. |
| AUD-18 | minor | **fixed** | Reports route admin-only, as the menu and its tests. |
| AUD-19 | minor | **fixed** | Camera Confirm shown to admins only; failures shown as errors. |
| AUD-20 | minor | **fixed** | Bin pages read fresh (`no-store`) after a live push. |
| AUD-21 | minor | **fixed** | No register check-out/return buttons for smart-bin items. |
| AUD-22 | nit | **partly** | Login keeps `?tab=...`. Chunk prefetch and the api.ts comment left. |
| AUD-23 | important | **fixed** | Desk never names a track vetoed for that name. Test added. |
| AUD-24 | important | **fixed** | A vetoed name is marked doubted (quarantine), so the other camera's copy cannot restore it. Test added. |
| AUD-25 | important | **fixed** | Elimination without a floor position is only a look guess. Test added. Cameras: 462 tests. |
| AUD-26 | minor | **fixed** | `ROBOT_CONTROL` code default is `off`. |
| AUD-27 | minor | paper note | Clock skew (-0.007 s) and the bimodal UR5e connect time are measurement facts: state them in the paper. |
| AUD-28 | important | **fixed** | Portal offers only the apps the PC agent can start (TIA / PolyScope removed until a PC has them). Consistency test added. |
| AUD-29 | minor | not changed | The relay already refuses clients outside its allow-list; the engineer PC's start script relies on the default bind. Old agents on PC-08/09/Hemaly: reinstall from the USB kit at the next visit. |
| AUD-30 | important | **fixed** | No `[n]` citation = not valid; "which ... oldest reading / stopped reporting" goes to live data. Test added. Knowledge service: live at its next restart. |
| AUD-31 | minor | not changed | Live n8n workflows are never edited by the assistant (project rule). Owner: activate `00-error-handler` in n8n if wanted. |
| AUD-32 | important | **fixed** | `launch.bat` stops on placeholder secrets; `launch.ps1 -Build` uses the stamped builder. |
| AUD-33 | minor | **fixed** | Backup status is false when the uploads archive fails; `BACKUP_PASSPHRASE` documented in `.env.example`. Backup container recreated. |
| AUD-34 | important | **fixed** | Reusable bin pin table copied from `config.h`. |
| AUD-35 | important | owner decision | Relocking after a time limit while the door stands open could keep a square bolt from closing; test at the real door first. Rail decoupling (Schottky + bulk caps) is a hardware proposal. |
| AUD-36 | minor | local only | Broken `Arduino15` junctions on the laptop; builds use a config file pointing at `D:/MovedFromC/...` (no repo change). |
| AUD-37 | important | **fixed** | README / PROJECT_STATUS / KNOWN_ISSUES / SECURITY / Lesson 2 corrected (4 nodes + ESP32-CAM, ~360 operations, 27 workflows, robot control disabled by configuration, FANUC monitored 24 Nov). |
| AUD-38 | minor | paper note | Evidence caveats (hotspot route, invalid Git-Bash ipconfig, CPU tail): mention as limits where those numbers are used. |

Totals: 31 fixed (7 of them firmware: compiled, not flashed; AUD-13 and AUD-16 only in their valid part), 1 partly
(AUD-22), 6 not changed with a reason (2 paper notes, 1 owner decision, 1 project rule, 1 relay, 1 local environment).

Tests after the work: see `docs/PROGRESS_CHECKPOINT.md` (30 Nov, night).
