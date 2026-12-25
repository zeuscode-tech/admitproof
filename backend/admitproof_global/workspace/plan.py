"""Build a personal roadmap from selected scopes; project tasks are not admissions rules."""
from __future__ import annotations

from . import context, finance
from .store import stamp
from ..profile import ApplicantProfile

PLAN_TASKS = (
    ("planning.program", "Identify a specific degree, course and intake in the official directory"),
    ("planning.requirements", "Review current requirements and save the official evidence"),
    ("planning.deadline", "Confirm the date and time for the exact application route"),
)
PRIVACY = ("Anonymous plan for this browser. Progress and notes are self-reported, not submitted to a university. "
           "Do not store names, identifiers or documents. No applicant data is sent to the source websites. "
           "Server access expires after 30 days without a saved update; expired rows are cleaned at the next workspace access; free hosting may reset its local disk earlier. "
           "Export before clearing browser data.")
NO_PROGRAM = "No specific reviewed program is selected. A university listing alone cannot establish required documents, fees or dates."


def _event_date(r):
    return {"date":r["value"], "label":r["event"].replace("_"," ").capitalize(), "kind":"application",
            "source":finance.source(r), "time_local":r.get("time_local"), "timezone":r.get("timezone"),
            "scope_note":r.get("scope_note") or ("A batch may close early if its quota is filled." if r.get("may_close_early_if_full") else None)}


def checklist_and_dates(program, profile):
    rows, dates, unresolved = [], [], []
    def add(identifier, label, source, category="document", optional_scope=None):
        rows.append({"id":identifier,"label":label,"category":category,
                     "source_url":source["url"] if source else None,
                     "evidence_id":source["evidence_id"] if source else None, "source":source,
                     "scope_note":optional_scope})
    if not program:
        for key, text in PLAN_TASKS:
            add(key, text, None, "planning_task")
        return rows, dates, [NO_PROGRAM]
    pid = program.get("legacy_program_id") or program["id"]
    if pid in context.IDS:
        docs, dates, unresolved = context.planning_evidence(pid,profile)
        for label,c in docs:
            add(c["evidence_id"],label,c,category=c.get("planning_kind","document"),optional_scope="Contextual checklist from published guidance; additional materials may apply.")
        if not docs:
            for key, title in PLAN_TASKS[1:]:
                add(key,title,None,"planning_task")
        return rows, dates, unresolved
    for e in finance.facts(pid, "document_required"):
        if e["status"] == "verified":
            add(e["id"], e["value"], finance.source(e), optional_scope=e.get("scope_note"))
    for e in finance.facts(pid, "deadline"):
        if e["status"] == "verified" and e.get("value") and e.get("date_precision") == "day":
            d = _event_date(e)
            if "csca" in e["event"]:
                d["kind"] = "conditional_document"
            dates.append(d)
        else:
            unresolved.append(e.get("scope_note") or "No current date verified for this requirement.")
    for issue in finance.seed()[3]:
        if pid in issue["program_ids"] and (issue["id"] != "kg_vocational" or profile.educational_background == "vocational_college"):
            unresolved.append(issue["action"])
    # Only include extra funding-specific tasks/dates when a user wants funding research.
    if profile.scholarship_preference in ("preferred","required"):
        for o in finance.scholarship(pid, profile)["opportunities"]:
            if o["eligibility_status"] in ("ineligible_for_reviewed_route", "outside_profile_scope"):
                continue
            c = o["sources"][0]
            for i, doclabel in enumerate(o["documents"]):
                add(o["evidence_id"] + ".doc" + str(i+1), doclabel + " (" + o["name"] + ")", c, "scholarship_document",
                    "Only if applying for this particular award.")
            if o["deadline"]:
                dates.append({"date":o["deadline"],"label":o["name"] + " application deadline",
                              "kind":"scholarship","source":c,"time_local":None,"timezone":None,
                              "scope_note":"Separate from the admission deadline. No closing hour assumed."})
    return rows, dates, unresolved


def inferred_program(programs, profile):
    """Do not guess a route simply because a single reviewed program is attached."""
    if not profile.degree or not profile.discipline or not profile.intake:
        return None
    matches = [p for p in programs if all(p.get(f) == getattr(profile, f) for f in ("degree","discipline","intake"))]
    return matches[0] if len(matches) == 1 else None


