"""Oxford 2027–28: program-scoped document advice through the actual combined API.

Uses frozen official course extracts, a real local Future AGI tracer and evaluator,
and a disposable workspace. Network stays disabled; passing is not a live recheck.
"""
from pathlib import Path
import time

import pytest
from fastapi.testclient import TestClient

from admitproof_global.catalog import compile_catalog
from admitproof_global.main import app
from admitproof_global.research import api as research_api
from admitproof_global.research.extract import intents
from admitproof_global.research.observation import PublicObserver
from admitproof_global.research.store import Snapshots

OXFORD = "ror:052gg0110"
CS = "oxford-msc-advanced-cs"
ECON = "oxford-msc-economics-development"
HIST = "oxford-mst-ancient-history"
URLS = {
    CS: "https://www.ox.ac.uk/admissions/graduate/courses/msc-advanced-computer-science",
    ECON: "https://www.ox.ac.uk/admissions/graduate/courses/msc-economics-development",
    HIST: "https://www.ox.ac.uk/admissions/graduate/courses/mst-ancient-history",
}
REVIEW = "2026-12-25T05:40:43Z"


@pytest.fixture(scope="module")
def ox_catalog(tmp_path_factory):
    path = tmp_path_factory.mktemp("oxford-v31") / "global.sqlite3"
    compile_catalog(Path(__file__).resolve().parents[1] / "data/global-universities.json", path)
    return path


@pytest.fixture
def browser_api(ox_catalog, monkeypatch, tmp_path):
    monkeypatch.setenv("ADMITPROOF_GLOBAL_CATALOG", str(ox_catalog))
    monkeypatch.setenv("ADMITPROOF_WORKSPACE_DB", str(tmp_path / "workspace.sqlite3"))
    def forbidden_fetch(*args, **kwargs):
        raise AssertionError("This test must not request an external website.")
    manager = research_api.Jobs(PublicObserver(Snapshots(tmp_path / "observations.sqlite3"),
                                                online=False, fetcher=forbidden_fetch))
    monkeypatch.setattr(research_api, "service", lambda: manager)
    with TestClient(app, client=("synthetic-oxford-test", 41000)) as client:
        yield client
    manager.pool.shutdown()


def ask(client, pid, question, intake="2027-autumn"):
    payload = {"university_id": OXFORD, "question": question, "profile": {"intake": intake}}
    if pid:
        payload["program_id"] = pid
    start = client.post("/v3/research/jobs", json=payload)
    assert start.status_code == 202, start.text
    until = time.monotonic() + 30
    while time.monotonic() < until:
        response = client.get(start.json()["status_url"])
        assert response.status_code == 200
        result = response.json()
        if result["status"] not in ("queued", "running"):
            assert result["status"] != "failed", result
            return result
        time.sleep(.02)
    pytest.fail("Advising job did not reach a terminal state")


@pytest.mark.parametrize("pid,question,expected,not_expected", [
    (CS, "Should I upload my CV?", ("Upload a separate CV", "typical", "1,000"), ("removes separate CV", "2,000", "700 words")),
    (ECON, "Do I need essays?", ("do not upload a separate CV", "2,000–4,000", "two single-author economics essays"), ("up to 2,000 words per sample", "700 words", "Upload a separate CV for this course")),
    (HIST, "What written work must I send?", ("do not upload a separate CV", "700 words", "up to 2,000 words per sample", "at least one"), ("4,000", "1,000", "Upload a separate CV for this course")),
])
def test_advisor_serves_only_exact_course(browser_api, pid, question, expected, not_expected):
    answer = ask(browser_api, pid, question)
    assert answer["program_id"] == pid and not answer["trace"]["hosted"]
    assert answer["evaluation"]["passed"] == answer["evaluation"]["total"] == 5
    assert answer["intents"] == ["documents"]
    finding, = answer["findings"]
    assert finding["status"] == "reviewed_context"
    detail = finding["detail"].lower()
    assert all(v.lower() in detail for v in expected)
    assert not any(v.lower() in detail for v in not_expected)
    assert set(finding["evidence_ids"]) == {e["id"] for e in answer["evidence"]}
    assert all(e["source_url"] == URLS[pid] and e["intake"] == "2027-autumn"
               and e["status"] == "official_extract_context" and e["method"] == "official_search_cache"
               and e["locator"].startswith("Completing your application /")
               and e["checked_at"] == REVIEW and e["content_sha256"] is None for e in answer["evidence"])
    assert all(c["fact_freshness"] == "not_assessed" for c in answer["source_checks"])


