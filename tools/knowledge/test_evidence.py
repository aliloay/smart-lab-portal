"""The passages for questions without a finished answer (evidence.py, friendly.py): readable, dated, without paths and addresses."""
import json

import evidence
import friendly
import kb
import pytest


@pytest.fixture
def cfg(tmp_path):
    repo, home = tmp_path / "repo", tmp_path / "know"
    (repo / "docs").mkdir(parents=True)
    (repo / "tools" / "robot_monitor").mkdir(parents=True)
    (repo / "docs" / "LAMP_GUIDE.md").write_text("# Lamp\n\n## Colours\nThe lamp on the shelf is green when the scale is ready and red when it is not ready.\n", encoding="utf-8")
    (repo / "tools" / "robot_monitor" / "lamp.py").write_text(
        '"""Watches the lamp and tells the shelf when the scale is ready."""\nLAMP_WAIT_S = 45   # the lamp turns off after this time\n\n\n'
        "def blink(n):\n    x = [i * 7 for i in range(n)]\n    return x\n", encoding="utf-8")
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps({"repo": str(repo), "vault": str(home / "vault"), "data": str(home / "data"), "ollama": "http://127.0.0.1:9", "semantic": False,
                                "allow": ["docs/*.md", "tools/robot_monitor/*.py"]}), encoding="utf-8")
    c = kb.load_config(str(path))
    c["repo"] = str(repo)
    return c


def test_program_text_becomes_readable_text():
    t = friendly.prose('"""Counts parts."""\nDEVICE_STALE_SECONDS: int = 90   # a device is stale after this time\n#define CAMERA_POLL_MS 100 // ask the camera\nx = 3\n# first line\n# second line\n'
                       "def f(): return 1\n/* block\n comment */\n# -----------\n")
    assert "Counts parts." in t and "device stale seconds: 90. a device is stale after this time" in t and "camera poll ms: 100. ask the camera" in t
    assert "first line second line" in t and "comment" in t
    assert "def f" not in t and "x = 3" not in t and "---" not in t


def test_program_text_without_an_explanation_is_no_passage():
    assert friendly.prose("def test_x():\n    assert y == 3\n    for i in range(4):\n        z[i] = 1\n") == ""


def test_addresses_cards_and_links_are_taken_out():
    t = friendly.plain("The portal is at 192.168.1.77:8000, card 04:A1:B2:C3, see https://example.org/x and me@example.org")
    assert not any(x in t for x in ("192.168", "04:A1", "https", "@example"))


@pytest.mark.parametrize("source, kind", [("docs/ROBOTS.md", "DOCUMENTED"), ("backend/app/core/config.py", "CURRENT_CONFIG"), ("docs/testing/test-results.md", "TESTED"), ("docs/HANDOFF.md", "HISTORICAL")])
def test_the_kind_of_a_source(source, kind):
    assert friendly.kind(source, "documentation" if source.endswith(".md") else "source-code") == kind


def test_no_title_shows_a_path():
    for s in ("docs/ROBOTS.md", "backend/app/services/inventory.py", "firmware/SmartLab_Consumable_Bin/README.md", "tools/robot_monitor/collector.py", "docs/some/UNKNOWN_FILE_2026-11-02.md"):
        t = friendly.title(s, "Heading")
        assert t and "/" not in t and ".md" not in t and ".py" not in t and "_" not in t, (s, t)


def test_what_the_service_returns_has_no_path(cfg):
    kb.build_index(cfg, kb.scan(cfg))
    got = evidence.answer(cfg, {"question": "When does the lamp turn off?", "k": 4})["passages"]
    assert got and all("ref" not in g and set(g) >= {"title", "kind", "text", "score"} for g in got)
    text = json.dumps(got)
    assert "lamp wait s: 45. the lamp turns off after this time" in text and "range(n)" not in text and "tools/lamp.py" not in text
