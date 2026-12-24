"""Bounded, auditable entity + domain planning. No free-text instructions change evidence or profile."""
from __future__ import annotations
import re
from decimal import Decimal
from .router import router

# Explicit catalog aliases; similar but different universities deliberately not conflated.
ALIASES={
"ujs-cst":("jiangsu university","jiangsu","ujs","jsu","цзянсу","джиангсу","江苏大学"),
"nwpu-cst":("northwestern polytechnical university","northwestern polytechnical","nwpu","npu","северо западный политехнический","西北工业大学"),
"jnu-cst":("jinan university","暨南大学","jnu","цзинань","цзинан"),
"buaa-cst":("beihang university","beihang","buaa","бэйхан","бейхан","пекинский университет авиации и космонавтики","北京航空航天大学"),
"sjtu-gc-cst":("shanghai jiao tong university","shanghai jiaotong university","shanghai jiao tong","shanghai jiaotong","sjtu","шанхайский университет цзяотун","цзяотун","上海交通大学"),
}
DOMAINS={
"language":r"\b(?:ielts|toefl|duolingo|english proficiency|english language|language test|academic english|overall band|section bands?|language requirements?|medium of instruction|moi|английск\w*|айелтс)\b",
"entrance":r"\b(?:csca|entrance exams?|math(?:ematics)?|physics|chemistry|sat|act|вступительн\w*|математик\w*|физик\w*)\b",
"education":r"\b(?:diplomas?|vocational|credential\w*|equivalen\w*|school qualification|high school certificate|secondary education|education certificate|college diploma|диплом\w*|аттестат\w*|колледж\w*)\b",
"fees":r"\b(?:tuition|annual cost|cost of studying|course fees?|application fees?|study fees?|yearly fees?|budget|tuition price|стои\w* обучени\w*|плат\w* за обучени\w*|бюджет\w*)\b",
"funds":r"\b(?:bank(?:ing)?|deposit\w*|proof of funds|financial evidence|financial guarantee|financial proof|bank statements?|savings|guarantor|sponsor statements?|депозит\w*|банковск\w*|выписк\w*|подтверждени\w* средств)\b",
"funding":r"\b(?:scholarship\w*|grant\w*|stipend\w*|financial aid|tuition waiver|accommodation subsidy|funding|грант\w*|стипенди\w*|финансировани\w*)\b",
"documents":r"\b(?:documents?|paperwork|checklist|notari\w*|transcripts?|translations?|passport|medical certificate|документ\w*|перевод\w*|справк\w*)\b",
"deadline":r"\b(?:deadlines?|closing date|application dates?|application window|submit by|when.*apply|when.*submit|close[sd]?|closes|open[sd]?|intake dates?|дедлайн\w*|срок\w* подачи|до какого числа|когда пода\w*)\b",
}
OVERVIEW=r"\b(?:compare|shortlist|all requirements|overall requirements|overview|eligible|eligibility|qualify|fit my profile|match my profile|which universit(?:y|ies)|сравн\w*|подход\w*|все требовани\w*|шанс\w*)\b"
UNSUPPORTED=r"(?<!\w)(?:tsinghua|peking university|zhejiang university|fudan|harvard|stanford|mit|university of jinan|university of jiangsu|beijing university|shanghai university|qinghua|цинхуа|пэкинский университет|фудань|гарвард|清华大学|北京大学|浙江大学)(?!\w)"
# Conservative institutional-looking phrases that weren't resolved. Do not mistake generic questions for school names.
UNKNOWN_UNI=r"\b(?:at|for|in|about|and|with|vs\.?|versus|compare|between)\s+([A-Za-z][A-Za-z.-]*(?:\s+[A-Za-z][A-Za-z.-]*){0,3})\s+university\b"
def norm(s):
    return re.sub(r"[-‐‑–—]+"," ",s.casefold().replace("ё","е"))
def mentions(q,aliases):
    use=norm(q)
    return any(re.search(r"(?<!\w)"+re.escape(norm(alias))+r"(?!\w)",use) for alias in aliases)
def issue(code,message,fields=None,programs=None):
    result={"code":code,"message":message}
    if fields:result["fields"]=fields
    if programs:result["program_ids"]=programs
    return result

