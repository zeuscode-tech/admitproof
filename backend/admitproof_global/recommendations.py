"""Grounded discovery preference matching plus authoritative v2 verification on reviewed routes only."""
from __future__ import annotations
import os
from decimal import Decimal
from pathlib import Path
from collections import defaultdict
from pydantic import Field,field_validator
from .catalog import id_valid,ROOT
from .profile import ApplicantProfile,Strict,legacy_profile
from admitproof_backend.models import Compare
from admitproof_backend.catalog import Catalog as LegacyCatalog
from admitproof_backend.tracing import execute
from admitproof_backend.quality import GuardFailure

class RecommendRequest(Strict):
    profile:ApplicantProfile=Field(default_factory=ApplicantProfile)
    university_ids:list[str]|None=Field(default=None,max_length=100)
    limit:int=Field(default=24,ge=1,le=50)
    @field_validator("university_ids")
    @classmethod
    def ids(cls,v):
        if v is not None and (len(v)!=len(set(v)) or any(not id_valid(i) for i in v)):raise ValueError("Expected unique university identifiers")
        return v

class CompareRequest(Strict):
    profile:ApplicantProfile=Field(default_factory=ApplicantProfile)
    university_ids:list[str]=Field(min_length=2,max_length=5)
    @field_validator("university_ids")
    @classmethod
    def ids(cls,v):
        if len(v)!=len(set(v)) or any(not id_valid(i) for i in v):raise ValueError("Expected unique university identifiers")
        return v

def compatible(p,profile):
    return ((profile.degree is None or p["degree"]==profile.degree)
            and (profile.discipline is None or p["discipline"]==profile.discipline)
            and (profile.intake is None or p["intake"] is None or p["intake"]==profile.intake))

def preference(u,programs,profile):
    match={"matched":[],"unknown":[],"unmet":[]};reasons=[]
    scoped=[p for p in programs if compatible(p,profile)]
    def add(status,field,why,refs=()):
        match[status].append(field);reasons.append({"field":field,"status":status,"message":why,"evidence_ids":list(refs)})
    if profile.target_countries:
        same=u["country_code"] in profile.target_countries
        add("matched" if same else "unmet","target_country","Institution is located in a preferred country." if same else "Institution is outside the selected target countries.")
    # A documented different program is not proof this institution lacks the requested one.
    for field in ("degree","discipline","intake"):
        val=getattr(profile,field)
        if val is None:continue
        if scoped and any(getattr(profile,field)==pr.get(field) for pr in scoped):
            r=next(pr for pr in scoped if getattr(profile,field)==pr.get(field))
            wording=f"A documented program has the requested {field}. "
            if profile.intake and r["intake"] is None:
                wording+="Its requested intake remains unconfirmed; no complete route match was established."
            elif r.get("verification_status")=="partially_researched":
                wording+="This is partially researched context, not a verified admission route."
            else:
                wording+="Only the named program and published scope were reviewed."
            add("matched",field,wording,r["evidence_ids"][:1])
        else:
            add("unknown",field,"No reviewed program in the requested full scope; a program may exist but is not established here.")
    if profile.budget:
        money=[p["tuition"] for p in scoped if p.get("tuition") is not None and p.get("verification_status")=="verified" and (profile.intake is None or p["intake"]==profile.intake)]
        if not money:add("unknown","annual_tuition_budget","Annual tuition for a matching reviewed program is unavailable.")
        else:
            options=[m for m in money if m["currency"]==profile.budget.currency and m["period"]=="academic_year"]
            if not options:add("unknown","annual_tuition_budget","No matching annual tuition in the same currency; no exchange rate was assumed.")
            elif any(m["provisional"] for m in options):add("unknown","annual_tuition_budget","Published tuition is provisional. Confirm the amount before relying on affordability.",[i for m in options for i in m["evidence_ids"]])
            else:
                affordable=[m for m in options if Decimal(str(m["value"]))<=profile.budget.amount]
                add("matched" if affordable else "unmet","annual_tuition_budget","Known tuition alone is within the stated annual tuition budget." if affordable else "Known annual tuition exceeds the stated tuition budget.",[i for m in options for i in m["evidence_ids"]])
    if profile.scholarship_preference in ("preferred","required"):
        opportunities=[e for p in scoped for e in p["scholarships"] if e["kind"]=="scholarship" and e["status"]=="verified"]
        if opportunities and profile.scholarship_preference=="preferred":
            add("matched","scholarship_opportunity","A published competitive opportunity is documented; selection and amount are not guaranteed.",[i for e in opportunities for i in e["evidence_ids"]])
        else:
            add("unknown","scholarship_opportunity","Required guaranteed funding is not established. No potential award has been deducted from tuition." if opportunities else "No verified funding opportunity for this exact program is established; this is not a waiver or rejection.",[i for e in opportunities for i in e["evidence_ids"]])
    return match,reasons,scoped

