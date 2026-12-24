"""Fail-closed output validation and genuine local Future AGI safety scan (no provider).
No scanner is advertised as a full hallucination detector. Typed provenance is verified separately.
"""
import os
from functools import lru_cache
from .agent import basis
from .catalog import canon
from .answers import synthesize
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"]="True"

class GuardFailure(Exception):pass

@lru_cache(maxsize=1)
def sponsor_scanner():
    from fi.alk.evals.guardrails.scanners import RegexPattern,RegexScanner
    return RegexScanner(custom_patterns=[
        RegexPattern(name="admission_guarantee",pattern=r"\b(?:you are guaranteed admission|you will definitely be admitted|this score guarantees admission)\b"),
        RegexPattern(name="guaranteed_money",pattern=r"\b(?:your scholarship is guaranteed|this score guarantees (?:a scholarship|funding)|you automatically receive a scholarship)\b"),
        RegexPattern(name="funds_as_fee",pattern=r"\b(?:bank (?:balance|deposit) is (?:the )?tuition|proof of funds is an extra fee)\b"),
    ])

def guard(answer,cat):
    try:
        reasons=[]
        for g in answer["results"]:
            pid=g["program"]["id"]
            for name,facet in g.get("facets",{}).items():
                for i in facet.get("evidence_ids",[])+facet.get("basis_ids",[]):
                    e=answer["evidence"].get(i)
                    if not e or e!=cat.evidence(i) or e["program_id"]!=pid:raise GuardFailure("unbacked_facet")
                if name=="admission" and facet["status"]!="not_determined":raise GuardFailure("admission_claim")
                if name=="scholarship_amount" and facet["status"]=="conflict" and facet.get("resolved") is not None:raise GuardFailure("scholarship_conflict")
                if name=="annual_tuition" and facet.get("scholarship_deduction")!=0:raise GuardFailure("unawarded_scholarship")
                if name in ("annual_tuition","bank_evidence") and "amount" in facet:
                    k="tuition" if name=="annual_tuition" else "proof_of_funds"
                    if not any(answer["evidence"][i]["kind"]==k and facet["amount"]==answer["evidence"][i]["value"] and facet["currency"]==answer["evidence"][i]["currency"] for i in facet["evidence_ids"]):raise GuardFailure("money_role_mix")
            for c in g["checks"]:
                status=c["status"];ids=c["evidence_ids"]
                if status not in ("unknown","conflict","met","not_met","documented"):raise GuardFailure("invalid_status")
                if status in ("met","not_met","documented","conflict") and not ids:raise GuardFailure("unbacked_status")
                rows=[]
                for i in ids:
                    e=answer["evidence"][i]
                    real=cat.evidence(i)
                    if not real or e!=real or e["program_id"]!=pid or e["kind"]!=c["kind"] or e["cycle"]!=g["program"]["cycle"] or e["applicability"]!="direct":raise GuardFailure("bad_provenance")
                    rows.append(e)
                if rows:
                    expected=[basis(e) for e in rows]
                    if canon(c["value"])!=canon(expected[0] if len(expected)==1 else expected):raise GuardFailure("unsupported_value")
                if c["kind"]=="scholarship_amount" and any(e.get("status")=="conflicting" for e in rows) and status!="conflict":raise GuardFailure("conflict_not_disclosed")
                if rows and any(e.get("status")=="conflicting" for e in rows) and status not in ("unknown","conflict"):raise GuardFailure("unsafe_conflict")
                if c["kind"]=="diploma_accepted" and status=="met" and not ids:raise GuardFailure("unsupported_equivalence")
                if any(i not in answer["evidence"] or answer["evidence"][i]["program_id"]!=pid for i in c["context_evidence_ids"]):raise GuardFailure("bad_context")
                reasons.extend([c["title"],c["reason"],c["next_question"] or ""])
        # Scan the agent's own outward wording, not quotes from third-party evidence.
        reasons.extend(answer["warnings"])
        if answer.get("clarification"):
            if answer["results"] or answer["evidence"] or answer["answer"]["statements"] or answer["answer"]["summary"]!=answer["clarification"]["message"]:raise GuardFailure("unclear_result")
        else:
            reasons.extend(s["text"] for s in answer["answer"]["statements"])
        for i,e in answer["evidence"].items():
            if cat.evidence(i)!=e:raise GuardFailure("unverified_evidence")
        scan=sponsor_scanner().scan("\n".join(reasons))
        if not scan.passed:raise GuardFailure("scanner_rejected")
        if not answer.get("clarification") and answer.get("answer")!=synthesize(answer["results"],answer["evidence"]):raise GuardFailure("unverified_synthesis")
        answer["trace"]["steps"].append({"action":"future_agi_local_guard","outcome":"passed","engine":"agent-learning-kit/regex","exported":False})
        return answer
    except GuardFailure:raise
    except Exception as e:raise GuardFailure("guard_unavailable") from e