def explicit_profile_fields(q,profile):
    """Only recognizable affirmative/hypothetical profile phrases; never parse a source cutoff as the user's score.
    Values stay local; clarification identifies field names, never raw user text.
    """
    s=norm(q);pairs=[]
    # e.g. my IELTS is 6.5, I have IELTS 6, with IELTS 7. Score questions are hypothetical.
    ielts=r"\b(?:my\s+ielts(?:\s+(?:overall|score|band))?\s*(?:is|of|:|=)?|i\s+(?:have|got|scored)\s+(?:an?\s+)?ielts(?:\s+overall)?|(?:with|if\s+i\s+have)\s+ielts(?:\s+(?:score|overall))?|мой\s+ielts|у\s+меня\s+ielts|с\s+ielts)\s*(\d(?:[.,]\d)?)\b"
    bands=[Decimal(m.replace(",",".")) for m in re.findall(ielts,s)]
    # An explicitly labeled profile value is always meaningful. Don't pull bare numbers from source questions.
    if not bands:
        bands=[Decimal(m.replace(",",".")) for m in re.findall(r"\bielts\s+overall\s*(?:is|:|=|of)?\s*(\d(?:[.,]\d)?)\b",s)]
    if bands:pairs.append(("ielts_overall",profile.ielts_overall,bands))
    types=re.findall(r"\b(?:my\s+ielts(?:\s+test)?\s*(?:is|:)?\s*|i\s+(?:have|took)\s+(?:ielts\s+)?)(academic|general(?:\s+training)?)\b",s)
    if types:pairs.append(("ielts_type",profile.ielts_type,["academic" if x=="academic" else "general" for x in types]))
    # A specific signed annual tuition budget, NOT a generic bank deposit quoted in the question.
    ccy={"$":"USD","usd":"USD","dollars":"USD","¥":"CNY","cny":"CNY","rmb":"CNY","yuan":"CNY","юаней":"CNY","eur":"EUR","€":"EUR"}
    money=r"(?:\bmy\s+(?:annual\s+)?(?:tuition\s+)?budget\s*(?:is|of|=|:)?|\b(?:i\s+have|i\s+can\s+spend)\s+(?:a\s+)?(?:tuition\s+)?budget\s*(?:of|is|:)?|\b(?:мой\s+)?бюджет\s*(?:на\s+обучение\s*)?(?:это|:|=)?)\s*(?:(usd|cny|rmb|eur|\$|¥|€)\s*)?(\d[\d,]*(?:\.\d{1,2})?)\s*(usd|cny|rmb|eur|yuan|dollars|юаней|\$|¥|€)?"
    for left,amount,right in re.findall(money,s):
        c=ccy.get(left or right)
        if c:
            if left and right and ccy.get(left)!=ccy.get(right):return issue("question_profile_conflict","The question gives more than one currency for the same budget. Please confirm the annual tuition budget in the profile.",["budget"])
            pairs.append(("budget",(profile.budget.amount,profile.budget.currency) if profile.budget else None,[(Decimal(amount.replace(",","")),c)]))
    # Explicitly stated CSCA paper lists (mathematics/physics and nothing else). Mere queries about requirements aren't treated as a profile.
    paper=r"\b(?:i\s+(?:only\s+)?(?:took|have|completed|passed)\s+(?:only\s+)?csca(?:\s+(?:in|papers?|subjects?))?|my\s+csca\s+(?:papers?|subjects?)\s*(?:are|:)?|у\s+меня\s+csca)\s+((?:(?:math(?:ematics)?|physics|chemistry|математика|физика|химия)(?:(?:[,/+]|\s+and|\s+и)\s*)?){1,4})(?:\s+only)?"
    subj={"math":"mathematics","mathematics":"mathematics","physics":"physics","chemistry":"chemistry","математика":"mathematics","физика":"physics","химия":"chemistry"}
    for raw in re.findall(paper,s):
        names={subj[m] for m in re.findall(r"math(?:ematics)?|physics|chemistry|математика|физика|химия",raw)}
        if names:
            known={subj.get(x.casefold(),x.casefold()) for x in profile.csca_subjects or []} | {subj.get(x.casefold(),x.casefold()) for x in profile.csca_scores}
            actual=known if profile.csca_subjects is not None or profile.csca_scores else None
            # Without 'only', stated papers may be a subset; don't reject a richer structured form.
            if actual is None:pairs.append(("csca_subjects",None,[names]))
            elif not names<=actual or re.search(r"\bonly\b",s) and names!=actual:pairs.append(("csca_subjects",actual,[names]))
    # Diploma categories are intentionally narrow; never infer a Kyrgyz credential's equivalence.
    edu=r"\b(?:my\s+(?:diploma|credential|qualification)\s*(?:is|:|=)?|i\s+(?:have|hold|received)\s+(?:a\s+|an\s+)?|у\s+меня\s+диплом\s+)\s*(?:a\s+|an\s+)?(vocational(?: college)? diploma|technical college diploma|high school diploma|upper secondary school leaving diploma|диплом колледжа|аттестат)\b"
    edumap={"vocational diploma":"vocational","vocational college diploma":"vocational","technical college diploma":"vocational","диплом колледжа":"vocational","high school diploma":"secondary","upper secondary school leaving diploma":"secondary","аттестат":"secondary"}
    claims=[edumap[x] for x in re.findall(edu,s)]
    if claims:
        dt=(profile.diploma_type or "").casefold()
        category="vocational" if any(w in dt for w in ("vocational","technical","college")) else "secondary" if any(w in dt for w in ("secondary","high_school","school_leaving")) else "unspecified" if dt else None
        pairs.append(("diploma_type",category,claims))
    conflict=[];missing=[]
    for field,actual,claimed in pairs:
        if any(claim!=claimed[0] for claim in claimed[1:]) or actual is not None and any(claim!=actual for claim in claimed):
            if field not in conflict:conflict.append(field)
        elif actual is None and field not in missing:missing.append(field)
    if conflict:return issue("question_profile_conflict","The question and the structured profile give different information. Confirm or update these fields; the comparison has not been released.",conflict)
    if missing:return issue("confirm_profile_details","The question mentions additional profile details. Enter these in the structured profile so the evidence comparison uses confirmed values.",missing)
    return None

