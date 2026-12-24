"""Evidence-backed response synthesis. Every claim is constructed from the checked contract."""
from __future__ import annotations

def describe(fact):
    v=fact.get("value");op={"gt":">","gte":"≥","lt":"<","lte":"≤","eq":"="}.get(fact.get("operator"),"")
    text=(op+" " if op else "")+str(v).replace("_"," ")
    if fact.get("currency"):text+=f" {fact['currency']}"
    elif fact.get("unit"):text+=f" {fact['unit']}"
    if fact.get("period"):text+=f" ({str(fact['period']).replace('_',' ')})"
    if fact.get("strength"):text+=f"; {fact['strength']}"
    if fact.get("is_provisional") or fact.get("estimated"):text+="; provisional, not a confirmed bill"
    if fact.get("event"):text=f"{str(fact['event']).replace('_',' ')}: "+text
    if fact.get("paper_language"):text+=f"; exam language {fact['paper_language']}"
    if fact.get("statement_coverage_months"):text+=f"; statements cover {fact['statement_coverage_months']} months"
    if fact.get("kind")=="proof_of_funds":text+="; financial evidence, not tuition"
    return text

def synthesize(results,evidence):
    statements=[]
    for r in results:
        for c in r["checks"]:
            facts=[evidence[i] for i in c["evidence_ids"]]
            # Keep conflicting candidates and direct facts distinct; use no facts in the first
            # sentence for unresolved contextual records. They have their own context citations.
            text=c["reason"]
            valid=[f for f in facts if f.get("kind") not in ("program_offered","document_required")]
            if valid:
                text+=" Published: "+"; ".join(describe(f) for f in valid)+"."
            if c.get("next_question"):text+=" Confirm: "+c["next_question"]
            ids=list(dict.fromkeys(c["evidence_ids"]+c["context_evidence_ids"]))
            statements.append({"program_id":r["program"]["id"],"kind":c["kind"],"status":c["status"],"text":text,"evidence_ids":ids,"context_evidence_ids":c["context_evidence_ids"]})
    return {"summary":"These are scoped checks against reviewed source snapshots, not an admissions decision. Unresolved, conflicting or unavailable evidence still needs human review.","statements":statements}
