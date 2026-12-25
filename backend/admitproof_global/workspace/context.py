"""Partially researched programs. Existence/indicative figures are not a verified application."""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[2] / "data" / "global-research-seeds.json"
ROWS = {
    "ror:05a28rw58": ("ethz-bsc-cs","ethz-bsc-mechanical","ethz-bsc-environment"),
    "ror:052gg0110": ("oxford-msc-advanced-cs","oxford-msc-economics-development","oxford-mst-ancient-history"),
    "ror:042nb2s44": ("mit-eecs-phd","mit-be-phd"),
}
IDS = {pid: uid for uid, pids in ROWS.items() for pid in pids}


@lru_cache(maxsize=1)
def reviewed():
    return {u["university_id"]: u for u in json.loads(SOURCES.read_text(encoding="utf-8"))["universities"]}


def _official(pid, url_part):
    return next(s for s in reviewed()[IDS[pid]]["sources"] if s["program_id"] == pid and url_part in s["url"])


class _Scope:
    education_country = None


def programs_for(uid):
    if uid not in ROWS or uid not in reviewed():
        return []
    return [program_for(uid, pid) for pid in ROWS[uid]]


def program_for(uid, pid):
    uidrow = reviewed()[uid]
    pairs = [(n,item) for n,item in enumerate(uidrow["sources"],1) if item["program_id"] == pid]
    src = pairs[0][1]
    degree, intake = src["degree"], src["intake"]
    evidence, sources = [], []
    for n, item in pairs:
        sid = f"v3.{pid}.source{n}"
        sources.append({"id": sid, "url": item["url"], "title": item["title"],
                        "retrieved_at_utc": item["checked_at"], "observation": item["method"]})
        for i, e in enumerate(item["evidence"], 1):
            evidence.append({"id": f"v3.{pid}.s{n}.e{i}", "source_id": sid, "source_url": item["url"],
                             "program_id": pid, "locator": e["locator"], "excerpt": e["excerpt"],
                             "fact": e["fact"], "kind": e["claim_type"], "checked_at": e.get("checked_at", item["checked_at"]),
                             "scope_note": e.get("scope_note") or item["program_name"], "status": "contextual"})
    docrows, daterows, _ = planning_evidence(pid, _Scope())
    docs = []
    known_ids = {e["id"] for e in evidence}
    for label, c in docrows:
        # An instruction not to upload a file is never a required document.
        if c.get("planning_kind") == "planning_task":
            continue
        docs.append({"value": label, "evidence_ids": [c["evidence_id"]], "source_url": c["url"]})
        if c["evidence_id"] in known_ids:
            continue  # structured rule above is already this checklist item's citation
        evidence.append({"id": c["evidence_id"], "source_id": c["source_id"], "source_url": c["url"],
                         "program_id": pid, "locator": c["locator"], "excerpt": label, "kind": "document_required",
                         "checked_at": c["checked_at"], "scope_note": "Selected public application materials; not a complete checklist.",
                         "excerpt_type": "researcher_paraphrase", "status": "contextual"})
    dates = [{"event":"application_closes", "value": d["date"], "source_url": d["source"]["url"],
              "evidence_ids": [d["source"]["evidence_id"]], "status": "contextual",
              "time_local": d.get("time_local"), "timezone": d.get("timezone")} for d in daterows]
    appfee = None
    if pid in ("mit-eecs-phd", "mit-be-phd"):
        c = ref(pid, "fee", "graduate-admissions-faqs" if pid == "mit-eecs-phd" else "how-do-i-apply", evidence_type="application_fee")
        appfee = {"value":"90", "currency":"USD", "period":"per_application", "evidence_ids":[c["evidence_id"]], "source_url":c["url"]}
    return {
        "id": pid, "name": src["program_name"], "degree": degree, "discipline": src["discipline"],
        "intake": intake, "language": "en" if pid == "oxford-msc-advanced-cs" else None,
        "verification_status": "partially_researched", "university_id": uid,
        "university_name": uidrow["university_name"], "source_url": src["url"],
        "legacy_program_id": None, "tuition": None, "financial_evidence": None, "scholarships": [],
        "application_fee": appfee, "deadlines": dates, "documents": docs,
        "evidence_ids": [e["id"] for e in evidence], "evidence": evidence, "sources": sources,
    }


