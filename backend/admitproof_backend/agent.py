"""Bounded local research agent. Statements are emitted from reviewed scalars only."""
from __future__ import annotations
from decimal import Decimal
import hashlib,json,uuid
from .catalog import KINDS,MONEY
from .models import SCOPE
from .router import router
from .planner import plan_question
from .answers import synthesize
from .facets import collect
from .tracing import observe

TITLES={
"program_offered":"Program and intake", "ielts_overall_min":"IELTS overall",
"ielts_component_min":"IELTS component minimum", "csca_subject_required":"CSCA subjects", "csca_score_min":"CSCA score cutoff",
"diploma_required":"Previous education required","diploma_accepted":"Recognition of your diploma",
"tuition":"Tuition (not proof of funds)","proof_of_funds":"Bank funds (not tuition)",
"application_fee":"Application fee","document_required":"Application documents",
"deadline":"Application window or deadline","scholarship":"Scholarship information", "scholarship_amount":"Scholarship amount (not guaranteed)", "age_limit":"Age limit","alternative_language_route":"Alternative language routes","graduation_requirement":"Graduation requirement (not entry)","prior_academic_threshold":"Previous academic results"
}
DIMENSIONS={
"language":["ielts_overall_min","ielts_component_min","alternative_language_route"], "entrance":["csca_subject_required","csca_score_min","deadline"],
"education":["diploma_required","diploma_accepted"],"fees":["tuition","application_fee","proof_of_funds"],
"funds":["proof_of_funds","tuition"],"funding":["scholarship","scholarship_amount","ielts_overall_min","ielts_component_min"],
"documents":["document_required","diploma_required","proof_of_funds"],"deadline":["deadline"],
"overview":list(TITLES)
}
QUESTIONS={
"program_offered":"Is this exact English-taught bachelor's program available to international applicants for Fall 2027?",
"ielts_overall_min":"What is the exact IELTS overall cutoff and any alternative proof?",
"ielts_component_min":"Are there minimum IELTS component scores, and for which test type?",
"csca_subject_required":"Which CSCA subjects and test language are required for this intake?",
"csca_score_min":"Does this program publish a minimum CSCA score in each subject?",
"diploma_required":"What level of previous schooling or equivalent qualification is required?",
"diploma_accepted":"Will my specific diploma and completed years of study count as equivalent for this program?",
"tuition":"What is the annual tuition for this program, in its billing currency?",
"proof_of_funds":"What financial evidence is required or recommended, and for which period?",
"application_fee":"What is the application fee for this cycle?",
"document_required":"Which documents and translations are required for my qualification and intake?",
"deadline":"What are the dates and time zone for this applicant route?",
"scholarship_amount":"Which stipend amount applies to this award category and period?", "age_limit":"What age cutoff or exceptions apply to this route?", "alternative_language_route":"Will the university accept my specific alternative evidence?", "graduation_requirement":"Which requirements must be met at graduation rather than admission?", "prior_academic_threshold":"How are my earlier school results and grading scale assessed?",
"scholarship":"Which funding scheme applies, at what amount, and is there a separate competitive review?"
}

def basis(e):
    return {key:e[key] for key in ("value","operator","unit","currency","period","basis","scope_note","qualifiers","modality","award","pathway","group","basis_note","strength","estimated","route","document_required","allowed_documents","language","course_duration_years","minimum_score","judgement","scheme","note","qualifier","value_label","fee_type","estimated","event","stage","formula","value_is_derived","on","is_provisional","paper_language","statement_coverage_months","amount_refers_to","source_id","applies_to","category","specific_kg_vocational_equivalence","alternate_preliminary_evidence") if e.get(key) not in (None,"",[])}

def _signature(e):
    val=e["value"]
    if e["kind"] in MONEY or e["kind"].startswith("ielts_") or e["kind"]=="csca_score_min":
        val=str(Decimal(str(val)).normalize())
    return (str(val).casefold(),e.get("operator") or ("gte" if e["kind"].startswith("ielts_") or e["kind"]=="csca_score_min" else ""),e.get("currency"), e.get("period"))

def _compare(score,threshold,operator):
    return score>threshold if operator in ("gt",">") else score>=threshold