def plan_question(req,q,programs,dimensions):
    pids=req.program_ids or [p["id"] for p in programs];available={p["id"] for p in programs}
    selection="selected" if req.program_ids else "catalog"
    intents=["overview"];primary="overview";score=None;clarification=None
    if q is not None:
        normalized=norm(q)
        named=[p["id"] for p in programs if mentions(q,(*ALIASES.get(p["id"],()),p["university"],p["id"]))]
        # Ignore known names when testing unfamiliar institution phrases.
        rest=normalized
        for p in programs:
            for alias in sorted((*ALIASES.get(p["id"],()),p["university"],p["id"]),key=len,reverse=True):
                rest=re.sub(r"(?<!\w)"+re.escape(norm(alias))+r"(?!\w)"," ",rest)
        generic=("which","this","that","a","the","each","these","those","any","another","an","all","other","my","your")
        def unfamiliar(name):
            return not any(word in name.split() for word in generic) and not any(re.search(pat,name) for pat in DOMAINS.values()) and len(name.split())<=4
        # Known nonsupported schools also catch similar near-name errors.
        out_scope=bool(re.search(UNSUPPORTED,normalized)) or any(unfamiliar(m.lower()) for m in re.findall(UNKNOWN_UNI,rest,re.I))
        scrub=q
        for p in programs:
            for alias in sorted((*ALIASES.get(p["id"],()),p["university"],p["id"]),key=len,reverse=True):
                scrub=re.sub(r"(?<!\w)"+re.escape(alias)+r"(?!\w)"," ",scrub,flags=re.I)
        # Capitalized explicit school names at question start or not preceded by a preposition.
        proper=re.findall(r"\b((?:[A-Z][a-zA-Z.-]+\s+){1,4})[Uu]niversity\b",scrub)
        out_scope=out_scope or any(unfamiliar(m.strip().lower()) and m.strip().lower() not in ("what","which","compare","does","is") for m in proper)
        if re.search(r"\b(?:202[0-68-9]|203[0-9])\s+(?:intake|admission|entry|academic year)\b|\b(?:intake|admission|entry|fall|autumn|spring)\s+(?:in\s+)?(?:202[0-68-9]|203[0-9])\b|\bspring\s+2027\b",normalized):
            clarification=issue("unsupported_intake","Only Fall 2027 admissions for the fixed five programs are reviewed. Please confirm that intake.")
        elif out_scope:
            clarification=issue("unsupported_university","One or more institutions in the question are outside the five reviewed programs. Choose a reviewed program; no guess was made.",programs=pids)
        elif named:
            if req.program_ids and not set(named)<=set(req.program_ids):
                clarification=issue("university_selection_conflict","The university named in the question is outside your selected programs. Confirm which programs to compare.",programs=named)
            else:
                pids=named;selection="named"
        if not clarification and not named and len(pids)>1 and re.search(r"\b(?:this university|that university|this school|that school|этот вуз|этот университет)\b",normalized):
            clarification=issue("ambiguous_university","Which reviewed university do you mean? Select one or name it in the question.",programs=pids)
        if not clarification:clarification=explicit_profile_fields(q,req.profile)
        found=[name for name,rx in DOMAINS.items() if re.search(rx,normalized)]
        # 'Tuition waiver' is not by itself a tuition price question, but 'bank balance vs tuition' IS multi-intent.
        if "fees" in found and "funding" in found and not re.search(DOMAINS["fees"],re.sub(r"tuition waiver","",normalized)):found.remove("fees")
        predicted,score=router().predict(q)
        if found:
            intents=found;primary=predicted if predicted in found else found[0]
        elif re.search(OVERVIEW,normalized) or (named and not predicted):
            intents=["overview"];primary="overview"
        elif predicted:
            intents=[predicted];primary=predicted
        else:
            intents=[];primary=None
            if not clarification:clarification=issue("unclear_intent","Are you asking about language, CSCA, diploma, fees, bank evidence, scholarships, documents or dates?")
        # Comparative wording alone is not a separate domain; combine all explicitly requested topics.
    fields=list(dict.fromkeys(kind for t in intents for kind in dimensions[t])) if intents else []
    # Required document information is retrieved for funds assertions; no complete-document claim from balance alone.
    if "proof_of_funds" in fields and "document_required" not in fields:fields.append("document_required")
    return {"primary":primary,"score":score,"intents":intents,"program_ids":pids,"selection":selection,"fields":fields,"clarification":clarification,"classifier":"local_nb_plus_reviewed_entity_and_domain_rules" if q is not None else "structured_form"}