def programs(cat, uid):
    return cat.programs(uid)


def ref(pid, key, url_part, locator=None, evidence_type=None, index=0):
    s = _official(pid, url_part)
    n = reviewed()[IDS[pid]]["sources"].index(s) + 1
    eid = "v3." + pid + "." + key
    checked_at = s["checked_at"]
    if locator is None:
        e = [e for e in s["evidence"] if e["claim_type"] == evidence_type][index]
        i = s["evidence"].index(e) + 1
        eid = f"v3.{pid}.s{n}.e{i}"
        locator = e["locator"]
        checked_at = e.get("checked_at", checked_at)
    return {"evidence_id": eid, "source_id": f"v3.{pid}.source{n}", "url": s["url"], "locator": locator,
            "checked_at": checked_at, "title": s["title"], "scope": s["program_name"],
            "verification": "reviewed_snapshot_not_live"}


def contextual_finance(pid, tuition, fee, living, aid):
    if pid == "ethz-bsc-cs":
        citations = [ref(pid, f"tuition{i+1}", "tuition-fees", evidence_type="tuition", index=i) for i in range(2)]
        tuition.update(status="conditional_rate", currency="CHF", period="semester", alternatives=[
            {"group": g, "amount": a, "currency": "CHF", "period": "semester", "sources": [s]}
            for g,a,s in zip(("Fee group 1","Fee group 2"), ("730","2190"), citations)],
            note="ETH sets the fee group. These are tuition per semester, not conflicting annual prices. Other compulsory charges are separate.",
            sources=citations)
    if pid == "oxford-msc-advanced-cs":
        u = "msc-advanced-computer-science"
        cite = ref(pid, "tuition", u, evidence_type="tuition")
        tuition.update(status="conditional_rate", currency="GBP", period="academic_year", alternatives=[
            {"group": g, "amount": a, "currency": "GBP", "period": "academic_year", "sources": [cite]}
            for g,a in (("Home","20100"),("Overseas","46350"))], sources=[cite],
            note="2027–28 course fees. Residence alone does not establish Home or Overseas fee status. Excludes living costs.")
        living.update(status="estimate", currency="GBP", period="month",
                      range={"min":"1475","max":"2175","currency":"GBP","period":"month"},
                      note="Estimated monthly living costs for one single, full-time student in 2027–28; not tuition.",
                      sources=[ref(pid,"living",u,evidence_type="living_costs")])
        c = ref(pid,"funding",u,evidence_type="scholarship")
        aid.update(status="competitive", summary="Apply by the January course deadline and secure an offer to be considered for many Oxford awards; some require separate applications. No amount is assumed.",
                   sources=[c], conditions=["January course deadline and an offer", "Award-specific rules may require a separate application"])
    if pid == "oxford-msc-economics-development":
        cite = ref(pid, "tuition", "msc-economics-development", evidence_type="tuition")
        tuition.update(status="conditional_rate", currency="GBP", period="academic_year", alternatives=[
            {"group": g, "amount": a, "currency": "GBP", "period": "academic_year", "sources": [cite]}
            for g,a in (("Home","33940"),("Overseas","43150"))], sources=[cite],
            note="Oxford assesses fee status; neither residence nor benefit eligibility determines this course's rate.")
    if pid == "mit-be-phd":
        fee.update(status="verified", amount="90", currency="USD", period="per_application",
                   note="The Biological Engineering program links waiver guidance; a fee waiver is not assumed.",
                   sources=[ref(pid, "fee", "how-do-i-apply", evidence_type="application_fee")])
    if pid == "mit-eecs-phd":
        u = "graduate-admissions-faqs"
        fee.update(status="verified", amount="90", currency="USD", period="per_application",
                   note="Application processing fee. Waivers may be requested where eligible; no waiver is assumed.",
                   sources=[ref(pid,"fee",u,evidence_type="application_fee")])
        aid.update(status="conditional_support", summary="Doctoral funding applies only after admission and depends on satisfactory progress; it is not an award to an applicant.",
                   sources=[ref(pid,"support",u,evidence_type="scholarship")], conditions=["Admission to MIT EECS", "Satisfactory progress"])