def specific(cat, uid, program_id, profile):
    programs = context.programs(cat, uid)
    if program_id is not None:
        program = next((p for p in programs if p["id"] == program_id), None)
        if not program:
            raise ValueError("Unknown program for this university")
        return program
    return inferred_program(programs, profile)


def validate_update(cat, state, prior):
    used = set(state.saved) | {r.university_id for r in (*state.notes,*state.applications,*state.research)}
    existing = set(prior.get("saved",[])) | {
        item["university_id"] for field in ("notes","applications","research") for item in prior.get(field,[])
    }
    missing = {uid for uid in used if not cat.university(uid)}
    if missing - existing:
        raise ValueError("Unknown university")
    prior_apps = {(a["university_id"], a.get("program_id")): set(a["completed"]) for a in prior.get("applications",[])}
    for a in state.applications:
        previous = (a.university_id,a.program_id)
        try:
            p = specific(cat,a.university_id,a.program_id,state.profile)
        except ValueError:
            if previous not in prior_apps or not set(a.completed) <= prior_apps[previous]:
                raise
            # A previously saved program can disappear on a registry update. Allow
            # preserving its personal status without manufacturing evidence.
            continue
        docs, _, _ = checklist_and_dates(p, state.profile)
        # Preserve prior self-checks after profile changes; never treat a hidden/stale
        # item as meeting a newly visible requirement or accept arbitrary checklist keys.
        allowed = {d["id"] for d in docs} | prior_apps.get((a.university_id,a.program_id), set())
        if not set(a.completed) <= allowed:
            raise ValueError("Unknown checklist item for this program")
    refs = {}
    for r in state.research:
        cached = prior.get("_snapshot_metadata",{}).get(r.snapshot_id)
        if cached and cached.get("status") == "saved_public_source" and cached["university_id"] == r.university_id:
            refs[r.snapshot_id] = cached
            continue
        from ..research.api import get_public_snapshot
        snapshot = get_public_snapshot(r.snapshot_id)
        if not snapshot:
            # Do not import a client supplied URL/excerpt, even on an old backup. An
            # expired ID is not treated as reviewed evidence; users can research again.
            refs[r.snapshot_id] = {"university_id":r.university_id,"snapshot_id":r.snapshot_id,
                                   "status":"unavailable", "url":None,"checked_at":None}
            continue
        if snapshot.get("university_id") != r.university_id:
            raise ValueError("Evidence belongs to a different university")
        refs[r.snapshot_id] = {k:snapshot.get(k) for k in
                               ("university_id","snapshot_id","url","checked_at","version","content_sha256")}
        refs[r.snapshot_id]["status"] = "saved_public_source"
        refs[r.snapshot_id]["fact_verification"] = "public_observation_not_reviewed_admissions_fact"
    return refs


