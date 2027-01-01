"""Fill a test database with the small invented laboratory (backend/tests/small_lab.py), for asking the assistant (2026-12-29).

    cd backend && python ../tools/assistant_eval/fixture.py [day|screws|stale|hazard|empty]
    cd backend && python ../tools/assistant_eval/fixture.py beat

Every table of the database is dropped and filled again, so the script refuses any database whose name does not end in
"_test". "beat" keeps the reporting devices of a filled test database alive (a node counts as offline after 90 s).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

for _p in (Path(__file__).resolve().parents[2] / "backend" if len(Path(__file__).resolve().parents) > 2 else None, Path.cwd()):
    if _p is not None and (_p / "tests" / "small_lab.py").is_file():
        sys.path.insert(0, str(_p))
        break
from tests.small_lab import LABS, PASSWORD, PEOPLE, email, fill  # noqa: E402,F401


def only_a_test_database() -> None:
    from sqlalchemy.engine import make_url
    if not (make_url(os.environ["DATABASE_URL"]).database or "").endswith("_test"):
        raise SystemExit("refusing: the database name does not end in _test")


def beat(every: float = 20.0) -> None:
    """The nodes that reported when the database was filled go on reporting: their newest rows move with the clock."""
    import time

    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError, ProgrammingError

    from app.db.session import engine
    only_a_test_database()
    newest = "now() - interval '8 seconds'"
    while True:
        try:
            with engine.begin() as c:
                c.execute(text(f"UPDATE devices SET last_seen_at = {newest}, is_online = true "
                               "WHERE last_seen_at = (SELECT max(last_seen_at) FROM devices)"))
                for table in ("sensor_readings", "inventory_measurements"):
                    c.execute(text(f"UPDATE {table} SET recorded_at = recorded_at + ({newest} - (SELECT max(recorded_at) FROM {table}))"))
                c.execute(text(f"UPDATE inventory_bins SET last_measured_at = {newest}"))
        except (OperationalError, ProgrammingError) as exc:                       # the database is being filled again just now
            print("beat:", type(exc).__name__, flush=True)
        time.sleep(every)


def seed(scenario: str = "day") -> None:
    only_a_test_database()
    import app.models  # noqa: F401 - the tables must be known before they are dropped
    from app.db.session import Base, SessionLocal, engine
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        fill(db, scenario)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "day"
    if which == "beat":
        beat()
    seed(which)
    print("seeded", which)
