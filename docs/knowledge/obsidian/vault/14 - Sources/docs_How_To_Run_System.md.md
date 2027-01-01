---
type: "source-mirror"
source_kind: "documentation"
source_path: "docs/How_To_Run_System.md"
source_hash: "09f18ae76eeb341eb04be207e7e432b03986a29dfa5bad64252b9084782b4724"
generated: true
updated: "2026-12-29T13:37:23+02:00"
---
> Read-only mirror of `docs/How_To_Run_System.md` - edit the original in the repository, not this note.

Systems: none

# How to run the system

This guide is for the PC that hosts the Smart Lab. All commands are for PowerShell, run in the folder of this repository.

## 1. First installation (once)

You need Windows 10 or 11, Docker Desktop and Git.

```powershell
git clone https://github.com/aliloay/smart-lab-portal.git
cd smart-lab-portal
copy .env.example .env
notepad .env
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Build
```

In `.env`, set at least these values before the first start:

| Setting | What it is |
|---|---|
| `POSTGRES_PASSWORD` | Password of the database |
| `SECRET_KEY` | Random text of 32 or more characters that signs the logins |
| `DEVICE_API_KEY` | Key that the ESP32 nodes send; the same value goes into each `secrets.h` |
| `SEED_ADMIN_PASSWORD`, `SEED_STAFF_PASSWORD`, `SEED_STUDENT_PASSWORD` | First passwords of the example accounts. Without them each account gets a random password that nobody knows |

The API creates the database tables and the example accounts by itself at the first start. An internet connection is needed for the installation, because Docker downloads its base images.

## 2. Accounts

The example accounts (administrator, laboratory staff, student) are listed in [[docs_DEMO.md|DEMO.md]]. No password is stored in this repository. To set or reset one:

```powershell
docker compose exec backend python set_password.py <email>
```

An administrator can also do this in the portal on the page **Users & roles**.

## 3. Start

| Command | What it starts |
|---|---|
| `launch.ps1` | The core only: database, API, portal and backups, and n8n when it is configured |
| `launch.bat` (double-click) | The core and all local services of the laboratory |

`launch.bat` starts an optional service only when its settings file exists, so the core also runs on a PC without cameras, robots or AI models. The window **Smart Lab - Status** shows every service as UP, STARTING or DOWN. The cameras come up last, because they load their models first.

| Service | Address on the host PC | Starts when this file or program exists |
|---|---|---|
| Portal | `http://localhost` | always |
| API | `http://127.0.0.1:8000/api/health` | always |
| n8n | `http://127.0.0.1:5678` | `AUTOMATION_WEBHOOK_BASE` is set in `.env` |
| Face server | port 5000 | always with `launch.bat` |
| Security camera 1 and 2 | ports 5100 and 5101 | `tools/security_vision/camera.env`, `camera2.env` |
| UR5e and FANUC monitors (read-only) | none | robot address in `tools/robot_monitor/robot.env` |
| Local AI models (Ollama) | port 11434 | Ollama is installed |
| Knowledge service | port 5199 | `tools/knowledge/config.json` |
| Voice service | port 5320 | `tools/voice/voice.env` |
| OPC UA server (read-only) | port 4840 | `tools/opcua/opcua.env` |

The settings files hold passwords and keys and are not in the repository.

## 4. Stop and restart

| Command | Effect |
|---|---|
| `stop.bat` | Stops the containers |
| `stop_all.bat` | Stops the containers and closes all Smart Lab windows |
| `restart_all.bat` | Runs `stop_all.bat`, then `launch.bat` |

All three keep the database and all data. Do not use `docker compose down -v`: it deletes the data.

## 5. Work on the frontend

With the core running, start a development server that reloads after each change:

```powershell
cd frontend
npm ci
npm run dev
```

It opens on `http://localhost:5173` and uses the API on port 8000. It works on the same database as the portal. The portal itself shows a change only after a new build (`launch.ps1 -Build`).

## 6. Common problems

| What you see | What to do |
|---|---|
| "Docker is installed but not running" | Open Docker Desktop and wait for "Engine running", then start again |
| "`.env` still holds a change-me placeholder secret" | Set real values in `.env` (section 1) |
| A service stays DOWN | Close its window and run `launch.bat` again; it starts only what is missing |
| A window title begins with "Select" | Windows has paused that program; press Esc in the window |
| Phones or ESP32 boards cannot connect | The boards expect the host PC at `192.168.1.200`; `launch.bat` prints a warning when the address is different |

More: [[docs_OPERATIONS.md|OPERATIONS.md]] (daily operation and recovery), [[docs_SMART_LAB_TROUBLESHOOTING.md|SMART_LAB_TROUBLESHOOTING.md]], [[docs_SMART_LAB_PC_DEPLOYMENT_GUIDE.md|SMART_LAB_PC_DEPLOYMENT_GUIDE.md]] (lab PCs), [wiring-and-pinouts.md](hardware/wiring-and-pinouts.md) (ESP32 boards).

