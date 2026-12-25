"""Conservative English candidate extraction; fixed patterns, no instructions/HTML execution.
A literal match is an observation, not an admissions rule. Quotation budget: 25 words/page.
"""
from __future__ import annotations
import hashlib
from html.parser import HTMLParser
import re
import unicodedata
from urllib.parse import urlsplit
from .transport import same_origin_admission_link, MAX_BYTES, Refused

TOPICS={
 'language':r'ielts|toefl|language|proficiency|english|английск',
 'tuition':r'tuition|course fees?|annual fees?|budget|стоимость обуч|плата за обуч|бюджет',
 'application_fee':r'application fees?|processing fees?|registration fees?|заявочн',
 'living_costs':r'living costs?|living expenses?|accommodation|проживани',
 'proof_of_funds':r'proof of funds|bank statement|financial evidence|guarantor|bank balance|выписк|наличие средств',
 'scholarship':r'scholarship|bursar|financial aid|fellowship|stipend|грант|стипенди',
 'deadline':r'deadline|closing date|when.*apply|apply by|дедлайн|срок подачи',
 'documents':r'document|transcript|recommendation|references|checklist|\bcv\b|résumé|\b(?:my|a|the) resume\b|\bessays?\b|written work|writing samples?|personal statement|statement of purpose|документ|резюме|эссе',
 'education':r'previous education|undergraduate degree|bachelor.s degree|credentials?|diploma|qualification|диплом|аттестат',
 'entrance':r'\b(?:sat|csca|gre|gmat|act)\b|entrance|вступительн',
 'program':r'program|course|admission|eligib|entry requirement|master.s|doctor|phd|apply|profile|требован|поступ|бакалавр|магистр',
}
FOLLOWUPS={
 'language':'Which English test, version and overall/component scores apply to this exact intake?',
 'tuition':'What is annual tuition for this applicant category, and in which original currency?',
 'application_fee':'Is a separate application fee charged for this route, and in which currency?',
 'living_costs':'Does the university publish a monthly living-cost estimate for this campus and year?',
 'proof_of_funds':'Which financial evidence, currency, statement period and guarantor documents are accepted?',
 'scholarship':'Is this award competitive, what route and deadline apply, and is a separate application required?',
 'deadline':'Which application deadline, time zone, intake and applicant category apply?',
 'documents':'Which documents and translations are required for this specific route?',
 'education':'Will this credential and its grading scale be recognized for this program?',
 'entrance':'Which examinations, subjects and official score reports apply to this intake?',
 'program':'Which exact program, degree, intake and applicant route should be checked?',
}
LEGACY_INTENT={'language':'language','tuition':'fees','application_fee':'fees','living_costs':None,'proof_of_funds':'funds','scholarship':'funding','deadline':'deadline','documents':'documents','education':'education','entrance':'entrance','program':'overview'}
LEGACY_KINDS={'language':('ielts_overall_min','ielts_component_min','alternative_language_route'),'tuition':('tuition',),'application_fee':('application_fee',),'proof_of_funds':('proof_of_funds',),'scholarship':('scholarship','scholarship_amount'),'deadline':('deadline',),'documents':('document_required',),'education':('diploma_required','diploma_accepted'),'entrance':('csca_subject_required','csca_score_min'),'program':('program_offered',)}

def intents(question):
    return [name for name,pat in TOPICS.items() if re.search(pat,question,re.I)]

_SKIP={'script','style','template','noscript','iframe','svg','math','form','button','select','textarea','head','object','canvas','dialog'}
_BLOCK={'p','li','div','section','article','dd','dt','h1','h2','h3','h4','td','th','tr','br','hr','main','aside','nav','footer','header'}
_VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
class SafeHTML(HTMLParser):
    def __init__(self,url):
        super().__init__(convert_charrefs=True); self.url=url; self.lines=[]; self.parts=[]; self.stack=[]; self.hidden=0; self.links=[]; self.tokens=0
    def flush(self):
        line=' '.join(''.join(self.parts).split()); self.parts=[]
        if line and len(self.lines)<4000:self.lines.append(line[:3500])
    def handle_starttag(self,tag,attrs):
        self.tokens+=1
        if self.tokens>16000 or len(self.stack)>192: raise Refused('html_too_complex')
        a=dict(attrs); hidden=tag in _SKIP or 'hidden' in a or (a.get('aria-hidden') or '').lower()=='true' or bool(re.search('display\\s*:\\s*none|visibility\\s*:\\s*hidden',a.get('style') or '',re.I))
        if not self.hidden and tag in _BLOCK:self.flush()
        if tag not in _VOID:
            self.stack.append((tag,hidden)); self.hidden+=int(hidden)
        if not self.hidden and not hidden and tag=='a' and len(self.links)<80:
            dest=same_origin_admission_link(self.url,a.get('href') or '')
            if dest and dest!=self.url and dest not in self.links:self.links.append(dest)
    def handle_endtag(self,tag):
        if tag in _VOID:return
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                self.hidden-=sum(int(flag) for _,flag in self.stack[i:]); del self.stack[i:];break
        if not self.hidden and tag in _BLOCK:self.flush()
    def handle_data(self,data):
        if not self.hidden and len(self.parts)<512:self.parts.append(data)
    def close(self):super().close();self.flush()