def one_check(p,profile,kind,rows,historical):
    ids=[e["id"] for e in rows]
    def out(status,reason,value=None,question=None):
        return {"kind":kind,"title":TITLES[kind],"status":status,"evidence_ids":ids,
            "context_evidence_ids":[e["id"] for e in historical],"value":value,
            "reason":reason,"next_question":question,}
    if not rows:
        if historical:return out("unknown","The available source only provides context and does not establish this exact requirement for this intake.",None,QUESTIONS[kind])
        return out("unknown","No reviewed source confirms this item for this program and intake.",None,QUESTIONS[kind])
    display=[basis(e) for e in rows]
    if len(display)==1:display=display[0]
    # Text split by term/day/type/currency/scheme is never implicitly additive. Explicit source
    # disagreement in the same canonical field blocks the verdict, with both sources preserved.
    if any(e.get("conflict_group") for e in rows) and any(
        len({_signature(r) for r in rows if r.get("conflict_group")==cg})>1
        for cg in {r.get("conflict_group") for r in rows if r.get("conflict_group")}):
        return out("conflict","Official sources disagree about the same claim; both are shown.",display,QUESTIONS[kind])
    if kind in ("tuition","proof_of_funds","application_fee","ielts_overall_min","ielts_component_min","csca_score_min","program_offered"):
        group={}
        for e in rows:
            # Different subject/fee basis can be separate facts, e.g. deposit principal vs statement period.
            key=(e.get("unit"),e.get("pathway"),e.get("period"),e.get("currency"),e.get("group"))
            group.setdefault(key,set()).add(_signature(e))
        if any(len(v)>1 for v in group.values()):
            return out("conflict","Official sources give incompatible values for the same field.",display,QUESTIONS[kind])
    unclear=any(e.get("blocking_qualifier") for e in rows)
    if unclear:
        return out("unknown","A source condition needs review before applying this rule to the profile.",display,QUESTIONS[kind])
    if p.get("status")!="verified" and kind!="program_offered":
        return out("unknown","Program or intake listing has not been verified; these facts are context, not a decision.",display,QUESTIONS[kind])
    if kind=="program_offered":
        return out("documented" if all(e["value"] is True for e in rows) and p.get("status")=="verified" else "unknown","Published scope recorded; this is not an admission decision.",display)
    if kind in ("ielts_overall_min","ielts_component_min","csca_score_min"):
        checked=[]
        missing=False
        unsupported_op=False
        for e in rows:
            operator=e.get("operator","gte")
            if operator not in ("gt","gte",">",">="):unsupported_op=True;continue
            if e.get("ielts_type")=="academic" and profile.ielts_type!="academic":missing=True;continue
            if kind=="ielts_overall_min": scores=[profile.ielts_overall]
            elif kind=="ielts_component_min":
                keys=e.get("applies_to") or (["reading","speaking","writing","listening"] if e.get("unit")=="each" else [e.get("unit")])
                scores=[profile.ielts_components.get(k) for k in keys]
            else:
                scores=[{k.casefold():v for k,v in profile.csca_scores.items()}.get(str(e.get("unit","")).casefold())]
            for score in scores:
                if score is None:missing=True
                else:checked.append(_compare(score,Decimal(str(e["value"])),operator))
        if unsupported_op:return out("unknown","A cutoff operator cannot be safely applied.",display,QUESTIONS[kind])
        if False in checked:
            return out("not_met","At least one supplied score is below (or fails the strict bound for) this documented route; alternative routes are not ruled out.",display)
        if missing or not checked:
            return out("unknown","The source sets a cutoff, but the required score, component or test type was not provided.",display,QUESTIONS[kind])
        return out("met","The supplied score meets this documented cutoff only, not all requirements for admission.",display)
    if kind=="csca_subject_required":
        requested={str(e["value"]).casefold() for e in rows}
        provided={s.casefold() for s in profile.csca_subjects or []} | {s.casefold() for s in profile.csca_scores}
        if profile.csca_subjects is None and not profile.csca_scores:return out("unknown","Required CSCA subjects are documented, but no applicant subject list was provided.",display,QUESTIONS[kind])
        if requested - provided:return out("not_met","The supplied subject list does not cover every documented subject; subjects taken by the deadline may change the result.",display)
        return out("met","The named subjects are present; this does not establish acceptable scores, language, or final admission.",display)
    if kind=="diploma_accepted":
        if profile.diploma_type and any(str(e["value"]).casefold()==profile.diploma_type.casefold() for e in rows):
            return out("met","The exact diploma type appears in an applicable policy; all other conditions still apply.",display)
        return out("unknown","General secondary-equivalence language or a different credential does not resolve recognition of this particular diploma.",display,QUESTIONS[kind])
    if kind=="diploma_required":
        return out("documented","The general prerequisite is documented; this does not prove equivalence of the applicant's particular diploma.",display,QUESTIONS["diploma_accepted"])
    if kind=="tuition" and profile.budget is not None:
        comparable=[e for e in rows if e.get("currency")==profile.budget.currency and e.get("period") in ("year","annual","academic_year","per_year","per_academic_year")]
        if not comparable:return out("unknown","A like-for-like annual figure in the budget's currency is unavailable; no exchange rate or term multiplier was assumed.",display,QUESTIONS[kind])
        if len({_signature(e) for e in comparable})!=1:return out("unknown","Several fee bases apply; ask which schedule covers this applicant.",display,QUESTIONS[kind])
        cost=Decimal(str(comparable[0]["value"]))
        estimate=any(e.get("modality") in ("estimate","estimated","tentative") or e.get("estimated") for e in comparable)
        if estimate:return out("documented","Indicative tuition only; compare it with your annual tuition budget, but do not treat the estimate as a confirmed price.",display,QUESTIONS[kind])
        enough=profile.budget.amount>=cost
        return out("met" if enough else "not_met","Annual tuition fits the stated budget (other costs excluded)." if enough else "Annual tuition alone exceeds the stated budget.",display)
    if kind=="proof_of_funds":
        return out("documented","Financial evidence is not tuition, not an additional fee and not a charge. Read whether mandatory or recommended.",display)
    if kind=="scholarship":
        return out("documented","These are published scholarship facts only. Meeting a language cutoff does not guarantee funding or selection.",display)
    if kind=="deadline":return out("documented","Use the route and dates stated by the source. No deadline or timezone was inferred.",display)
    if kind=="document_required":return out("documented","These documented items may not be the complete checklist for an individual applicant.",display)
    return out("documented","An applicable published fact was found.",display)

