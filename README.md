# Locally Operated AIoT Facility Intelligence Platform

**Design and Development of a Lightweight, Locally Operated AIoT Platform for Integrated Smart Facility Management and Vision-Based Presence Verification.**

[![CI](https://github.com/aliloay/smart-lab-portal/actions/workflows/ci.yml/badge.svg)](https://github.com/aliloay/smart-lab-portal/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.143-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)
![ESP32](https://img.shields.io/badge/ESP32-4%20nodes-E7352C?logo=espressif&logoColor=white)
![YOLO](https://img.shields.io/badge/YOLO26s-person%20detection-0B7)
![n8n](https://img.shields.io/badge/n8n-27%20workflow%20exports-EA4B71?logo=n8n&logoColor=white)

A modular, lightweight, locally operated AIoT platform that integrates access control, vision-based presence monitoring, environmental sensing, resource management, AI agents, digital-twin visualisation and workflow automation for intelligent facility management. It runs on one local network without needing the internet for its core operations.

The **Smart Research Laboratory at the German International University (GIU), Cairo** is the development and demonstration environment. Universities, hospitals, banks, industrial and corporate facilities are potential application environments, not deployments.


https://github.com/user-attachments/assets/e1ed5bb6-034e-4f95-a6dc-8014fa8cdffc


![Smart Lab architecture: four ESP32 nodes, two cameras, two robots and the lab PCs connected to one local platform](docs/images/smart-lab-architecture.png)

*Above: the 47-second overview film. The architecture image is built from the project's own assets: renders of the real enclosure CAD, lab photos and footage (faces blurred) and real portal screenshots. Sources: [SMART_LAB_ARCHITECTURE_ASSETS.md](docs/images/SMART_LAB_ARCHITECTURE_ASSETS.md). Full-quality film: [release download](https://github.com/aliloay/smart-lab-portal/releases/download/v2026-12-31/FACILITY_INTELLIGENCE_47S.mp4).*

---

## Contents

[Problem](#the-problem) · [Solution](#the-solution) · [Differentiators](#differentiators) · [Architecture](#system-architecture) · [Hardware](#physical-hardware-four-nodes-plus-the-esp32-cam-at-the-door) · [Access and vision](#access-and-vision-presence-verification) · [Environment](#environment-monitoring) · [Resources](#consumables-and-reusable-equipment) · [Emergencies](#emergencies-alerts-and-incidents) · [AI](#ai-assistants) · [Obsidian](#obsidian-knowledge-base) · [n8n](#n8n-workflow-automation) · [Digital twin](#digital-twin) · [AR](#mobile-augmented-reality) · [PCs](#computer-and-infrastructure-monitoring) · [Portal](#unified-portal) · [Lab results](#measured-in-the-lab-24-november-2026) · [Model comparisons](#how-the-models-were-chosen) · [Local-first](#local-first-operation) · [Requirements](#requirements) · [Install and launch](#installation-and-one-command-launch) · [Configuration](#configuration) · [Firmware](#firmware) · [Testing](#testing-and-validation) · [Security](#security-and-privacy) · [Limitations](#known-limitations) · [Structure](#project-structure) · [Academic context](#academic-context) · [Licence](#licence-and-attribution)

## The problem

Facilities run access control, cameras, occupancy, environmental sensors, consumables, shared equipment, computers and reporting as separate systems. A door log says who badged in, not who is inside an hour later; a camera sees people but not who was allowed in; stock moves without anyone linking it to who was present. Staff stitch the picture together by hand, often in cloud tools that send building data off site.

## The solution

One local backend that every device, camera, robot collector and PC agent reports to, one portal on top of it, and rules that connect the records: a door entry becomes a presence record the cameras can confirm; a stock withdrawal while nobody is inside becomes something to check; a sensor threshold becomes an alert and a workflow. A local assistant answers questions from the live records and from checked answers about the project.

## Differentiators

| | What it means here |
|---|---|
| Integration, not dashboards | Rules join door, camera, stock, sensor, robot and PC records ([INTEGRATION_MATRIX.md](INTEGRATION_MATRIX.md)) |
| Vision-based presence verification | Door sessions cross-checked with YOLO26s person tracks; "person with no door entry" and "more people seen than entered" alerts |
| Local-first | Core runs on the LAN; AI is local only (Ollama) |
| Modular hardware | Four ESP32 nodes in printed enclosures, each with its own firmware and API |
| Knowledge-assisted AI | Answers about the project come from checked answers and from passages of the project documents, with sources |
| Workflow automation | 27 n8n workflow exports; the backend decides, n8n schedules and notifies |
| Read-only digital twins | UR5e and FANUC ER-4iA mirrored from their own data; robot control code exists but is disabled by configuration (`ROBOT_CONTROL=off`) - monitoring only |
| Phone AR | Point a phone at equipment and see its live record |
| Lightweight | One PC with a 4 GB GPU, ESP32 boards, two IP cameras and a home-grade router; the parts bought cost about 12,800 EGP (laptop, tablet, one camera and shipping not included) |

Status of every capability: [SYSTEM_FEATURE_MATRIX.md](SYSTEM_FEATURE_MATRIX.md).

## System architecture

```mermaid
flowchart LR
  NODES["4 ESP32 nodes + ESP32-CAM<br/>Master · Environment · Consumables · Reusables"] -- HTTP --> API
  CAM["2 IP cameras"] -- RTSP --> VIS["Security vision<br/>YOLO26s · tracking"] -- HTTP --> API
  ROB["UR5e and FANUC (read-only)"] -- "RTDE / HTTP GET" --> COL["Robot collectors"] -- HTTP --> API
  PCS["Lab PCs (agent)"] -- HTTP --> API
  API["FastAPI · ~360 operations + WebSocket"] --- DB[("PostgreSQL 16")]
  WEB["Portal + phones (HTTPS)"] --> API
  N8N["n8n · 27 workflow exports"] <--> API
  API --> LLM["Ollama (local LLM)"]
  API --> KB["Knowledge agent"] --> VAULT[("Obsidian vault")]
```

Full diagrams with protocols and sequence of an entry: [docs/architecture/master-system-architecture.md](docs/architecture/master-system-architecture.md). Decisions: [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

## Physical hardware: four nodes (plus the ESP32-CAM at the door)

| Node | Function | Main parts | Docs |
|---|---|---|---|
| **Master** | Two-factor door access, fail-secure 12 V lock | ESP32, PN532 NFC, AS608 fingerprint, ST7735 TFT, relay, door contact, LEDs | [master-node.md](docs/hardware/master-node.md) |
| **Environment** | Monitoring only (not a certified safety device) | DHT22, MQ-2, 2× PIR, 5-channel flame board | [environment-node.md](docs/hardware/environment-node.md) |
| **Consumables** | Weighs a parts bin, estimates the count | 1 kg load cell + HX711, 16×2 LCD | [consumables-node.md](docs/hardware/consumables-node.md) |
| **Reusables** | NFC check-out, servo lid | PN532, MG996R servo, load cell + HX711, reed switch, LCD | [reusables-node.md](docs/hardware/reusables-node.md) |

| ![Master Node](docs/media/hardware/master_node_render.png) | ![Environment Node](docs/media/hardware/environment_node_render.png) | ![Consumables Node](docs/media/hardware/consumables_node_render.png) | ![Reusables Node](docs/media/hardware/reusables_node_render.png) |
|---|---|---|---|
| Master (render of CAD) | Environment (render of CAD) | Consumables (render of CAD) | Reusables (render of CAD) |

Pinouts from the firmware: [wiring-and-pinouts.md](docs/hardware/wiring-and-pinouts.md) · power: [power-distribution.md](docs/hardware/power-distribution.md) · door system: [door-access-system.md](docs/hardware/door-access-system.md) · what has been measured: [hardware-validation.md](docs/hardware/hardware-validation.md) · enclosure CAD: [`tools/cad/`](tools/cad/).

## Access and vision: presence verification

1. Factor 1 (QR booking code or NFC card) and factor 2 (fingerprint or face) at the Master Node; the API opens an access session and the lock releases.
2. The security-vision service tracks people (YOLO26s) and sends tracks with identity **evidence** (own door entry, clear face match, stored look). Detection never names anyone by itself.
3. Both cameras share one floor map in meters. Two views count as the same person when their floor positions, times and looks agree, so one camera can go on where the other has a blind spot. The portal shows an estimated place (PC desk, robot cell or door) and posture (standing, seated, bending, lying), and the larger of the two counts as the number of people.
4. The API compares open sessions with what the cameras see and raises **Person in the lab with no door entry**, **More people seen than entered** or **Face does not match the door entry**; PC zones turn "in use" when someone sits there.

The door station was tested on a bench and is not installed at the laboratory entrance yet. Cards with fingerprints work without the network; QR codes and faces are refused when the laptop cannot be reached.

![Real camera frame: a person seen without a door entry (face blurred, name removed)](docs/media/computer-vision/camera_door_crosscheck_blurred.jpg)

Details: [vision-system.md](docs/computer-vision/vision-system.md) · [tracking-and-presence.md](docs/computer-vision/tracking-and-presence.md) · [access-camera-integration.md](docs/computer-vision/access-camera-integration.md) · [limitations-and-validation.md](docs/computer-vision/limitations-and-validation.md).

## Environment monitoring

Temperature and humidity every 2.5 s, motion in two zones, smoke/gas by rise above baseline, and flame with direction; each sensor switched on at run time; readings and events go to the API, which raises alerts ("Smoke/gas detected at {lab}", "Motion detected in {lab}") and triggers workflows 08 and 13. Bench-verified on 5 Oct 2026. [environment-node.md](docs/hardware/environment-node.md)

## Consumables and reusable equipment

Consumables: mass → estimated pieces; low stock → reorder workflow; a withdrawal with nobody inside → a record to check (workflow 16). Reusables: items are grouped in collections and types (e.g. Engineering → Breadboard, ESP32) in one bin; a take is requested in the portal, the lid opens and the **weight decides what was taken** (another or several items are recorded as such, against the person, with an alert); a tag scan opens the lid to return and the weight confirms it; items lifted out by hand are found by the gap between the scale and the records. Tags are enrolled at the bin (the LCD guides), masses are learned from the scale, and the scale zero follows slow drift. Overdue items raise workflow 17. [consumables-node.md](docs/hardware/consumables-node.md) · [reusables-node.md](docs/hardware/reusables-node.md)

## Emergencies, alerts and incidents

An administrator can unlock or lock down the door, show a message, start the evacuation alarm and lock all lab PCs from one page with a second password; the Master Node fetches the door order and carries it out itself. Repeated reports of the same fault are counted in one incident, with the records of other subsystems from the ten minutes before and after beside it. Smoke or flame opens a critical alert on every open page and an n8n escalation.

## AI assistants

Lab data and Project knowledge (staff), a student assistant, Scan the lab and local voice, all answered by one engine. It reads the live records for questions about now and more than 500 checked answers for "how does it work"; when neither fits, it says so and offers the closest questions. No language model writes these answers; a small local one (Ollama) only writes the summaries of open issues and of the week. Sources have plain names. Assistants cannot act on hardware. They can prepare a booking, a cancellation or a problem report (staff: also mark an alert as seen); nothing changes until the user confirms. [docs/ai/](docs/ai/assistant-overview.md)

## Obsidian knowledge base

The vault ([`docs/knowledge/obsidian/vault/`](docs/knowledge/obsidian/vault/), a copy of 9 November 2026 with the 312 notes that can be published; the working vault on the laptop has grown since) is generated from this repository by `tools/knowledge/kb.py` and searched by words and by meaning (BM25 + embeddings). The assistant asks this search for passages when it has no checked answer, and three n8n workflows serve to keep the index and its health report up to date.

![Vault graph feeding the knowledge agent](docs/media/obsidian/vault_graph_and_agent.png)

[obsidian-overview.md](docs/knowledge/obsidian-overview.md) · [ai-context-integration.md](docs/knowledge/ai-context-integration.md)

## n8n workflow automation

27 workflow exports in [`automation/n8n/json/`](automation/n8n/json/), 24 for the laboratory (00 to 23) and 3 for the knowledge base: reports, booking reminders, device offline, sensor thresholds, hazard escalation, low stock, unattended stock change, overdue items, robot without booking, PC offline, emergency. [n8n-overview.md](docs/automation/n8n-overview.md) · [workflow-inventory.md](docs/automation/workflow-inventory.md) · [workflow-deployment.md](docs/automation/workflow-deployment.md)

![Workflows 16 and 06 drawn from their JSON, ending on the real reports page](docs/media/n8n/workflows_16_and_06.png)

## Digital twin

The UR5e is read with `ur_rtde`'s receive interface at 50 Hz; the latest state reaches the portal every 0.2 s and drives a three.js twin with joint limits, modes, motion events and staleness. The FANUC ER-4iA is read from its controller web page (read-only); it was live-monitored at GIU on 24 Nov 2026 (about 58 min, web-page reads median 102 ms); its joint coupling still has to be compared against the pendant. Robot control code exists but is disabled by configuration (`ROBOT_CONTROL=off`).

![The real UR5e and its portal twin](docs/media/digital-twin/ur5e_with_twin.jpg)

[docs/digital-twin/](docs/digital-twin/overview.md)

## Mobile augmented reality

"Scan the lab" decodes printed QR markers on the phone and pins that equipment's live record next to it; people boxes come from the camera service. It needs HTTPS (a secure context) with the local CA trusted on the phone. It was used with a phone in the laboratory, where the robots, the nodes and the bins were recognised; its speed was measured only in a simulated phone browser. [docs/augmented-reality/](docs/augmented-reality/overview.md)

![Scan the lab: the UR5e marker decoded and its live record pinned next to it](docs/media/ar/scan_overlay_reconstruction.png)

*The overlay as the Scan page draws it, composed on a photo of the lab; not a recording from a phone.*

## Computer and infrastructure monitoring

A PC agent on each lab PC reports presence and screens; the portal shows a wall of all lab PC screens, can share the admin's screen to every PC ("Share my screen with the students") and supports an exam mode, an out-of-order cover, a locked mode and messages on the screen. A shared or viewed screen is announced on the PC. The lab PCs stay on the university network and reach the portal through a small relay on the engineer's PC ([`tools/relay/`](tools/relay/)). Device health, heartbeats and backups appear on the system pages. [`tools/pc_agent/`](tools/pc_agent/) · [SMART_LAB_PC_DEPLOYMENT_GUIDE.md](docs/SMART_LAB_PC_DEPLOYMENT_GUIDE.md)

## Unified portal

After a welcome page and sign-in, students book laboratories, receive the QR code and report faults; staff approve bookings, enrol cards, fingers and faces, and run inventory and maintenance; administrators also manage accounts, devices and emergencies. Each booking has a trace page with every door event in order. Other software can read the state of the lab through a read-only OPC UA server ([`tools/opcua/`](tools/opcua/)).

In December 2026 the menu was made shorter. Pages that repeated each other were joined (one Reports page with Graphs, Lab usage and Reports tabs and Excel/PDF export; Labs & bookings and Equipment & devices as tabbed pages), and pages used mostly during development (health, sensors, system, reliability, experiments, settings) left the menu. They still open from search (Ctrl+K), and no data or function was removed.

![Reports page with the December 2026 menu](docs/media/portal/reports_one_page_2026-12.png)

| ![Operations overview](docs/media/portal/operations_overview.png) | ![Lab PCs](docs/media/portal/lab_pcs_screen_wall.png) |
|---|---|
| Operations overview | All lab PC screens (names masked) |
| ![Ask the lab](docs/media/portal/ask_the_lab_answer.png) | ![Reports](docs/media/portal/reports.png) |
| AI answer from the records | Reports |

Full page-by-page guide: [docs/PORTAL_GUIDE.md](docs/PORTAL_GUIDE.md) · frontend: [docs/software/frontend.md](docs/software/frontend.md) · backend: [docs/software/backend.md](docs/software/backend.md) · API: [docs/software/api-reference.md](docs/software/api-reference.md) · database: [docs/software/database-schema.md](docs/software/database-schema.md).

## Measured in the lab, 24 November 2026

The last visit to the GIU Robotics Lab, with both cameras, both robots and the lab PCs running on the laptop for about an hour (16:14 to 17:12). Full numbers and their limits: [RESULTS_FOR_THE_PAPER.md](reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md).

| | |
|---|---|
| ![Camera analysis rate over 45 minutes](reports/final-giu-lab-evidence-2026-11-24/figures/fig_camera_fps.png) | ![Camera rate by number of people in view](reports/final-giu-lab-evidence-2026-11-24/figures/fig_fps_by_people.png) |
| Median 6.0 analyses per second on both cameras, the configured limit, with dips to 2.6 (the chart shows the first 45 minutes, 2,418 samples each) | Median rate 6.0 with up to 3 people in view; with 6 or more it fell to 4.6 and 4.1 (only 31 and 13 such samples) |
| ![Age of robot data in the portal](reports/final-giu-lab-evidence-2026-11-24/figures/fig_robot_data_age.png) | ![TCP connect times on the lab network](reports/final-giu-lab-evidence-2026-11-24/figures/fig_tcp_connect.png) |
| Robot data age at the 95th percentile: UR5e 0.29 s, FANUC 0.36 s | Connect times to the router, cameras and robots on the lab network |

Cable pulls and a router restart were also done on purpose. Two of them found faults (old camera frames after a cable pull, and a UR5e pose shown as fresh for 47 s after the router came back); both were fixed afterwards and tested offline only, because there was no later visit.

On the home bench (21 and 29 November 2026) the door controller gave the unlock command within 10 ms of a matching second factor (the travel of the lock itself was not measured), a QR code added about 160 ms for the booking check, the lock was driven locked 0.47 s after power returned, and all five ESP32 nodes reported again within 5.4 s of the router's network being ready (about 31 s after its power returned). A card-reader freeze at every relock was traced to a missing flyback diode on the lock; with a 1N4007 fitted it passed 22 of 22 cycles. Source: [MEASUREMENTS_2026-11-21.md](docs/reports/MEASUREMENTS_2026-11-21.md).

Programs and data for repeating the main measurements: [docs/REPRODUCE.md](docs/REPRODUCE.md).

## How the models were chosen

Every model in the system was picked by testing it on the lab's own data, on the same laptop (GTX 1650, 4 GB), against the alternatives. The same laptop also runs two cameras, the portal and two assistants, so the most accurate model was usually too slow to use.

![Person detectors: recall against milliseconds per frame](docs/media/benchmarks/person_detectors_recall_vs_speed.png)

Twelve person detectors on 123 recorded lab frames with 363 people. The larger transformers (RT-DETR-L, RF-DETR Small and Medium) found the most people but took 80 to 113 ms per frame. YOLO26s with an input of 544x960, close to the shape of the 960x540 camera frame, was chosen: recall 0.923, and 0.882 on small people, at 36.4 ms. These pictures also served to choose the model, and detectors helped to propose their boxes. With boxes drawn by hand the recall is 0.774 on the same recordings and 0.711 and 0.659 (two drawings) on later ones; the number of people is within one in all 196 pictures ([boxes, detections and program](docs/benchmarks/person-detection-boxes-2027-01-02/README.md)). The tracker settings, the inference engines, the re-identification engine and eight published trackers were compared the same way. [CV_BENCHMARK_2026-10-26.md](docs/CV_BENCHMARK_2026-10-26.md) · [SECURITYCAM_ENGINE_AUDIT_2026-10-13.md](docs/benchmarks/SECURITYCAM_ENGINE_AUDIT_2026-10-13.md) · [REID_GPU_AUDIT_2026-10-13.md](docs/benchmarks/REID_GPU_AUDIT_2026-10-13.md)

![Local language models: facts correct against answer time](docs/media/benchmarks/local_llm_accuracy_vs_time.png)

Nine model and device combinations for the knowledge assistant, compared in November. Since 29 December the assistants answer without a language model; Qwen2.5-1.5B only writes the summaries. Qwen2.5-7B matched Qwen3-1.7B at 9 of 11 facts but was three to four times slower, so Qwen3-1.7B was chosen. The portal assistant kept Qwen2.5-1.5B, which scored 86.5% on 52 portal questions against 80.8% for Qwen3-1.7B. Qwen2.5-3B scored 88.5% there, but its slowest answers (95th percentile) took 46 s against 24 s. [LOCAL_MODEL_BENCHMARK_2026-11-21.md](docs/benchmarks/LOCAL_MODEL_BENCHMARK_2026-11-21.md) · [AGENT_SPEED_REPORT_2026-10-27.md](docs/AGENT_SPEED_REPORT_2026-10-27.md)

The equipment detector behind "Scan the lab" went through more training rounds than any other model. The first twelve-class YOLO11s (v2), trained on one box per photo, found 134 of the 238 objects in the multi-object photos. The rounds after it, scored against the owner's own boxes:

| Version | Change | Single-object photos | Multi-object photos | Camera views |
|---|---|---|---|---|
| v6 (YOLOv8s) | multi-object photos boxed again by hand | 168 / 183 | 219 / 238 | 0 / 240 |
| v7 (YOLO11s) | + 228 camera frames with people blurred | 177 / 183 | 223 / 238 | 219 / 240 |
| **v8 (YOLO11s, deployed)** | fine-tuned on the 17 Nov lab photos and frames | **178 / 183** | **222 / 238** | **240 / 240** |

Two earlier lessons: a larger model (YOLO11m) found fewer objects than the nano model, and adding 416 camera frames without boxes made every model worse. One caution: the photos were split into training and test sets by file name, not by recording session, so these figures may be optimistic. Per-model notes: [`backend/data/models/detectors.json`](backend/data/models/detectors.json).

## Local-first operation

Everything runs on one PC on the lab Wi-Fi; databases, AI, knowledge, n8n and camera services listen on localhost. The feature-by-feature dependency table, and the honest status of the formal offline test (30 minutes with the internet disconnected and the four nodes on: 28 of 31 rounds passed all 13 checks, and the first three failed because not all helper programs had been started), are in [docs/deployment/local-network-and-offline.md](docs/deployment/local-network-and-offline.md).

## Requirements

| Software (for the core stack) | Version |
|---|---|
| Windows 10/11 with PowerShell 5.1+ | - |
| Docker Desktop with Compose v2 | current |
| Git | current |
| Optional: Python 3.12 (robot collector), 3.14 (camera service), Ollama, Node 22 (frontend development), Arduino CLI with the ESP32 core 3.3 (firmware) | as listed |

| Hardware (for physical features) | |
|---|---|
| A PC on the lab network (the reference PC has a GTX 1650 4 GB GPU) | required for the stack |
| The four ESP32 nodes, door ESP32-CAM, 12 V lock and power distribution | for access, sensing and resources |
| RTSP IP camera(s) | for presence verification |
| UR5e (and FANUC) controllers on the LAN | for the twin |
| Lab PCs with the PC agent | for PC monitoring |

Without hardware the portal runs and shows those devices as offline; physical readings, fingerprints, servo movement, camera tracking and robot telemetry cannot be reproduced in software alone.

## Installation and one-command launch

```powershell
git clone https://github.com/aliloay/smart-lab-portal.git
cd smart-lab-portal
copy .env.example .env      # set POSTGRES_PASSWORD, SECRET_KEY (32+ characters), DEVICE_API_KEY
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Build
```

`launch.ps1` checks Docker and `.env`, starts the stack (adding n8n when `AUTOMATION_WEBHOOK_BASE` is set), waits for the health checks and prints the URLs: portal `http://localhost/` on a fresh installation (`https://localhost/` once a local certificate exists, see [docs/SECURITY.md](docs/SECURITY.md)), API `http://127.0.0.1:8000/api/health`. `stop.ps1` / `stop.bat` stop the containers and keep all data. The full lab start, including the face server, camera services, Ollama and helpers, is `launch.bat`. Step-by-step guide with accounts, ports, stopping and common problems: [docs/How_To_Run_System.md](docs/How_To_Run_System.md).

## Configuration

All settings come from `.env` ([`.env.example`](.env.example) lists them with placeholders): database password, JWT secret, device and automation keys, n8n, AI (`OLLAMA_MODEL`, …), sign-up rules and optional host ports. Firmware secrets go in each node's `secrets.h` (copy `secrets.example.h`); camera accounts in `tools/security_vision/camera*.env`; knowledge service in `tools/knowledge/config.json`. All of these are git-ignored.

## Firmware

Build and flash with the Arduino CLI (FQBN `esp32:esp32:esp32`; the Master needs `PartitionScheme=huge_app`); libraries and steps per node in [wiring-and-pinouts.md](docs/hardware/wiring-and-pinouts.md) and each firmware README. Compile and upload in one step with a fresh `--build-path` (old `build/` folders in the sketch directories hold stale binaries), then check the `[BOOT]` version line. Flash the door node only with the owner present: it drives a physical lock.

On the boards (30 Dec 2026): Master `portal-1.3`, Environment `env-0.1.1`, Consumables `bin-0.9.1`, Reusables `reuse-mod-0.13.4`. The repository holds later builds of two of them that were compiled but not flashed: Master `portal-1.4` and Environment `env-0.2`. Built-in door cards are optional and are set in `secrets.h`; other cards are enrolled in the portal.

## Testing and validation

| Suite | Result (version of 17 Dec 2026, unless another date is given) |
|---|---|
| Backend (`tools/ops/test_backend_fast.ps1`) | 1074 passed, 3 skipped |
| tools/security_vision | 462 passed |
| tools/knowledge · robot_monitor · relay + ops | 115 · 51 · 41 passed |
| tools/pc_agent · firmware/face_server | 45 · 24 passed |
| Frontend | 27 unit tests, `tsc --noEmit` and `vite build` pass |
| Final version, 31 Dec 2026: backend · tools/knowledge · frontend | 2,717 · 150 · 35 passed |
| Bench, 29 Nov | door 22/22 unlock-relock cycles with 1N4007; reusable bin 104 g reference → 104.0 g, 6/6 weighed take/return |
| Hardware | see [hardware-validation.md](docs/hardware/hardware-validation.md) |

How to repeat the measurements: [docs/REPRODUCE.md](docs/REPRODUCE.md). Details and what could not be tested: [docs/testing/test-results.md](docs/testing/test-results.md).

## Security and privacy

No secrets, face data, unblurred images or database contents are in the repository; in the test notes, tests and screenshots, the names of other people were replaced by invented ones or covered, only the supervisors and the lab's contact persons are named; services that need no LAN access listen on localhost; HTTPS with a local CA; Argon2id passwords; no endpoint can move a robot. [SECURITY.md](SECURITY.md) · [docs/SECURITY.md](docs/SECURITY.md).

## Known limitations

The door station is a bench prototype, and no complete visit from booking to exit has been run in one go. The environment node is not a certified fire or gas detector. The face step has no liveness check. Hardware measurements still open (power distribution, FANUC pose check), an offline run with cameras and robots, a real-phone AR measurement and the cross-camera name handoff when feet are hidden. New accounts take their first password from `.env` or a random one; change any older account that still uses a demo password. Full list: [KNOWN_ISSUES.md](KNOWN_ISSUES.md) · status: [PROJECT_STATUS.md](PROJECT_STATUS.md).

Defense framing and the remaining optimisation work: [docs/defense/DEFENSE_BRIEF.md](docs/defense/DEFENSE_BRIEF.md) · [docs/defense/OPTIMIZATION_AND_REMAINING_WORK.md](docs/defense/OPTIMIZATION_AND_REMAINING_WORK.md).

## Project structure

```text
backend/              FastAPI app, models, migrations, services, tests
frontend/             React portal, nginx config, e2e scripts, 3D robot models
firmware/             Master, Environment, Consumables, Reusables, ESP32-CAM, face server
tools/                security_vision · robot_monitor · knowledge · pc_agent · relay · cad · vision_train · offline · voice
automation/n8n/       27 workflow exports and their generators
docs/                 architecture · hardware · computer-vision · digital-twin · augmented-reality · ai · knowledge
                      automation · software · deployment · testing · media · release · PORTAL_GUIDE.md
lab_usb_kit/          PC agent install scripts and guides (keys excluded)
docker-compose.yml    db · backup · backend · frontend · n8n (profile "automation")
launch.ps1 / stop.ps1 One-command core stack start and stop (launch.bat = full lab start)
```

## Development and contribution

See [CONTRIBUTING.md](CONTRIBUTING.md). `main` is protected; changes go in through pull requests.

The repository holds three versions, each with a tag:

| Tag | Version |
|---|---|
| `v2026-11-24` | used in the final laboratory session on 24 November 2026 |
| `v2026-12-17` | used for the backend test result of 17 December 2026 |
| `v2026-12-31` | final version |

They were prepared for publication on 31 December 2026: access data, card numbers, spoken names, private files, working notes and the option of an online language service with its tests were taken out, and some names, comments, screenshots and example addresses were changed. So the two older versions are not the tested files letter for letter; the public version of 17 December has 1,070 passing backend tests instead of 1,074. The day-by-day history is not published; commit and pull request numbers in dated reports belong to it.

## Future work

Kept separate from what exists: complete the open hardware measurements, an offline run with cameras and robots, and real-phone tests; test how names pass between the two cameras; verify the FANUC twin; and, only after a signed-off commissioning step, any robot control. PLC, MQTT and Raspberry Pi integration were early proposals and are not part of the system.

## Academic context

This project is the implementation of the GIU Bachelor's thesis **"Design and Development of an Intelligent IoT-Based Smart Research Laboratory"** by Ali Loay (German International University, Cairo; submission 5 January 2027), supervised by Dr. Ramy Amir Shawkey Shenouda and Eng. Shehab Hesham. The platform title above describes the broader facility-intelligence proposition that grew from it; the thesis keeps its official title. The thesis document itself is not published in this repository.

## Licence and attribution

The project's own source code is released under the [MIT License](LICENSE), copyright Ali Loay, German International University. The work is a GIU Bachelor's thesis supervised by Dr. Ramy Amir Shawkey Shenouda. The licence covers the code only: the photographs, lab footage, renders, figures, thesis documents and the overview film remain the author's and are not licensed for reuse. Stock equipment photographs keep the licences listed in [`frontend/public/equipment/ATTRIBUTION.json`](frontend/public/equipment/ATTRIBUTION.json). Third-party components keep their own licences: robot meshes (BSD-3 and others, [`frontend/public/models/README.md`](frontend/public/models/README.md)), Ultralytics YOLO weights (AGPL-3.0), OpenCV model-zoo models, and the npm/pip dependencies in `frontend/package.json` and `backend/requirements.txt`.

Author: Ali Loay ([@aliloay](https://github.com/aliloay)).
