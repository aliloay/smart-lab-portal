"""
Smart Lab Portal API.

Boot order matters: the configuration check runs before anything binds, so a
production deployment cannot start with the development secret key.
"""
import asyncio
import threading
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.core import errors
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes import (access, admin, ai, analytics, auth, automation,
                            bookings, commands, emergency, enrollment, equipment,
                            experiments, face_submissions, inventory, issues, knowledge, labs, monitor, robots, workcell,
                            incidents, notifications, metrics, opcua, reliability, reports_center, reusable, scan, search, security, system, uiperf, voice)
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.schema_check import check_schema, is_alembic_managed
from app.db.session import Base, SessionLocal, engine, get_db
from app.models import Role, User
from app.services import integration
from app.services import provenance  # noqa: F401  (stamps new rows' provenance)
from app.ws.manager import Client, manager

log = logging.getLogger("smartlab")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.ENVIRONMENT == "production":
        # Audit AUD-10 (30 Nov): also the .env.example placeholders ("change-me-...", "...-change-me").
        for name, value in (("SECRET_KEY", settings.SECRET_KEY), ("DEVICE_API_KEY", settings.DEVICE_API_KEY)):
            if not value or "change-me" in value.lower():
                raise RuntimeError(f"{name} must be set to a real random value in production (not a placeholder)")
    # Settings that are fine during an installation but should not be forgotten open (2026-11-11 closure audit).
    if settings.PC_ENROLL_OPEN:
        log.warning("PC_ENROLL_OPEN is true: anyone holding the kit's enrollment code can register a lab PC. "
                    "Close it when the installation is finished.")
    if settings.SIGNUP_ENABLED and not settings.signup_domains and not settings.SIGNUP_REQUIRES_APPROVAL:
        log.warning("Sign-up is open to any email address without approval "
                    "(SIGNUP_EMAIL_DOMAINS / SIGNUP_REQUIRES_APPROVAL).")
    # A migrated database must be up to date - create_all on an old schema
    # would add new tables but not new columns, then break the migration.
    # Only an unmanaged database (tests, throwaway quickstart) gets create_all.
    if is_alembic_managed(engine):
        check_schema(engine)
    else:
        Base.metadata.create_all(engine)
    # Sync endpoints run in worker threads; the live stream publishes through
    # this loop from there.
    manager.bind_loop(asyncio.get_running_loop())
    # 2026-10-27 load ramp (py-spy + logs): at 50 sessions requests died with "QueuePool limit ... timed out". The
    # worker threads (40) equalled the DB pool (40): the auth dependency took a connection on one thread, the route
    # then waited for a free thread - all held by requests waiting for a connection (circular wait until the 10 s
    # pool timeout). More threads than connections breaks the cycle; the pool stays the database's limit.
    import anyio.to_thread
    anyio.to_thread.current_default_thread_limiter().total_tokens = settings.API_THREADS
    # Optional n8n push. Starts only when AUTOMATION_WEBHOOK_BASE is set, and
    # its failures stay in its own thread - see app/services/integration.py.
    integration.dispatcher = integration.Dispatcher(SessionLocal)
    integration.dispatcher.start()
    # A robot STOP that was never recovered stays latched across this restart (2026-10-18).
    try:
        from app.api.routes.robots import restore_stop_latches
        with SessionLocal() as db:
            latched = restore_stop_latches(db)
        if latched:
            print(f"[robots] STOP still latched after restart for robot id(s) {latched} - admin recovery needed")
    except Exception as e:                          # never block start-up; the robots stay in dry run anyway
        print(f"[robots] could not restore STOP latches: {e.__class__.__name__}: {e}")
    # Local AI: NOT loaded at start-up any more (2026-11-04). Launch is the laptop's tightest moment (cameras loading their
    # models) and the assistant held about 1 GB for nobody; the first question costs ~3 s more. OLLAMA_WARMUP=1 brings it back.
    import os
    if os.environ.get("OLLAMA_WARMUP", "0") == "1":
        from app.services import ai
        threading.Thread(target=ai.warm_up, name="ollama-warm-up", daemon=True).start()
    # Markers page: every registered marker rendered once now, not on the first visit (2026-10-27).
    if os.environ.get("MARKER_WARMUP", "1") != "0":
        from app.services import marker_pack
        threading.Thread(target=marker_pack.warm_all, name="marker-warm-up", daemon=True).start()
    # Phone "which box?": reference photos + bin detector loaded now - the first look took ~6 s more (2026-10-29).
    if os.environ.get("APPEARANCE_WARMUP", "1") != "0":
        from app.services import appearance, bin_detector
        threading.Thread(target=lambda: (appearance.matcher(), bin_detector.available()), name="appearance-warm-up",
                         daemon=True).start()
    # The assistant also compares questions by meaning, with a small model on the processor (2026-12-29). The wordings are
    # prepared three minutes after the start, in small steps, because the start itself is the laptop's tightest moment.
    if os.environ.get("ASSISTANT_WARMUP", "1") != "0":
        from app.services.assistant import meaning
        later = threading.Timer(180, meaning.prepare)
        later.daemon = True
        later.start()
    # Service health checks run in the background; requests read the cache (never wait on a probe).
    if os.environ.get("DEVICE_PROBES", "1") != "0":
        from app.services import health_monitor
        health_monitor.start()
    log.info("Smart Lab Portal started (%s)", settings.ENVIRONMENT)
    yield
    integration.dispatcher.stop()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.1.0",
    description=(
        "Smart Laboratory Management Portal.\n\n"
        "Booking, time-bound QR credentials, laboratory maintenance, and the "
        "audit trail for the physical two-factor access-control system. The "
        "backend authorizes and records; the ESP32 master is the only thing "
        "that opens a door."
    ),
    # The API map is useful in development; off unless EXPOSE_API_DOCS is set
    # (it lists every endpoint to anyone who asks).
    openapi_url=f"{settings.API_V1}/openapi.json" if settings.EXPOSE_API_DOCS else None,
    docs_url=f"{settings.API_V1}/docs" if settings.EXPOSE_API_DOCS else None,
    redoc_url=None,
    lifespan=lifespan,
)
errors.install(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
# Request timing per route (app/services/perfmon.py): pure ASGI, bounded in memory, no DB writes.
from app.services.perfmon import TimingMiddleware  # noqa: E402
app.add_middleware(TimingMiddleware)
from app.core.ttl import ClearOnWrite  # noqa: E402
app.add_middleware(ClearOnWrite)       # a user's write empties the 2-3 s read caches (core/ttl.py)

for r in (auth.router, labs.router, bookings.router, access.router,
          admin.router, issues.router, notifications.router, system.router,
          automation.router, analytics.router, ai.router, enrollment.router,
          monitor.router, commands.router, face_submissions.router,
          inventory.router, reusable.router, equipment.router, security.router,
          emergency.router, experiments.router, robots.router, knowledge.router, workcell.router, reliability.router, search.router,
          reports_center.router, incidents.router, uiperf.router, scan.router, voice.router, opcua.router, metrics.router):
    app.include_router(r, prefix=settings.API_V1)


@app.get(f"{settings.API_V1}/health", tags=["system"])
def health(db: Session = Depends(get_db)):
    """Unauthenticated liveness probe for Docker. Reveals nothing sensitive."""
    db_time = None
    try:
        # the database's own clock (clock check, tools/evidence/clock_check.py) - doubles as SELECT 1
        db_time = float(db.execute(text("SELECT extract(epoch from clock_timestamp())")).scalar())
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": db_ok,
        "time": datetime.now(timezone.utc).isoformat(),
        "db_time": db_time,
        "version": _build_info(),
    }