def run(cat,req,question=None):
    programs=cat.programs()
    pids=req.program_ids or [p["id"] for p in programs]
    mapped={p["id"]:p for p in programs}
    if any(i not in mapped for i in pids):raise KeyError("Unknown program id")
    mode="synthetic_fixture" if cat.meta["fixture"]=="true" else "offline_ml_evidence_agent"
    trace={"id":str(uuid.uuid4()),"exported":False,"steps":[]}
    def step(action,outcome,**kwargs):
        trace["steps"].append(dict(action=action,outcome=outcome,**kwargs))
        observe(action,outcome,**kwargs)
    plan=plan_question(req,question,programs,DIMENSIONS)
    pids=plan["program_ids"];intent=plan["primary"];kinds=plan["fields"]
    step("route_question",intent or "clarification_needed",classifier=plan["classifier"],model_posterior=plan["score"])
    step("resolve_programs",plan["selection"],program_count=len(pids))
    public_plan={"program_ids":pids,"intents":plan["intents"],"fields":kinds,"scope":SCOPE,"selection":plan["selection"]}
    base={"catalog_version":cat.meta["catalog_version"],"catalog_sha256":cat.meta["sha256"],"scope":SCOPE,"mode":mode,"intent":intent,"intents":plan["intents"],"plan":public_plan,"trace":trace,"warnings":["This tool checks selected published criteria. Neither admission nor scholarship is guaranteed. Non-tuition costs are not included in the tuition budget.","Source observations are snapshots. Reachability or matching bytes does not establish factual freshness. Every changed or unavailable source requires human review."],"results":[],"evidence":{},"clarification":plan["clarification"]}
    if plan["clarification"]:
        step("request_clarification",plan["clarification"]["code"])
        base["follow_up"]=plan["clarification"]["message"]
        base["answer"]={"summary":base["follow_up"],"statements":[]}
        return base
    step("plan","scoped_source_lookup",fields=kinds,program_count=len(pids))
    for pid in pids:
        p=mapped[pid];checks=[]
        for kind in kinds:
            rows=cat.rows(pid,kind,req.cycle)
            step("retrieve_official","found" if rows else "not_found",program_id=pid,kind=kind,evidence_count=len(rows))
            historical=[e for e in cat.rows(pid,kind) if e["id"] not in {r["id"] for r in rows}]
            if not rows:
                related={"diploma_accepted":"diploma_required","csca_score_min":"csca_subject_required","ielts_component_min":"ielts_overall_min"}.get(kind)
                if related:historical+=cat.rows(pid,related,req.cycle)
            if not rows or historical:
                step("check_context","context_found" if historical else "no_evidence",program_id=pid,kind=kind,evidence_count=len(historical))
            decision=one_check(p,req.profile,kind,rows,historical)
            step("verify_scope",decision["status"],program_id=pid,kind=kind,evidence_count=len(rows))
            if decision["status"] in ("conflict","unknown"):
                step("prepare_clarification",decision["status"],program_id=pid,kind=kind)
            for e in rows+historical:
                base["evidence"][e["id"]]=e
                for eid in e.get("backing_evidence_ids",[]):
                    extra=cat.evidence(eid)
                    if extra and extra["program_id"]==pid:base["evidence"][eid]=extra
            checks.append(decision)
        counts={s:sum(c["status"]==s for c in checks) for s in ("met","not_met","documented","unknown","conflict")}
        cov={"checked":len(checks),"supported":counts["met"]+counts["not_met"]+counts["documented"],**counts}
        base["results"].append({"program":p,"checks":checks,"coverage":cov,"facets":collect(req.profile,checks,base["evidence"]),"source_issues":[i for i in json.loads(cat.meta["issues"]) if pid in i["program_ids"]]})
    step("ground_facts","checked",used_sources=len(base["evidence"]))
    base["answer"]=synthesize(base["results"],base["evidence"])
    step("answer","cited_checked_fields",used_sources=len(base["evidence"]))
    return base
