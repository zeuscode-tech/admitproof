"""Conservative, currency-preserving costs and funding checks. No network, FX or net cost."""
from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from . import context

BASE = Path(__file__).resolve()
APPROVED_CATALOG = BASE.parents[2] / "data" / "catalog.json"
SUPPLEMENT = BASE.with_name("finance_evidence.json")
DIGESTS = (
    "99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38",
    "a2cf56514e57e09b7c6af832cd3724c3936b6e03479f106ede2268891915933c",
)
LIMITATIONS = [
    "Annual tuition alone is compared with the annual tuition budget. No exchange rate, living-cost total or scholarship deduction has been assumed.",
    "An indexed university is not a reviewed program. Missing evidence is unknown, not a fee waiver or a zero.",
    "An application date is not a scholarship cutoff. Discretionary awards, grade recognition and admission decisions remain with the institution.",
]


@lru_cache(maxsize=1)
def seed():
    raw = [APPROVED_CATALOG.read_bytes(), SUPPLEMENT.read_bytes()]
    if tuple(hashlib.sha256(blob).hexdigest() for blob in raw) != DIGESTS:
        raise RuntimeError("Unreviewed finance evidence version")
    data, extra = map(json.loads, raw)
    return (
        {x["id"]: x for x in data["programs"]},
        {x["id"]: x for x in data["sources"]},
        data["evidence"], data["source_issues"], extra,
    )


def facts(pid, *kinds):
    return [e for e in seed()[2] if e["program_id"] == pid and (not kinds or e["kind"] in kinds)]


def source(e):
    src = seed()[1][e["source_id"]]
    return {
        "evidence_id": e["id"], "source_id": e["source_id"], "url": src["url"],
        "locator": e["locator"], "checked_at": e.get("checked_at", seed()[4]["reviewed_on"]),
        "title": src["title"], "scope": e.get("scope_note") or None,
        "verification": "reviewed_snapshot_not_live",
    }


def distinct_sources(rows):
    return list({s["evidence_id"]: s for s in rows if s and s.get("evidence_id")}.values())


def unknown_money(kind):
    text = {
        "tuition": "No comparable, program-specific annual price is established.",
        "application_fee": "No application fee is established by the reviewed evidence.",
        "living_expenses": "No complete monthly living estimate is established. Accommodation or meals alone are not total living expenses.",
        "proof_of_funds": "No amount or waiver is established. Evidence of funds is not a cost.",
    }
    return {"status": "unknown", "amount": None, "currency": None, "period": None,
            "note": text[kind], "sources": [], "alternatives": []}


def money(pid, kind):
    result = unknown_money(kind)
    if not pid:
        return result
    rows = facts(pid, kind)
    extra = [r for r in seed()[4]["money"] if r["program"] == pid and r["kind"] == kind]
    if extra:
        r = extra[0]
        result.update(status=r["status"], amount=r["amount"], currency=r["currency"],
                      period=r["period"], note=r["note"], sources=[source(r)])
        return result
    if not rows:
        return result
    r = rows[0]
    result["sources"] = [source(r)]
    if r.get("value") is None or r["status"] != "verified":
        result["note"] = r.get("scope_note", result["note"])
        return result
    result.update(status="provisional" if r.get("is_provisional") else "verified", amount=str(r["value"]),
                  currency=r.get("currency"), period=r.get("period"))
    if kind == "proof_of_funds":
        extra_ids = set(r.get("backing_evidence_ids",[]))
        result["sources"] = distinct_sources([source(r)] + [source(e) for e in facts(pid) if e["id"] in extra_ids])
        result.update(derived=bool(r.get("value_is_derived")), formula=r.get("formula"),
                      strength=r.get("strength"), statement_months=r.get("statement_coverage_months"),
                      document_required=r.get("document_required"), accepted_documents=r.get("allowed_documents", []))
        result["note"] = r.get("scope_note") or "Financial evidence only; not an additional payment."
    elif kind == "tuition":
        result["note"] = "Annual tuition only. No funding or other expenses deducted."
        if r.get("is_provisional"):
            result["note"] += " The published amount is provisional."
    else:
        result["note"] = r.get("scope_note") or "One application, separate from tuition."
    return result


def scope_fit(profile, degree="bachelor", discipline="computer_science", intake="2027-autumn"):
    expected = {"degree": degree, "discipline": discipline, "intake": intake}
    return [k for k, v in expected.items() if v and getattr(profile, k, None) and getattr(profile, k) != v]


def compare_budget(profile, tuition, mismatches=()):
    budget = profile.budget
    if mismatches:
        return "unknown", "The saved course is outside the selected " + ", ".join(mismatches) + " scope.", None
    if not budget:
        return "unknown", "Enter an annual tuition budget for comparison.", None
    if tuition["amount"] is None:
        return "unknown", "No single comparable tuition amount is established.", None
    if tuition["currency"] != budget.currency:
        return "unknown", "Currency differs; no sourced conversion is available.", None
    if tuition["period"] not in ("academic_year", "year"):
        return "unknown", "The published billing period is not comparable to annual tuition.", None
    remainder = budget.amount - Decimal(tuition["amount"])
    return ("within_budget" if remainder >= 0 else "above_budget",
            "Compared with annual tuition in the original currency only. Not a total cost or funding decision.",
            format(remainder, "f"))


