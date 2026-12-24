"""Typed, auditable comparisons of reviewed money, date, paper and route facts.
Read evidence by kind and source scope, never a university ID or a benchmark case number.
Facet statuses apply to the named field only. No exchange rates, scholarships or admission are assumed.
"""
from __future__ import annotations
from datetime import date
from decimal import Decimal

def money_amount(value):
    # Whole currency units remain JSON integers; fractional units are precision-preserving strings.
    return int(value) if value==value.to_integral_value() else format(value.normalize(),"f")

def collect(p,checks,evidence):
    by_kind={c["kind"]:c for c in checks}
    def row(kind):
        c=by_kind.get(kind,{})
        return [evidence[i] for i in c.get("evidence_ids",[]) if i in evidence and evidence[i]["status"]=="verified"]
    def traceids(*kinds,context=False):
        return list(dict.fromkeys(i for k in kinds for c in [by_kind.get(k,{})] for i in c.get("evidence_ids",[])+(c.get("context_evidence_ids",[]) if context else [])))
    def field(kind):return by_kind.get(kind,{}).get("status","unknown")
    out={"admission":{"status":"not_determined","evidence_ids":[]},"scholarship_selection":{"status":"not_determined","evidence_ids":traceids("scholarship")}}
    if "ielts_overall_min" in by_kind:
        overall=field("ielts_overall_min");components=field("ielts_component_min")
        scores=p.ielts_components
        failed=sorted({key for r in row("ielts_component_min") for key in (r.get("applies_to") or (["reading","speaking","writing","listening"] if r.get("unit")=="each" else [r.get("unit")])) if key in scores and (scores[key]<=Decimal(str(r["value"])) if r.get("operator")=="gt" else scores[key]<Decimal(str(r["value"])))})
        status="not_met" if "not_met" in (overall,components) else "met_for_published_thresholds" if overall=="met" and (components=="met" or not row("ielts_component_min")) else "unknown"
        out["ielts"]={"status":status,"overall":overall,"components":components,"failing_components":failed,"evidence_ids":traceids("ielts_overall_min","ielts_component_min",context=True)}
    if "alternative_language_route" in by_kind:
        alts=row("alternative_language_route")
        match=next((r for r in alts if r["value"]==p.alternate_language_route),None)
        status=("pending_university_approval" if match.get("requires_institution_approval") and p.institution_approval not in ("approved","declined") else "institution_approved_as_reported" if p.institution_approval=="approved" else "declined_as_reported" if p.institution_approval=="declined" else "published_route") if match else "not_assessed"
        out["alternative_language"]={"status":status,"evidence_ids":traceids("alternative_language_route")}
    if "tuition" in by_kind:
        r=row("tuition")
        t=r[0] if len(r)==1 else None
        budget={"status":"unknown","evidence_ids":traceids("tuition"),"scholarship_deduction":0}
        if t:
            cost=Decimal(str(t["value"]));budget.update(amount=t["value"],currency=t["currency"],period=t["period"],provisional=bool(t.get("is_provisional",t.get("estimated",False))))
            if p.budget and p.budget.currency!=t["currency"]:budget["status"]="currency_not_comparable"
            elif p.budget and t["period"] in ("academic_year","annual","year","per_academic_year","per_year"):
                budget["status"]=("covers_" if p.budget.amount>=cost else "below_")+("provisional" if budget["provisional"] else "stated")+"_tuition"
                budget["gap"]=money_amount(max(Decimal("0"),cost-p.budget.amount))
        out["annual_tuition"]=budget
    if "proof_of_funds" in by_kind:
        rows=row("proof_of_funds"); f=rows[0] if len(rows)==1 else None
        bank={"status":"not_stated_not_waived","role":"bank_evidence_not_tuition","evidence_ids":traceids("proof_of_funds",context=True)}
        if f:
            bank.update(status="not_assessed",amount=f["value"],currency=f["currency"],strength=f.get("strength"),derived=bool(f.get("value_is_derived")),formula=f.get("formula"),required_months=f.get("statement_coverage_months"))
            supplied=p.financial_evidence
            if supplied:
                bank["document_listed"]=supplied.document in (f.get("allowed_documents") or [])
                if not bank["document_listed"]:bank["status"]="document_needs_review"
                elif not supplied.balance:bank["status"]="balance_not_supplied"
                elif supplied.balance.currency!=f["currency"]:bank["status"]="currency_not_comparable"
                else:
                    delta=Decimal(str(f["value"]))-supplied.balance.amount
                    bank["shortfall"]=money_amount(max(Decimal("0"),delta))
                    months=f.get("statement_coverage_months")
                    if months is not None and supplied.months_covered is None:bank["status"]="statement_period_unknown"
                    elif months is not None and supplied.months_covered<months:bank["status"]="balance_met_statement_period_not_met" if delta<=0 else "balance_and_period_below"
                    elif delta>0:bank["status"]="below_recommendation_not_hard_fail" if f.get("strength")=="recommended" else "below_mandatory_amount"
                    else:bank["status"]="meets_recommendation" if f.get("strength")=="recommended" else "meets_listed_period_and_amount" if months is not None else "meets_listed_amount"
            if f.get("backing_evidence_ids"):bank["basis_ids"]=f["backing_evidence_ids"]
            letterrows=[e for e in row("document_required") if e.get("document_code")=="guarantor_letter" or ("guarantor" in str(e.get("value","")).lower() and "letter" in str(e.get("value","")).lower())]
            bank["documents_complete"]="not_assessed"
            if supplied:
                if not bank.get("document_listed"):bank["documents_complete"]="reported_missing"
                elif f.get("statement_coverage_months") is not None and supplied.months_covered is not None and supplied.months_covered<f["statement_coverage_months"]:bank["documents_complete"]="reported_missing"
                elif f.get("statement_coverage_months") is None or supplied.months_covered is not None:bank["documents_complete"]="reported_present"
            if letterrows:
                bank["guarantor_letter_required"]=True
                bank["guarantor_letter_as_reported"]=supplied.guarantor_letter if supplied else None
                bank["evidence_ids"]+= [e["id"] for e in letterrows]
                if supplied and supplied.guarantor_letter is not True:
                    bank["documents_complete"]="reported_missing" if supplied.guarantor_letter is False else "not_assessed"
        out["bank_evidence"]=bank
    if "deadline" in by_kind:
        rows=row("deadline")
        auto={e["event"]:e["value"] for e in rows if e.get("event") and e.get("value") is not None}
        dates={"status":"dates_documented" if rows else "unknown","events":auto,"evidence_ids":traceids("deadline",context=True),"uncertain_events":[evidence[i].get("event") for i in by_kind["deadline"]["context_evidence_ids"]]}
        windows=sorted((v,auto[k[:-6]+"_closes"]) for k,v in auto.items() if k.endswith("_opens") and k[:-6]+"_closes" in auto)
        if p.as_of and windows:
            today=p.as_of.isoformat()
            dates["status"]="in_published_window" if any(s<=today<=z for s,z in windows) else "before_published_windows" if today<windows[0][0] else "after_published_windows" if today>windows[-1][1] else "between_published_windows"
            dates["next_opens"]=next((s for s,z in windows if s>today),None)
            dates["precision"]="date_only; no clock or timezone inferred"
        out["dates"]=dates
    if "csca_subject_required" in by_kind:
        rows=row("csca_subject_required");subjects=sorted(set(e["value"] for e in rows)); papers={e["paper_language"] for e in rows if e.get("paper_language")}
        csca={"status":"paper_list_documented" if rows else "unknown","required_subjects":subjects,"cut_score_known":bool(row("csca_score_min")),"permanent_waiver":False,"official_report_as_reported":p.csca_official_report,"paper_list_status":field("csca_subject_required"),"evidence_ids":traceids("csca_subject_required","csca_score_min",context=True)}
        if papers:csca["published_exam_languages"]=sorted(papers)
        if papers and p.csca_exam_language and p.csca_exam_language not in papers:csca["status"]="reported_exam_language_not_listed"
        final=[r for r in rows if r.get("stage")=="mandatory_at_final_selection"]
        if final:
            alternatives={n.casefold() for r in final for n in r.get("alternate_preliminary_evidence",[]) if n!="other_under_institution_review"}
            if p.application_stage=="preliminary_screening" and any(n.casefold() in alternatives for n in p.official_alternative_exams) and not p.csca_official_report:csca["status"]="alternative_preliminary_review_only"
            due=next((r for r in row("deadline") if r.get("event")=="conditionally_selected_csca_score_submission"),None)
            if due:
                csca["official_report_due"]=due["value"];csca["evidence_ids"].append(due["id"])
                if p.application_stage=="final_selection_after_preselection" and p.as_of and p.as_of>date.fromisoformat(due["value"]) and p.csca_official_report is False:csca["status"]="missing_official_report_after_deadline"
        out["csca"]=csca
    if "scholarship_amount" in by_kind:
        c=by_kind["scholarship_amount"];vals=[evidence[i] for i in c["evidence_ids"]]
        out["scholarship_amount"]={"status":c["status"],"resolved":None if c["status"] in ("conflict","unknown") or len(vals)!=1 else vals[0]["value"],"candidates":[{"amount":v["value"],"currency":v.get("currency"),"period":v.get("period")} for j,v in enumerate(vals) if v["value"] not in {w["value"] for w in vals[:j]}],"evidence_ids":c["evidence_ids"]}
    if "diploma_accepted" in by_kind:out["credential"]={"status":field("diploma_accepted"),"evidence_ids":traceids("diploma_accepted","diploma_required",context=True)}
    return out