def planning_evidence(pid, profile):
    # Each tuple is a deliberately limited checklist, not a claim of complete admissions coverage.
    rows, dates, questions = [], [], ["Only selected official requirements were reviewed; confirm the complete application checklist."]
    def doc(code, label, slug, loc):
        rows.append((label, ref(pid, code, slug, locator=loc)))
    if pid == "oxford-msc-advanced-cs":
        slug = "msc-advanced-computer-science"
        for code, label, loc in [
            ("refs", "Register three referees; academic references are preferred", "Completing your application / Referees"),
            ("records", "Official university transcripts, with certified English translations if applicable", "Completing your application / Official transcripts"),
            ("cv", "Prepare a CV or résumé", "Completing your application / CV"),
            ("statement", "English statement of purpose (maximum 1,000 words)", "Completing your application / Statement of purpose")]:
            doc(code, label, slug, loc)
        dates.append({"date": "2027-01-06", "label": "2027–28 application closes (12:00 UK time)",
                      "kind": "application", "time_local": "12:00", "timezone": "Europe/London",
                      "scope_note": "Course deadline, not a universally applicable funding deadline.",
                      "source": ref(pid, "deadline", slug, evidence_type="deadline")})
    elif pid in ("oxford-msc-economics-development","oxford-mst-ancient-history"):
        # The planner and advisor use the same program-scoped document facts.
        # This branch adds no checklist rows to the original CS or China routes.
        course = _official(pid, "ox.ac.uk/admissions/graduate/courses/")
        if getattr(profile, "intake", None) in (None, course["intake"]):
            for ix, item in enumerate(e for e in course["evidence"] if e["claim_type"] == "documents"):
                if item.get("planning_kind") not in ("document", "planning_task"):
                    continue
                cite = ref(pid, "", course["url"], evidence_type="documents", index=ix)
                cite["planning_kind"] = item["planning_kind"]
                rows.append((item["fact"], cite))
        else:
            questions.append("These document instructions apply to 2027–28 entry, not the intake in your profile.")
        econ = pid.endswith("development")
        due = "2027-01-26" if econ else "2027-01-05"
        slug = "msc-economics-development" if econ else "mst-ancient-history"
        dates.append({"date": due, "label": "2027–28 application closes (12:00 UK time)", "kind":"application",
                      "time_local":"12:00", "timezone":"Europe/London", "scope_note":"Publisher course deadline.",
                      "source":ref(pid,"deadline",slug,evidence_type="deadline")})
    elif pid == "mit-be-phd":
        questions.append("The official December cutoff does not specify a cycle year; confirm the next application period.")
    elif pid == "mit-eecs-phd":
        slug = "graduate-admissions-faqs"
        for code,label in [("refs","Three recommendation letters"),
                           ("record","Subject and grade record; upload transcript copies"),
                           ("essays","Research goals essay and academic-journey essay")]:
            doc(code,label,slug,"Graduate admissions FAQs, questions 2 and 6")
        questions.append("The official page's start and deadline years conflict. Do not infer the next application date; ask EECS.")
    elif pid == "ethz-bsc-cs":
        if profile.education_country != "CH":
            for code,label in [("cv","Prepare a résumé for the non-Swiss certificate route"),
                               ("school","School-leaving certificate and three years of school reports (non-Swiss certificate route)"),
                               ("language","Confirm whether a recognized German C1 certificate is required")]:
                doc(code,label,"how-to-apply","Non-Swiss upper secondary certificate route / application documents")
            questions.append("Confirm the credential route and whether an entrance exam changes the earliest possible intake. No year-specific deadline inferred.")
        else:
            questions.append("Non-Swiss certificate guidance does not verify the Swiss qualification route.")
    return rows, dates, questions
