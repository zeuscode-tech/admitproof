#!/usr/bin/env python3
"""Acceptance checks against the real in-process FastAPI ASGI entrypoint; no keys or network.
All submitted values are synthetic. Run from backend with PYTHONPATH=. after compiling catalog.
"""
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

os.environ.setdefault("FI_AUTO_INSTRUMENT", "0")
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
from admitproof_backend.main import app

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "backend"
CATALOG = BASE / "data/catalog.json"
GOLD = BASE / "data/research-gold.json"
EXPECTED = {
    CATALOG: "99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38",
    GOLD: "e494e370f060796701adf586c49881b68702b7193e183c1aa1cc9ad66b1de668",
}
checks = []
def verify(label, condition):
    if not condition:
        raise AssertionError(label)
    checks.append(label)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

for path, expected in EXPECTED.items():
    verify(f"immutable {path.name}", digest(path) == expected)
marker = "qa-privacy-sentinel@example.invalid"
network_attempts = []
def deny(*_args, **_kwargs):
    network_attempts.append("blocked")
    raise AssertionError("The local research path attempted a network connection")

with patch("socket.create_connection", deny), patch("socket.getaddrinfo", deny), patch("socket.socket.connect", deny):
    with TestClient(app, raise_server_exceptions=False) as client:
        health = client.get("/health")
        verify("real catalog, 5 programs and local-only runtime",
               health.status_code == 200 and health.json()["program_count"] == 5
               and health.json()["is_fixture"] is False and health.json()["local_only"] is True)
        options = client.get("/v1/programs")
        verify("no-store /v1/programs", options.headers.get("cache-control") == "no-store")
        ids = {p["id"] for p in options.json()["programs"]}
        verify("all and only the five reviewed programs", ids == {
            "ujs-cst", "nwpu-cst", "jnu-cst", "buaa-cst", "sjtu-gc-cst"
        })
        response = client.post("/v1/compare", json={"profile": {"ielts_overall": 6,
                    "budget":{"amount":"20000","currency":"CNY"}}, "program_ids": sorted(ids)})
        verify("real comparison succeeds", response.status_code == 200)
        data = response.json()
        verify("not an admissions verdict", all(r["facets"]["admission"]["status"] == "not_determined"
                    for r in data["results"]))
        verify("no-store comparison", response.headers.get("cache-control") == "no-store")
        original = {e["id"]: e for e in json.loads(CATALOG.read_text())["evidence"]}
        # Independently verify every returned citation through the public evidence route.
        for eid, evidence in data["evidence"].items():
            verify(f"approved provenance {eid}", eid in original and
                   all(original[eid].get(k) == evidence.get(k) for k in
                       ("id", "program_id", "source_url", "cycle", "locator", "value")))
            r = client.get(f"/v1/evidence/{eid}")
            verify(f"source route {eid}", r.status_code == 200
                   and all(r.json().get(k) == evidence.get(k) for k in
                           ("id", "program_id", "source_url", "cycle", "locator", "value")))
        verify("unknown evidence ID rejected", client.get("/v1/evidence/unknown-qa-id").status_code == 404)
        response = client.post("/v1/compare", json={"profile": {"applicant_email": marker}})
        verify("unexpected profile field rejected", response.status_code == 422)
        verify("validation error never reflects submitted value", marker not in response.text)
        response = client.post("/v1/ask", json={"question": f"Email {marker}; is my IELTS enough?",
                    "profile": {"ielts_overall":6}})
        verify("question handled without unhandled exception", response.status_code in (200,422))
        verify("no raw synthetic identifier in response or trace", marker not in response.text)
        response = client.post("/v1/ask", json={"question":"Check https://example.invalid/private for the latest tuition.",
                    "profile":{}})
        verify("arbitrary source request does not result in server error", response.status_code in (200,422))
        verify("arbitrary source not included as evidence", "https://example.invalid/private" not in
               json.dumps(response.json().get("evidence", {})))
        response = client.get("/v1/reliability")
        verify("reliability response is no-store", response.headers.get("cache-control") == "no-store")
        verify("reliability does not contain synthetic identifier", marker not in response.text)
verify("no network attempts during runtime acceptance path", len(network_attempts) == 0)
for path, expected in EXPECTED.items():
    verify(f"runtime did not mutate {path.name}", digest(path) == expected)
print(json.dumps({"checks_passed": len(checks), "checks": checks,
                  "network_attempts":len(network_attempts)}, indent=2))
