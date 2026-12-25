"""Interpret → scope → retrieve → extract → verify conflicts → compare → advise.
No applicant field is used to construct a network address, prompt, trace attribute or storage key.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime,timezone
import re
import time
import unicodedata
from urllib.parse import urlsplit
from admitproof_backend.models import Compare
from admitproof_backend.planner import explicit_profile_fields
from admitproof_global.profile import legacy_profile
from .extract import intents,FOLLOWUPS,LEGACY_KINDS
from .instrument import LocalTrace,evaluate_output
from .registry import source_plan,LEGACY_PIDS,legacy
from .store import digest

LANG_STEPS=('interpret','scope','retrieve','extract','verify','compare','recommend','evaluate')

def norm(text):return ' '.join(re.sub(r'[^\w]+',' ',''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c))).split())

def seed_pid(s):return s.get('program_id') or ('review-'+digest(s['program_name'])[:16])

def options_for(uid,seed_rows):
    programs={}
    for s in seed_rows:programs[seed_pid(s)]={'id':seed_pid(s),'name':s['program_name'],'degree':s['degree'],'discipline':s.get('discipline'),'coverage':'reviewed_context_only'}
    if uid in LEGACY_PIDS:
        p=next(x for x in legacy()['programs'] if x['id']==LEGACY_PIDS[uid]);programs[p['id']]={'id':p['id'],'name':p['name'],'degree':p['level'],'discipline':'computer_science','coverage':'verified_v2_program'}
    return list(programs.values())

def program_mentions(question,options):
    q=' '+norm(question)+' '; named=[]
    for p in options:
        name=norm(p['name'])
        if ' '+name+' ' in q or ' '+norm(p['id'])+' ' in q:named.append(p['id']);continue
        words=[w for w in name.split() if w not in {'of','in','and','the','at','programme','program','doctoral','msc','bsc','phd','bachelor','bachelors','master','masters','s','degree'}]
        if words and (len(words)>1 or len(words[0])>=4) and all(' '+w+' ' in q for w in words):named.append(p['id'])
    return set(named)

def _qualifies(p,profile):
    return (not profile.degree or p['degree']==profile.degree) and (not profile.discipline or (p.get('discipline')==profile.discipline))

def confirm(question,profile,entity_mismatch):
    if entity_mismatch:return 'The institution named in the question does not match the selection. Select the intended university; for multiple institutions use Compare.'
    try: issue=explicit_profile_fields(question,legacy_profile(profile))
    except ValueError:return 'One or more supplied fields cannot be represented by the reviewed comparison engine. Confirm the exam or annual tuition budget in your profile.'
    if issue:return issue['message']+' Fields: '+', '.join(issue.get('fields',[]))+'.'
    submitted={e.exam:e for e in profile.exam_results}
    for exam,score in re.findall(r"\b(?:my\s+(TOEFL|SAT|GRE|GMAT|CSCA)(?:\s+(?:total|overall|score))?\s*(?:is|was|:|=)?\s*)(\d{1,4}(?:[.,]\d{1,2})?)\b",question,re.I):
        from decimal import Decimal
        value=submitted.get(exam.upper());claimed=Decimal(score.replace(',','.'))
        if value is None or value.score is None:return 'The question mentions a score that is not in the structured profile. Confirm the exam, score and scoring scale first.'
        if claimed!=value.score:return 'The exam total in the question differs from the structured profile. Confirm the score before comparing requirements.'
    if profile.intake:
        years=re.findall(r'\b(?:my (?:target )?intake(?: is)?|I (?:am applying|plan to apply) for)\s*(?:autumn |fall |spring |summer |winter )?(20\d{2})\b',question,re.I)
        if any(y!=profile.intake[:4] for y in years):return 'Your question and profile specify different intake years. Please confirm the intended intake first.'
    return None


def _reviewed(req,pid,topics):
    from admitproof_backend.main import open_cat
    from admitproof_backend.tracing import execute
    with open_cat() as cat:
        from .registry import LEGACY_SHA
        if cat.meta['sha256']!=LEGACY_SHA:return [],[],['The local v2 database does not match the approved research catalog.']
        full=execute(cat,Compare(program_ids=[pid],profile=legacy_profile(req.profile)));group=full['results'][0]
    findings=[]; evidence={};steps=[]; bykind={s['kind']:s for s in full['answer']['statements']}
    for topic in topics:
        for kind in LEGACY_KINDS.get(topic,()):
            statement=bykind.get(kind)
            if not statement:continue
            ids=statement['evidence_ids'];findings.append({'topic':topic,'field':kind,'status':statement['status'],'detail':statement['text'],'basis':'reviewed_v2_snapshot_not_live','evidence_ids':ids})
            for i in ids:
                e=full['evidence'][i];evidence[i]={'id':i,'source_url':e['source_url'],'excerpt':e['excerpt'],'locator':e.get('locator'),'claim_type':topic,'status':'reviewed_v2_program','checked_at':e['checked_at'],'content_sha256':None,'excerpt_sha256':e['excerpt_sha256'],'snapshot_id':None}
    return findings,list(evidence.values()),steps


def _historical(rows,topics,profile):
    evidence=[]; bytopic=defaultdict(list); conflicts={}
    for s in rows:
        for n,e in enumerate(s['evidence']):
            topic=e['claim_type']
            if topic not in topics:continue
            wrong_intake=bool(profile.intake and s.get('intake') and s['intake']!=profile.intake)
            # A later review can cover one additional claim, not every claim on the same page.
            checked_at=e.get('checked_at',s['checked_at'])
            eid='h_'+digest(seed_pid(s)+'\0'+s['url']+'\0'+checked_at+'\0'+str(n)+'\0'+e['excerpt'])[:24]
            review_kind='official_extract_context' if e.get('review_process')=='official_course_page_extract' else 'human_reviewed_context'
            kind='different_intake_context' if wrong_intake else review_kind
            entry=dict(e,id=eid,source_url=s['url'],checked_at=checked_at,excerpt_sha256=digest(e['excerpt']),content_sha256=None,status=kind,degree=s['degree'],program_name=s['program_name'],intake=s.get('intake'),method=s['method'],snapshot_id=None)
            evidence.append(entry);bytopic[topic].append(entry)
            issue=e.get('issue') or (s.get('issue') if topic=='deadline' else None)
            if issue and issue.get('type')=='source_conflict':conflicts[topic]=issue['note']
    return evidence,bytopic,conflicts


def base(uid,pid):
    return dict(university_id=uid,program_id=pid,intents=[],steps=[],source_checks=[],evidence=[],findings=[],next_steps=[],clarification_questions=[],limitations=['A source observation is not an admissions decision. Indexed institutions are not verified programs.','No application is submitted and no paid model is called. Reviewer snapshots are not proof of live freshness.'],cache_hit=False,program_options=[],trace={'id':None,'mode':'not_run','spans':[]},evaluation={'mode':'not_run','checks':[],'passed':0,'total':0})

def run(req,university,observer,entity_mismatch=False):
    uid=university['id'];out=base(uid,req.program_id); profile=req.profile
    trace=LocalTrace();sources,all_seeds=source_plan(university);approval=set()
    try:
        with trace.root():
            def mark(step,status,detail):
                sid=trace.observation(status,evidence_count=len(out['evidence']),source_count=len(out['source_checks']))
                out['steps'].append(dict(step=step,status=status,detail=detail,span_id=sid))
            with trace.step('interpret'):
                topics=intents(req.question)
                if topics==['program'] and re.search(r'eligib|qualif|all requirements|match my|fit my|my profile|требован|подхож',req.question,re.I):
                    topics+=['language','education','documents','deadline']
                    if profile.budget:topics.append('tuition')
                    if profile.scholarship_preference in ('required','preferred'):topics.append('scholarship')
                out['intents']=topics
                clarification=confirm(req.question,profile,entity_mismatch)
                if not topics and not clarification:clarification='Which published requirement should I check: language, education, fees, financial evidence, scholarships, documents or dates?'
                mark('interpret','clarification_requested' if clarification else 'planned','The question and the structured profile were compared locally.')
            with trace.step('scope'):
                options=options_for(uid,all_seeds);out['program_options']=options
                named=program_mentions(req.question,options)
                if named and req.program_id and named!={req.program_id} and not clarification:clarification='The program named in the question differs from the selected program. Confirm the intended program.'
                selected=[p for p in options if _qualifies(p,profile) and (not req.program_id or req.program_id==p['id']) and (not named or p['id'] in named)]
                if named and not selected and not clarification:clarification='The program named in the question does not match the selected profile scope. Please confirm the degree and discipline.'
                if len(selected)>1 and not clarification:clarification='This institution has several matching program scopes. Select one exact program before comparing requirements.'
                chosen=selected[0]['id'] if len(selected)==1 else None;out['program_id']=chosen or req.program_id
                exact_conflict=bool(req.program_id and any(p['id']==req.program_id for p in options) and not selected)
                if exact_conflict and not clarification:clarification='Your selected program and profile specify different degrees or disciplines. Confirm which route to research.'
                seeds=[s for s in all_seeds if chosen and seed_pid(s)==chosen]
                legacy_pid=LEGACY_PIDS.get(uid)
                legacy_ok=bool(chosen and chosen==legacy_pid and (not profile.intake or profile.intake=='2027-autumn'))
                # An institution's admissions page cannot stand in for a different selected program.
                seedurls={s['url'] for s in seeds}
                sources=[s for s in sources if s['authority']=='ror_registry_website' or s['url'] in seedurls or s['authority']=='reviewed_v2_official_page' and legacy_ok]
                approval.update(s['url'] for s in sources)
                if legacy_ok:
                    # Independently derive allowed citations from the pinned program rows, including PDFs that are never auto-fetched.
                    approval.update(e['source_url'] for e in legacy()['evidence'] if e['program_id']==chosen)
                priorities={s['url']:max([1 if e['claim_type'] in topics else 0 for e in s['evidence']],default=0) for s in seeds}
                sources.sort(key=lambda c:-priorities.get(c['url'],0));seen=set()
                mark('scope','clarification_requested' if clarification else 'scoped','Bound to the selected catalog institution; program and intake scopes are checked separately.')
            with trace.step('retrieve'):
                pages=[];todo=list(sources);deadline=observer.clock()+observer.policy.wall_seconds;cached=[]
                while not clarification and todo and len(pages)<observer.policy.max_pages:
                    item=todo.pop(0);url=item['url']
                    if url in seen:continue
                    seen.add(url)
                    with trace.step('source_check'):
                        public,hit=observer.observe(uid,url,item['authority'],deadline);cached.append(hit)
                        c=public['check'];sid=trace.observation(c['status'],attempts=c['attempts'],http_status=c.get('http_status'),cache_hit=hit)
                    check=dict(public['check'],cache_hit=hit,span_id=sid);out['source_checks'].append(check);pages.append(public)
                    if item['discovery']:
                        # Only one hop from the approved registry homepage. Never the supplied question or a third-party subdomain.
                        prefix=(urlsplit(url).path or '/').rstrip('/')
                        more=[{'url':link,'discovery':False,'authority':'official_same_origin_admissions_link'} for link in public['links'] if link not in seen and (not prefix or urlsplit(link).path.startswith(prefix+'/'))];approval.update(e['url'] for e in more);todo=more+todo
                    if observer.clock()>=deadline:break
                out['cache_hit']=bool(cached and all(cached))
                mark('retrieve','skipped' if clarification else 'observed' if any(c['snapshot_id'] for c in out['source_checks']) else 'not_verified','Only approved public pages were requested. Failures and redirects do not verify source content.')
            with trace.step('extract'):
                obs=[e for result in pages for e in result['evidence'] if e['claim_type'] in topics]; historical,history,source_conflicts=_historical(seeds,topics,profile) if not clarification else ([],{},{});out['evidence']=historical+obs
                mark('extract','skipped' if clarification else 'extracted' if historical or obs else 'no_evidence','Literal observations, previously reviewed context and approved program rules remain distinct.')
            with trace.step('verify'):
                changed={c['url'] for c in out['source_checks'] if c['status']=='changed_bytes' or c.get('requires_review_after_change')}; cutoff=profile.intake[:4] if profile.intake else None
                # Compare like terms only, within a named program and explicitly matching year; differing unscoped IELTS snippets are a possible difference, never automatically a real conflict.
                maybe=set();values=defaultdict(set)
                for e in obs:
                    if e.get('explicit_intake_year') and (cutoff and e['explicit_intake_year']!=cutoff or not cutoff and e['explicit_intake_year']<str(datetime.now(timezone.utc).year)):e['status']='different_intake_observation'
                    elif e['status']!='prior_observation_unavailable_now':
                        topic=e['claim_type'];quote=e['excerpt'];year=e.get('explicit_intake_year')
                        if topic=='language' and 'ielts' in quote.lower():
                            for score in re.findall(r'\b[1-9](?:\.[05])?\b',quote):values[(topic,'IELTS',year)].add(score.rstrip('0').rstrip('.') if '.' in score else score)
                        if topic in ('tuition','application_fee','living_costs'):
                            amounts=re.findall(r'\d[\d,]*(?:\.\d+)?',quote);currencies=re.findall(r'\b(?:USD|GBP|CAD|AUD|NZD|SGD|HKD|CNY|RMB|EUR|yuan)\b|[£€$]',quote,re.I)
                            period='year' if re.search('annual|per (academic )?year',quote,re.I) else 'semester' if 'semester' in quote.lower() else 'month' if 'month' in quote.lower() else 'unspecified'
                            if len(amounts)==1 and len(currencies)==1:values[(topic,currencies[0].upper(),period,year)].add(amounts[0].replace(',',''))
                maybe={k[0] for k,v in values.items() if len(v)>1}
                mark('verify','skipped' if clarification else 'needs_review' if changed or source_conflicts or maybe else 'checked','Reviewed contradictions, differing scopes and changed page bytes are not resolved by guesswork.')
            with trace.step('compare'):
                supported=[]
                if legacy_ok and not clarification:
                    try:supported,review_e,notes=_reviewed(req,chosen,topics); out['limitations']+=notes;out['evidence']+=review_e
                    except (ValueError,FileNotFoundError,KeyError):out['limitations'].append('The approved program database was unavailable; no fallback verdict was generated.')
                    except Exception:out['limitations'].append('The existing reviewed program engine was unavailable; no substitute decision was generated.')
                    affected_ids={e['id'] for e in out['evidence'] if e['source_url'] in changed}
                    for f in supported:
                        if set(f['evidence_ids'])&affected_ids:
                            f['snapshot_status']=f['status'];f['status']='requires_revalidation';f['detail']='The source bytes changed since the preceding observation. The approved rule remains frozen; confirm the requirement before acting.'
                    out['findings']+=supported
                for t in topics if not clarification else []:
                    hs=history.get(t,[]); live=[e for e in obs if e['claim_type']==t]; ids=[e['id'] for e in hs+live]; active=[e for e in hs if e['status']!='different_intake_context'];status='unknown'
                    if t in source_conflicts:status='conflict';detail=source_conflicts[t]
                    elif any(e['source_url'] in changed for e in hs+live):status='requires_revalidation';detail='The page changed since the preceding byte observation. A reviewer must establish the applicable requirement.'
                    elif t in maybe:status='possible_difference';detail='Several different observed values appear for this topic. Their program, applicant routes and terms are not proven comparable; do not choose a value.'
                    elif active:status='reviewed_context';detail=' '.join(dict.fromkeys(e.get('fact',e['excerpt']) for e in active))
                    elif hs or live and all(e['status']=='different_intake_observation' for e in live):status='different_intake';detail='These observations refer to a different intake. They cannot establish the current requirement.'
                    elif live and all(e['status']=='prior_observation_unavailable_now' for e in live):status='historical_unavailable';detail='These are earlier public observations. The origin could not be checked now; current requirements are unknown.'
                    elif live:status='unreviewed_observation';detail='An official page mentions this topic. Program, route and intake applicability have not been reviewed; profile eligibility is unknown.'
                    elif any(f['topic']==t for f in supported):continue
                    else:detail='No applicable reviewed requirement was found for this topic, program and intake. Missing evidence does not waive a requirement.'
                    out['findings'].append({'topic':t,'status':status,'detail':detail,'evidence_ids':ids,'basis':'public_source_context_only' if ids else 'no_supported_rule'})
                mark('compare','skipped' if clarification else 'checked','Only the existing reviewed program engine can emit a published criterion as met or unmet; a ranking is never an admission probability.')
            with trace.step('recommend'):
                if clarification:out['clarification_questions']=[clarification];out['next_steps']=['Confirm the selection or update the structured profile, then rerun research.']
                else:
                    unresolved={f['topic'] for f in out['findings'] if f['status'] not in ('documented','met','not_met')}
                    out['clarification_questions']=[FOLLOWUPS[t] for t in topics if t in unresolved][:8]
                    out['next_steps']=(['Review the cited program-specific conditions and their date before acting.'] if out['evidence'] else ['Open the official university admissions site and locate the exact program and intake.'])
                    if 'language' in unresolved:
                        if not profile.exam_results:out['next_steps'].append('Add your test type and section scores, then rerun once the exact program rule is reviewed.')
                        else:out['next_steps'].append('Check each supplied exam and component separately against the applicable test version; do not convert between tests.')
                    if 'tuition' in topics and profile.budget:out['next_steps'].append('Compare your annual tuition budget only with the same fee period, fee group and currency; keep living costs and financial evidence separate.')
                    if profile.scholarship_preference in ('required','preferred') and 'scholarship' in topics:out['next_steps'].append('Keep a funding gap in your plan until an award is actually made; an opportunity is not money received.')
                    if unresolved:out['next_steps'].append('Ask the admissions office the unresolved questions below. No inquiry has been sent.')
                    if not sources:out['limitations'].append('No approved HTTPS admission URL or ROR-sourced institutional homepage is available. No outbound request was made.')
                mark('recommend','prepared','Next steps are grounded in missing or conflicting evidence, not admission guarantees.')
            with trace.step('evaluate'):
                out['evaluation']=evaluate_output(out,approval)
                if out['evaluation']['passed']!=out['evaluation']['total']:
                    out['findings']=[];out['evidence']=[];out['next_steps']=['A local output check failed; no unchecked answer was released.'];out['status']='failed';mark('evaluate','rejected','Failed closed; evaluator results are retained.')
                else:
                    incomplete=bool(clarification or not out['findings'] or any(not c['snapshot_id'] for c in out['source_checks']) or any(f['status'] not in ('met','not_met','documented') for f in out['findings']))
                    out['status']='partial' if incomplete else 'completed';mark('evaluate','passed','Genuine local Future AGI output checks passed; this does not verify factual freshness.')
    finally:out['trace']=trace.finish()
    return out