_BUILD: Optional[dict] = None


def _build_info() -> dict:
    """The deployed version, from the image's build args (docker build --build-arg BUILD_COMMIT/BUILD_TIME,
    set by tools/deploy/build_images.ps1 and deploy.py).

    2026-11-18 integration fix: the stamp used to be a git-ignored app/build_info.json that `COPY . .` baked
    into every hand-built image - a 28 Oct file (1be41ab) kept being reported by newer images. The file is now
    in .dockerignore, so an image carries only its own build args; the file is read only in a dev mount."""
    global _BUILD
    if _BUILD is None:
        import json
        import os
        commit = (os.environ.get("SMARTLAB_BUILD_COMMIT") or "").strip()
        built = (os.environ.get("SMARTLAB_BUILD_TIME") or "").strip()
        if commit:
            _BUILD = {"id": f"{commit}-{built}" if built else commit, "commit": commit,
                      "built_at": built or None, "source": "image build args"}
        else:
            try:
                with open(os.path.join(os.path.dirname(__file__), "build_info.json"), encoding="utf-8") as f:
                    _BUILD = {**json.load(f), "source": "build_info.json (dev mount)"}
            except (OSError, ValueError):
                _BUILD = {"id": "unstamped",
                          "note": "image built without --build-arg BUILD_COMMIT (use tools/deploy/build_images.ps1)"}
    return _BUILD


@app.websocket("/ws/activity")
async def ws_activity(ws: WebSocket, token: Optional[str] = Query(None),
                      ticket: Optional[str] = Query(None, max_length=64),
                      lab_id: Optional[int] = Query(None)):
    """
    Live activity and notification stream.

    Authenticated with a one-time ticket from POST /api/auth/ws-ticket (2026-11-11: the page no longer puts
    its sign-in token in the URL, where access logs keep it). The JWT as a query parameter is still accepted
    for scripts and pages loaded before the change. Staff
    receive every access event; a student receives only their own, plus their
    notifications. Read-only by design: the socket pushes events and accepts
    nothing that changes state.
    """
    uid = None
    if ticket:
        from app.core import ws_ticket as tickets
        uid = tickets.redeem(ticket)
    elif token:
        payload = decode_access_token(token)
        uid = int(payload["sub"]) if payload and "sub" in payload else None
    user = None
    if uid is not None:
        with SessionLocal() as db:
            user = db.get(User, uid)
            if user is not None and not user.is_active:
                user = None
            if user is not None:
                client = Client(user_id=user.id,
                                is_staff=user.role in (Role.ADMIN, Role.LAB_STAFF),
                                lab_filter=lab_id)
    if user is None:
        await ws.close(code=4401)
        return

    await manager.connect(ws, client)
    try:
        while True:
            await ws.receive_text()   # keepalive; content ignored
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)
