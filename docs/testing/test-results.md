# Test results

Results of the version of 17 December 2026:

| Suite | Command | Result |
|---|---|---|
| Backend | `powershell -ExecutionPolicy Bypass -File tools\ops\test_backend_fast.ps1` | 1,074 passed, 3 skipped |
| Security vision | `py -m pytest -q tools/security_vision` | 462 passed |
| Knowledge | `py -m pytest -q tools/knowledge` | 115 passed |
| Robot monitor | `py -m pytest -q tools/robot_monitor` | 51 passed |
| PC agent | `py -m pytest -q tools/pc_agent` | 45 passed |
| Relay and operation scripts | `py -m pytest -q tools/relay tools/ops` | 41 passed |
| Face server | `py -m pytest -q firmware/face_server` | 24 passed |
| Frontend | unit tests, `npx tsc --noEmit`, `npx vite build` (in `frontend/`) | 27 passed, both checks pass |

The backend tests use a throw-away database. The camera tests need the local models; on a computer without them some are skipped. GitHub Actions runs the backend tests, the frontend build, the full Docker stack and a navigation test in a real browser for each change to `main`.

## Backend after the fixes of 29 and 30 December 2026

The two bins got corrections in the portal: a better fitting item is named when another one was taken, also when several were taken; a return is booked only when the mass came back; a scan without an item in the bin is refused; a repeated result counts once; and a new item that was scanned but not put in is not added. A lighter container on the consumables scale no longer reads as "something was removed". The whole backend suite was run again on 30 December: 1,110 passed, 3 skipped, no failure. The other suites were run again on the same day with the results of the table above.

With the new assistant ([report](../benchmarks/ASSISTANT_UPGRADE_2026-12-30.md)) and these fixes together, the suite was run once more on the same day: 1,561 passed, 3 skipped, no failure. The second version of the assistant from the same evening: 2,654 passed, no failure.

## Final version (31 December 2026)

The version in this repository, tag `v2026-12-31`: the second version of the assistant, the [rules of the lab](../LAB_RULES.md), and no option for an online language service. Run from a fresh clone:

| Suite | Result |
|---|---|
| Backend | 2,717 passed |
| Security vision | 461 passed, 1 skipped |
| Knowledge | 150 passed |
| Robot monitor | 50 passed, 1 skipped |
| PC agent | 45 passed |
| Relay and operation scripts | 41 passed |
| Face server | 24 passed |
| Frontend | 35 unit tests passed; type check and build pass |

The two skipped tests need files that are not published: a photo of a person and a page saved from the FANUC controller. The camera and face tests ran with the models of the project's computer, which are not in the repository either. Three backend tests read `tools/llm_bench` and `automation`; `test_backend_fast.ps1` mounts only `backend/` and skips these three. It was not tried in the lab: this version has not run with the real doors, bins, cameras and robots.

## Earlier run (9 and 10 November 2026)

| Suite | Command | Result | Date |
|---|---|---|---|
| Backend | `docker compose run --rm --no-deps -T -v "${PWD}\backend:/app" backend python -m pytest -q -p no:cacheprovider` | 753 passed, 2 skipped (after fixing a midnight-boundary test; first run 752 passed, 1 failed) | 9 Nov 2026 |
| Security vision | `py -m pytest -q tools/security_vision` | 297 passed | 9 Nov 2026 |
| Knowledge | `py -m pytest -q tools/knowledge` | 49 passed | 9 Nov 2026 |
| Robot monitor | `py -m pytest -q tools/robot_monitor` | 43 passed | 9 Nov 2026 |
| PC agent | `py -m pytest -q tools/pc_agent` | 40 passed | 9 Nov 2026 |
| Relay | `py -m pytest -q tools/relay` | 5 passed | 9 Nov 2026 |
| Frontend types | `npx tsc --noEmit -p frontend` | pass | 9 Nov 2026 |
| Frontend build | `npx vite build` (in `frontend/`) | pass (chunk-size warning only) | 9 Nov 2026 |
| Fresh clone | Clone, `.env` from the example, `docker compose config`, frontend `npm ci` + build | pass | 9 Nov 2026 |
| Launch script | `launch.ps1` parser check; full clean-clone launch on alternate ports | parser 0 errors; full launch: see GITHUB_FINAL_RELEASE_REPORT.md | 10 Nov 2026 |
| Live deployment | Backend + frontend rebuilt, migration `f1a7c3d9e250` applied, health 200 | pass | 9 Nov 2026 |

## Not testable here

Physical behaviour needs the hardware and the lab: door and lock, sensors, load cell, servo, cameras with people, robots, lab PCs. Their recorded results are in [hardware-validation.md](../hardware/hardware-validation.md). The offline run of 29 December 2026 is in [OFFLINE_TEST_2026-10-27.md](../OFFLINE_TEST_2026-10-27.md), and the person detector on later recordings is in [person-detection-later-recordings-2026-12-29](../benchmarks/person-detection-later-recordings-2026-12-29/README.md). A real-phone AR measurement is open ([KNOWN_ISSUES.md](../../KNOWN_ISSUES.md)).