def _plan_row(cat, uni, program, app, note, refs, profile):
    uid = uni["id"]
    status = app.get("status") if app else "not_started"
    completed = set(app.get("completed", [])) if app else set()
    docs, dates, gaps = checklist_and_dates(program, profile)
    for d in docs:
        d["complete"] = d["id"] in completed
    fin = finance.finance_item(uid, uni["name"], program, profile)
    if fin["profile_scope_mismatches"]:
        gaps.append("Your current profile differs from the selected program's " + ", ".join(fin["profile_scope_mismatches"]) + ". Its published facts do not establish your fit.")
    if fin["tuition"]["amount"] is None:
        gaps.append(fin["tuition"]["note"])
    if fin["proof_of_funds"]["amount"] is None:
        gaps.append(fin["proof_of_funds"]["note"])
    if profile.scholarship_preference in ("required", "preferred"):
        gaps.append("Funding has not been awarded. Keep potential support out of your budget.")
    actions = []
    if not profile.degree or not profile.discipline or not profile.intake:
        actions.append("Set an intended degree, subject and intake to compare the right application routes.")
    if program and not app:
        actions.append("Track this course to record your application status and document progress.")
    if fin["budget_status"] == "above_budget":
        actions.append("Review the tuition gap or compare a lower-priced course; unawarded aid is not available funding.")
    if app and status == "submitted":
        actions.append("Monitor the university's own portal for a decision. This tracker does not submit or verify an application.")
    elif app and status == "decision_received":
        actions.append("Read the official decision and confirm any conditions directly in the institution's portal.")
    elif app and status == "withdrawn":
        actions.append("Marked withdrawn in your tracker only; contact the institution yourself if an official withdrawal is needed.")
    if status not in ("submitted", "decision_received", "withdrawn"):
        pending = next((d for d in docs if not d["complete"]), None)
        if pending:
            actions.append(("Prepare: " if pending["category"] != "planning_task" else "Next: ") + pending["label"])
        elif docs:
            actions.append("Your listed checks are ticked. Verify the complete current guidance before submitting.")
    cited = [d["source"] for d in docs if d["source"]] + [d["source"] for d in dates]
    cited.extend(s for k in ("tuition","application_fee","living_expenses","proof_of_funds","scholarship")
                  for s in fin[k]["sources"])
    clean_dates = [{**{k:v for k,v in d.items() if k != "source"}, "source_url":d["source"]["url"],
                    "evidence_id":d["source"]["evidence_id"]} for d in dates]
    return {
        "university_id": uid, "name": uni["name"], "program_id": (program or {}).get("id"),
        "program_name": (program or {}).get("name"), "scope":fin["scope"],"status":status,
        "checklist":docs, "deadlines":sorted(clean_dates, key=lambda d:(d["date"],d["label"])),
        "next_actions":list(dict.fromkeys(actions)), "unresolved":list(dict.fromkeys(gaps)),
        "sources":finance.distinct_sources(cited), "notes":note, "research_sources":refs, "finance":fin,
        "progress":{"completed": sum(d["complete"] for d in docs), "listed":len(docs),
                    "basis":"Self-reported planning progress, not verified submission or admission."},
    }


def build_plan(cat, state):
    profile = ApplicantProfile.model_validate(state["profile"])
    notes = {n["university_id"]:n["text"] for n in state["notes"]}
    apps = state["applications"]
    metadata = state.get("_snapshot_metadata",{})
    research = {}
    for r in state.get("research",[]):
        research.setdefault(r["university_id"],[]).append(metadata.get(r["snapshot_id"]) or
                   {**r,"url":None,"checked_at":None,"status":"unavailable"})
    ids = list(dict.fromkeys([*state["saved"],*(a["university_id"] for a in apps),*notes,*research]))
    rows=[]
    for uid in ids:
        uni = cat.university(uid)
        if not uni:
            # An incremental catalog edition must not silently erase personal progress.
            rows.append({"university_id":uid,"name":"University no longer indexed","program_id":None,
                         "status":"catalog_entry_unavailable","checklist":[],"deadlines":[],"sources":[],
                         "notes":notes.get(uid), "research_sources":research.get(uid,[]),
                         "next_actions":["Recheck this university in the current edition."],
                         "unresolved":["Former catalog entry is unavailable; no facts inferred."],"finance":None})
            continue
        own = [a for a in apps if a["university_id"] == uid] or [None]
        for app in own:
            try:
                p = specific(cat, uid, (app or {}).get("program_id"), profile)
            except ValueError:
                p = None
            rows.append(_plan_row(cat,dict(uni,id=uid),p,app,notes.get(uid),research.get(uid,[]),profile))
    calendar = sorted([{"university_id":r["university_id"],"name":r["name"],"program_id":r["program_id"],**d}
                       for r in rows for d in r["deadlines"]],key=lambda d:(d["date"],d["name"],d["label"]))
    return {"revision":state["revision"],"generated_at":stamp(),"profile":state["profile"],
            "universities":rows,"calendar":calendar, "privacy":PRIVACY,
            "workspace":{"saved":state["saved"],"applications":state["applications"],"notes":state["notes"],
                         "research":state.get("research",[])},
            "roadmap":[
                {"phase":"Set your direction","complete":bool(profile.degree and profile.discipline and profile.intake)},
                {"phase":"Shortlist and research","complete":bool(rows)},
                {"phase":"Track an application","complete":bool(apps)},
                {"phase":"Check supporting documents","complete":bool(apps and any(r["checklist"] for r in rows)
                      and all(r["checklist"] and all(d["complete"] for d in r["checklist"]) for r in rows
                              if r["status"] != "not_started"))},
            ]}