def test_document_intent_does_not_guess_program_or_transfer_intake(browser_api):
    unclear = ask(browser_api, None, "Can I send a CV?")
    assert unclear["clarification_questions"] and not unclear["findings"] and not unclear["evidence"]
    wrong = ask(browser_api, ECON, "Should I upload my résumé?", intake="2028-autumn")
    assert all(f["status"] == "different_intake" for f in wrong["findings"])
    assert all(e["status"] == "different_intake_context" for e in wrong["evidence"])
    assert "documents" not in intents("How can I resume my application?")


@pytest.mark.parametrize("question,needs_clarification", [
    ("MUST I upload a CV?", False),
    ("Which documents must I put in the application?", False),
    ("Would 30,000 EUR cover tuition?", False),
    ("What is tuition at EUR?", True),
    ("What written work is required at MUST?", True),
    ("Do I need an essay at mit?", True),
])
def test_institution_acronyms_are_not_ordinary_words_or_money(browser_api, question, needs_clarification):
    row = ask(browser_api, CS, question)
    named_conflict = any("institution named" in text for text in row["clarification_questions"])
    assert named_conflict is needs_clarification
    if needs_clarification:
        assert not row["source_checks"] and not row["findings"]
    else:
        assert row["findings"]


@pytest.mark.parametrize("pid,count,doc_count", [(ECON, 2, 1), (HIST, 3, 2)])
def test_course_detail_plan_and_export_use_same_citations(browser_api, pid, count, doc_count):
    detail = browser_api.get("/v3/universities/" + OXFORD).json()
    program = next(p for p in detail["programs"] if p["id"] == pid)
    assert program["verification_status"] == "partially_researched"
    assert program["admission_decision"] == "not_determined"
    assert len(program["documents"]) == doc_count
    assert not any("cv" in d["value"].lower() for d in program["documents"])

    new = browser_api.post("/v3/workspace", json={})
    assert new.status_code == 201
    headers = {"Authorization": "Bearer " + new.json()["token"]}
    state = new.json()["workspace"]
    payload = {k: v for k,v in state.items() if k != "updated_at"}
    payload.update(profile={"intake":"2027-autumn"},
                   applications=[{"university_id":OXFORD, "program_id":pid, "status":"preparing"}])
    saved = browser_api.put("/v3/workspace", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    for path in ("/v3/workspace/plan", "/v3/workspace/export"):
        response = browser_api.get(path, headers=headers)
        assert response.status_code == 200, response.text
        row, = response.json()["universities"]
        assert row["program_id"] == pid
        assert len(row["checklist"]) == count
        assert sum(c["category"] == "document" for c in row["checklist"]) == doc_count
        notice, = [c for c in row["checklist"] if c["category"] == "planning_task"]
        assert "do not upload" in notice["label"].lower()
        assert all(c["source_url"] == URLS[pid] and c["source"]["checked_at"] == REVIEW
                   and c["evidence_id"] in program["evidence_ids"] for c in row["checklist"])

    payload["revision"] = saved.json()["revision"]
    payload["profile"]["intake"] = "2028-autumn"
    wrong = browser_api.put("/v3/workspace", headers=headers, json=payload)
    assert wrong.status_code == 200, wrong.text
    stale, = browser_api.get("/v3/workspace/plan", headers=headers).json()["universities"]
    assert not any(c["source_url"] == URLS[pid] for c in stale["checklist"])
    assert any("not the intake" in g for g in stale["unresolved"])
