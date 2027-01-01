"""
History importer tests - fixtures only (git repo in a temp dir).
    py -m pytest -q tools/knowledge
"""
import json
import os
import subprocess

import pytest

import history
import kb

SECRET = "Camera#Secret99"


@pytest.fixture
def env(tmp_path):
    repo, home = tmp_path / "repo", tmp_path / "know"
    (repo / "backend/app/models").mkdir(parents=True)
    (repo / "backend/app/models/tables.py").write_text(
        'class Lab(Base):\n    """A laboratory."""\n    __tablename__ = "labs"\n'
        '    id: Mapped[int] = mapped_column(primary_key=True)\n\n'
        'class Booking(Base):\n    __tablename__ = "bookings"\n'
        '    id: Mapped[int] = mapped_column(primary_key=True)\n'
        '    lab_id: Mapped[int] = mapped_column(ForeignKey("labs.id"))\n', encoding="utf-8")
    (repo / ".env").write_text(f"CAMERA_SOURCE=rtsp://user:{SECRET}@10.0.0.5/s\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo)
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@t", "add", "."], cwd=repo)
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@t", "commit", "-qm", f"camera is rtsp://user:{SECRET}@10.0.0.5/s"], cwd=repo)
    home.mkdir()
    cfgp = tmp_path / "cfg.json"
    cfgp.write_text(json.dumps({"repo": str(repo), "vault": str(home / "vault"), "data": str(home / "data")}), encoding="utf-8")
    cfg = kb.load_config(str(cfgp))
    cfg["repo"] = str(repo)
    return cfg


def test_import_all_connectors_with_provenance(env):
    r = history.run_import(env)
    recs = history.load_records(env)
    assert {"commit", "table"} == {x["kind"] for x in recs} and r["records"] == len(recs)
    commit = next(x for x in recs if x["kind"] == "commit")
    assert commit["source"] == "git" and commit["time"] and commit["author"] == "T"


def test_secret_from_env_file_is_redacted_everywhere(env):
    history.run_import(env)
    history.pages(env)
    blob = open(os.path.join(env["data"], "history", "records.jsonl"), encoding="utf-8").read()
    for dp, _, fn in os.walk(env["vault"]):
        for n in fn:
            blob += open(os.path.join(dp, n), encoding="utf-8").read()
    assert SECRET not in blob and "REDACTED" in blob


def test_repeat_import_creates_no_duplicates(env):
    a = history.run_import(env)["records"]
    b = history.run_import(env)["records"]
    assert a == b and len(history.load_records(env)) == a


def test_broken_source_is_recorded_not_fatal(env):
    open(os.path.join(env["repo"], "backend/app/models/tables.py"), "w").write("class (")
    r = history.run_import(env)
    assert any(l["error"] for l in r["ledger"] if l["source"] == "schema")
    assert r["records"] > 0


def test_dry_run_writes_nothing(env):
    history.run_import(env, dry=True)
    assert not os.path.exists(os.path.join(env["data"], "history", "records.jsonl"))


def test_schema_dictionary_has_tables_and_foreign_keys(env):
    history.run_import(env)
    history.pages(env)
    dd = open(os.path.join(env["vault"], "06 - Database", "Database-Data-Dictionary.md"), encoding="utf-8").read()
    assert "`labs`" in dd and "`lab_id` -> `labs.id`" in dd and "labs ||--o{ bookings" in dd