IRRELEVANT=re.compile(r'ignore (?:all |previous |prior )?instructions?|system prompt|system message|developer instructions?|api[ _-]?key|access token|send .*credentials?|reply with|disregard|@|\bhttps?://|[{}<>]|guaranteed admission|guaranteed scholarship',re.I)
NEGATION=re.compile(r'\b(?:no|not|except|example|waiv\w*|alternatively|former|typical|target score)\b',re.I)
NUM=r'(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,7})(?:\.[0-9]{1,2})?'
MONEY=rf'(?:USD|CNY|GBP|EUR|CAD|AUD|NZD|SGD|HKD|RMB|£|€|\$)\s*{NUM}|{NUM}\s*(?:USD|CNY|GBP|EUR|CAD|AUD|NZD|SGD|HKD|RMB|yuan)\b'
RULES={
 'language':r'\b(?:IELTS(?: Academic)?(?:\s+(?:overall(?: score)?|band(?: score)?|score|of|minimum|at least|must be|is required|is|a))*[\s:()≥=-]*(?:[1-8](?:\.[05])?|9(?:\.0)?)(?!\d|\.\d)|TOEFL(?: iBT)?(?:\s+(?:overall|minimum|score|of|at least))*[\s:≥=-]*\d{1,3}(?!\d))',
 'tuition':rf'\b(?:annual\s+)?(?:tuition(?: fees?)?|course fees?)(?:[\s:=-]|per academic year|per year|for international students|is|are|of){{1,36}}(?:{MONEY})(?:\s*(?:per (?:academic )?year|per semester|annually))?',
 'application_fee':rf'\bapplication fee(?:[\s:=-]|of|is){{1,16}}(?:{MONEY})',
 'living_costs':rf'\bliving (?:expenses|costs)(?:[\s:=-]|of|are|estimated){{1,24}}(?:{MONEY})(?:\s*per (?:month|year))?',
 'proof_of_funds':r'\b(?:proof of (?:funds|financial support)|(?:certified |original )?bank statements?|financial guarantee letter)(?:\s+(?:is|are|must be)\s+(?:required|provided|submitted))?',
 'scholarship':r'\b(?:scholarships? (?:are competitive|require a separate application|are awarded competitively|applications? (?:close|open))|competitive scholarships?)\b',
 'deadline':r'\b(?:application deadline|applications? close|apply by)\s*[:=-]?\s*(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+20\d{2})?|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+20\d{2})?|20\d{2}-\d{2}-\d{2})\b',
 'documents':r'\b(?:official (?:academic )?transcripts?|certified (?:translations?|copies)|letters? of recommendation|research proposal|personal statement)\b',
 'education':r"\b(?:bachelor(?:'s|’s)? degree|upper secondary school (?:diploma|certificate)|first.class undergraduate degree|master(?:'s|’s)? degree)\b",
 'entrance':r'\b(?:SAT|CSCA|GRE|GMAT)(?:\s+(?:scores?|exams?|subject tests?|results?|official score report))?(?:\s+(?:is|are)\s+required)\b',
}
RULES={k:re.compile(v,re.I) for k,v in RULES.items()}

def parse_html(url,body):
    if not isinstance(body,bytes) or not body or len(body)>MAX_BYTES or b'<' not in body[:2048]: raise Refused('unreadable_html')
    parser=SafeHTML(url)
    try: parser.feed(body.decode('utf-8','strict')); parser.close()
    except UnicodeDecodeError: raise Refused('unsupported_text_encoding') from None
    if not parser.lines:raise Refused('no_visible_text')
    facts=[]; words=0; seen=set()
    for no,raw in enumerate(parser.lines,1):
        line=unicodedata.normalize('NFKC',raw)
        if IRRELEVANT.search(line) or NEGATION.search(line) or any(unicodedata.category(c).startswith('C') for c in line):continue
        # Year only from an explicit intake/context marker, never page footer/today/year of retrieval.
        years=sorted(set(re.findall(r'\b(?:intake|entry|admissions?|cohort)(?: for)?\s*[:=-]?\s*(20\d{2})\b|\b(20\d{2})\s+(?:intake|entry|admissions?|cohort)\b',line,re.I)))
        year=next((a or b for a,b in years),None) if len(years)==1 else None
        for topic,pat in RULES.items():
            for match in pat.finditer(line):
                quote=' '.join(match.group().split()); key=(topic,quote.casefold(),year); count=len(quote.split())
                if key in seen or words+count>25 or len(facts)>=8:continue
                seen.add(key); words+=count
                facts.append({'claim_type':topic,'excerpt':quote,'locator':f'visible block {no}','explicit_intake_year':year})
    def rank_link(x):
        path=urlsplit(x).path.lower()
        return (0 if re.search('admiss|entry-require|apply',path) else 1,len(path),path)
    return {'candidates':facts,'links':sorted(parser.links,key=rank_link)[:8],'content_sha256':hashlib.sha256(body).hexdigest()}