def scholarship(pid, profile):
    rows = facts(pid, "scholarship", "scholarship_amount") if pid else []
    scopes = scope_fit(profile)
    opportunities = []
    for r in seed()[4]["opportunities"]:
        if r["program"] != pid:
            continue
        checks = [{"criterion": "Published funding route for this program", "status":
                   "not_met" if r["condition"] == "excluded_route" else "documented"}]
        if scopes:
            checks.append({"criterion": "Intended course and intake match this funding route",
                           "status": "not_met", "fields": scopes})
        checks.extend({"criterion": requirement, "status": "institutional_review"}
                      for requirement in r["requirements"] if r["condition"] != "excluded_route")
        eligible = ("ineligible_for_reviewed_route" if r["condition"] == "excluded_route" else
                    "outside_profile_scope" if scopes else "not_determined")
        opportunities.append({
            "id": r["funder_id"], "evidence_id": r["id"], "name": r["name"], "summary": r["note"],
            "eligibility_status": eligible, "award_status": "not_determined", "checks": checks,
            "deadline": r.get("deadline"), "application_url": r.get("application_url"),
            "documents": r["documents"], "document_coverage": "partial" if r["documents"] else "not_established",
            "published_benefits": r.get("published_benefits", []), "deducted_from_budget": False,
            "sources": [source(r)],
        })
    conflicts = [{"amount": str(e["value"]), "currency": e.get("currency"), "period": e.get("period"),
                  "benefit": e.get("category"), "sources": [source(e)]}
                 for e in rows if e["kind"] == "scholarship_amount" and e["status"] == "conflicting"]
    citations = distinct_sources([source(e) for e in rows] + [s for o in opportunities for s in o["sources"]])
    status = "conflict" if conflicts else "competitive" if opportunities or rows else "unknown"
    defaults = {
        "conflict": "Published first-class housing allowances disagree. No single figure or award is used in the budget.",
        "competitive": "Applications may be considered for listed awards. Check each fund's rules; funding is not guaranteed.",
        "unknown": "No scholarship for this specific route is established in the reviewed sources.",
    }
    viable = [o for o in opportunities if o["eligibility_status"] != "ineligible_for_reviewed_route"]
    dates = {o["deadline"] for o in viable}
    urls = {o["application_url"] for o in viable}
    return {
        "status": status, "award_status": "not_determined", "eligibility_status": "not_determined",
        "amount": None, "summary": defaults[status], "conflicts": conflicts, "sources": citations,
        "opportunities": opportunities,
        "deadline": next(iter(dates)) if len(dates) == 1 else None,
        "application_url": next(iter(urls)) if len(urls) == 1 else None,
        "documents": [], "deducted_from_budget": False,
    }


def finance_item(university_id, name, prog, profile):
    pid = (prog.get("legacy_program_id") or prog.get("id")) if prog else None
    legacy = seed()[0].get(pid)
    tuition, fee, living, bank = (money(pid, k) for k in
                                  ("tuition", "application_fee", "living_expenses", "proof_of_funds"))
    aid = scholarship(pid, profile)
    if pid in context.IDS:
        context.contextual_finance(pid, tuition, fee, living, aid)
    scope = {
        "degree": (prog.get("degree") if prog else None) or (legacy or {}).get("level"),
        "discipline": (prog or {}).get("discipline") or ("computer_science" if legacy else None),
        "intake": (prog or {}).get("intake") or (legacy or {}).get("intake"),
    }
    mismatches = scope_fit(profile, **scope) if prog else []
    verdict, reason, difference = compare_budget(profile, tuition, mismatches)
    return {
        "university_id": university_id, "name": name, "program_id": (prog or {}).get("id"),
        "program_name": (prog or {}).get("name"), "scope": scope, "profile_scope_mismatches": mismatches,
        "tuition": tuition, "application_fee": fee, "living_expenses": living, "proof_of_funds": bank,
        "scholarship": aid, "budget_status": verdict, "budget_reason": reason,
        "annual_tuition_budget_difference": difference, "total_cost": None, "exchange_rate_used": None,
    }


def finance_listing(cat, req):
    out = []
    if req.university_ids is not None:
        for uid in req.university_ids:
            uni = cat.university(uid)
            if not uni:
                raise ValueError("Unknown university")
            programs = context.programs(cat, uid)
            if not programs and req.program_ids is None:
                out.append(finance_item(uid, uni["name"], None, req.profile))
            for p in programs:
                out.append(finance_item(uid, uni["name"], p, req.profile))
    else:
        for p in cat.all_programs():
            uid = p.get("university_id")
            legacy = seed()[0].get(p.get("legacy_program_id") or p.get("id"), {})
            uni = cat.university(uid) if uid else {}
            out.append(finance_item(uid, (uni or {}).get("name") or p.get("university_name") or legacy.get("university"), p, req.profile))
    if req.program_ids is not None:
        valid = {r["program_id"] for r in out}
        if set(req.program_ids) - valid:
            raise ValueError("Unknown or mismatched program")
        out = [r for r in out if r["program_id"] in req.program_ids]
    if req.budget_filter != "all":
        out = [r for r in out if r["budget_status"] == req.budget_filter]
    return {"items": out, "limitations": LIMITATIONS, "currency_conversion": None,
            "personal_awards_confirmed": 0, "reviewed_supplement": seed()[4]["reviewed_on"]}