def legacy_results(scoped_ids,profile):
    if not scoped_ids:return {},None,None
    if not (profile.degree in (None,"bachelor") and profile.discipline in (None,"computer_science") and profile.intake in (None,"2027-autumn")):
        return {},None,None
    path=os.getenv("ADMITPROOF_CATALOG",str(ROOT/"data/catalog.sqlite3"))
    try:
        with LegacyCatalog(path) as cat:
            ans=execute(cat,Compare(profile=legacy_profile(profile),program_ids=sorted(scoped_ids),cycle=2027))
    except (OSError,ValueError,GuardFailure,KeyError) as e:
        return {},None,"The reviewed verification engine is unavailable; no unchecked result was released."
    except Exception as e:
        # Do not let profile/context or exception details appear in a response. All field decisions remain unknown.
        return {},None,"The reviewed verification engine is unavailable; no unchecked result was released."
    result={}
    for p in ans["results"]:
        pid=p["program"]["id"];evidence={i:e for i,e in ans["evidence"].items() if e["program_id"]==pid}
        result[pid]={"program":p["program"],"checks":p["checks"],"coverage":p["coverage"],"facets":p["facets"],"source_issues":p["source_issues"],"evidence":evidence}
    return result,ans["trace"],None

def eligibility(programs,checks):
    """A requirement status is scoped to the actual reviewed route; never an admission verdict."""
    info={"confirmed":[],"unmet":[],"unknown":[]};required=("ielts_overall_min","ielts_component_min","csca_subject_required","csca_score_min","diploma_accepted","prior_academic_threshold","age_limit")
    if not programs:
        info["unknown"].append({"kind":"program_requirements","reason":"No reviewed program for this requested scope.","evidence_ids":[]})
        return "insufficient_evidence",info
    for p in programs:
        block=checks.get(p["id"])
        if not block:
            info["unknown"].append({"program_id":p["id"],"kind":"profile_verification","reason":"Verification unavailable or scope incomplete.","evidence_ids":[]});continue
        for c in block["checks"]:
            if c["kind"] not in required:continue
            row={"program_id":p["id"],"kind":c["kind"],"reason":c["reason"],"evidence_ids":c["evidence_ids"],"context_evidence_ids":c.get("context_evidence_ids",[])}
            info["confirmed" if c["status"]=="met" else "unmet" if c["status"]=="not_met" else "unknown"].append(row)
    # We cannot assert a school-wide rejection due to an unmet criterion; only current reviewed routes.
    if info["unmet"]:return "unmet_requirements",info
    if info["confirmed"] and not info["unknown"]:return "confirmed_criteria",info
    return "insufficient_evidence",info

def match_catalog(cat,p,ids=None,limit=24,*,comparison=False):
    all_u=cat.all_universities();mapped={u["id"]:u for u in all_u}
    if ids is not None:
        if any(i not in mapped for i in ids):raise KeyError("Unknown university identifier")
        universities=[mapped[i] for i in ids]
    else:universities=all_u
    programs=defaultdict(list)
    for pr in cat.all_programs():
        if pr.get("university_id"):programs[pr["university_id"]].append(pr)
    candidates=[]
    for u in universities:
        known=programs[u["id"]];matches,reasons,scoped=preference(u,known,p)
        candidates.append((u,known,matches,reasons,scoped))
    if not comparison:
        # Preference matches first, then a stable index ordinal; ranking is not an admissions score.
        # An explicit target-country preference governs ordering; no hidden hard exclusions.
        candidates.sort(key=lambda x:("target_country" in x[2]["unmet"],len(x[2]["unmet"]),-len(x[2]["matched"]),len(x[2]["unknown"]),x[0]["rank"],x[0]["id"]))
    chosen=candidates if comparison else candidates[:limit]
    wanted={program["id"] for row in chosen for program in row[4] if program.get("verification_status")=="verified"}
    verified,trace,warning=legacy_results(wanted,p)
    out=[]
    for u,known,matches,reasons,scoped in chosen:
        checks={x["id"]:verified[x["id"]] for x in scoped if x["id"] in verified}
        status,details=eligibility(scoped,checks)
        missing=sorted(set(matches["unknown"])|{c["kind"] for c in details["unknown"]})
        out.append({"university":u,"programs":known,"scoped_program_ids":[x["id"] for x in scoped],"preference_match":matches,"eligibility":status,"eligibility_details":details,"discretionary_admission":"not_determined",
                    "reasons":reasons,"missing_fields":missing,"legacy_checks":next(iter(checks.values()),None) if len(checks)<=1 else {"programs":list(checks.values())},
                    "admission_probability":None,"index_only":not bool(known),"scope_note":"Only reviewed criteria within the requested program/intake scope were compared. Unknown is not a rejection."})
    return {"results":out,"total":len(candidates),"returned":len(out),"profile_scope_note":"Preference ordering is not an admission prediction. Research-output ranking is a stable discovery index, not teaching quality. No potential scholarship is deducted, no cross-currency estimate is assumed, and indexed records remain evidence-unknown.",
            "verification_trace":trace,"warnings":[warning] if warning else []}
