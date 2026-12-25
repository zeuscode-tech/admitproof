#!/usr/bin/env python3
"""Independent v3 actual Next + combined FastAPI browser journey, synthetic applicants.
CI official-source network is disabled; research still executes genuine local trace/eval.
The injected error is separately labelled. No Human usability or hosted claim.
"""
import argparse,hashlib,json,os,re,time
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import sync_playwright,expect

P=argparse.ArgumentParser();P.add_argument('--base',default='http://127.0.0.1:3000');P.add_argument('--out',type=Path,required=True);P.add_argument('--public',action='store_true',help='Explicit approved public deployment smoke; labels public context, uses longer cold-start timeouts');A=P.parse_args()
if A.public and not A.base.startswith('https://'):P.error('Public mode requires explicit HTTPS frontend URL')
if not A.public and not A.base.startswith(('http://127.0.0.1:','http://localhost:')):P.error('Non-loopback frontend requires explicit --public')
T=60000 if A.public else 15000
T_LOAD=90000 if A.public else 20000
T_JOB=120000 if A.public else 45000
BASE_KIND='actual-public-v3' if A.public else 'actual-local-v3'
A.out.mkdir(parents=True,exist_ok=True);records=[]
UJS='ror:03jc41j30';NWPU='ror:01y0j0j86';BUAA='ror:00wk2mp56';SJTU='ror:0220qvk04'

def hit(name,**data):records.append({'check':name,'result':'pass',**data});print('PASS',name,flush=True)
def shot(p,name,kind=BASE_KIND):
    f=A.out/(name+'.png');p.screenshot(path=str(f),animations='disabled',timeout=T)
    hit('screenshot '+name,kind=kind,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
def goto(p,path,title=None):
    p.goto(A.base+path,wait_until='domcontentloaded');p.wait_for_load_state('networkidle',timeout=T_LOAD)
    h=p.get_by_role('heading',level=1);expect(h).to_be_visible(timeout=T)
    if title:expect(h).to_have_accessible_name(title,timeout=T)
def overflow(p,w,path):
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'viewport overflow {w}px {path}'
def put(p,action):
    with p.expect_response(lambda r:'/v3/workspace' in r.url and r.request.method=='PUT',timeout=T_LOAD) as response:action()
    r=response.value;assert r.ok,('workspace PUT HTTP',r.status);return r.json()
def save_name(p,name):
    button=p.get_by_role('button',name='Save university '+name,exact=True);expect(button).to_be_enabled(timeout=T)
    result=put(p,button.click);expect(p.get_by_role('button',name='Remove university '+name,exact=True)).to_have_attribute('aria-pressed','true');return result
def search(p,query):
    box=p.get_by_label('Search universities');box.fill(query)
    with p.expect_response(lambda r:'/v3/universities?' in r.url and r.request.method=='GET',timeout=T) as response:box.press('Enter')
    assert response.value.ok;return response.value.json()

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=browser.new_context(viewport={'width':1440,'height':960},accept_downloads=True)
    page=ctx.new_page()
    # Actual local catalogue, not a visual fixture.
    health=ctx.request.get(A.base+'/v3/health',timeout=T_LOAD)
    # /v3/health is forwarded by the production Next rewrite.
    assert health.ok
    health_data=health.json();catalog_sha=health_data['catalog_sha256']
    assert health_data['ranked_total']==1000 and health_data['indexed_total']==1053 and health_data['fixture'] is False
    legacy=ctx.request.get(A.base+'/v1/programs',timeout=T_LOAD);assert legacy.ok and len(legacy.json()['programs'])==5
    source_status=ctx.request.get(A.base+'/v3/research/status',timeout=T_LOAD);assert source_status.ok
    network_on=source_status.json()['live_source_requests'];assert A.public or network_on is False
    hit('combined runtime real catalogue 1000+53 and preserved five verified original programmes',catalog_sha256=catalog_sha,official_source_network_enabled=network_on)
    goto(page,'/global',re.compile('Discover your\\s+next chapter',re.I));expect(page.get_by_text('1,000',exact=True).first).to_be_visible(timeout=T)
    shot(page,'landing-real')
    goto(page,'/global/onboarding','Build your applicant profile')
    page.get_by_role('button',name='Use sample applicant (synthetic)',exact=True).click()
    page.get_by_role('button',name=re.compile('Financial preferences')).click();page.get_by_label('Annual tuition budget').fill('20000')
    state=put(page,page.get_by_role('button',name='Save profile',exact=True).click)
    assert state['profile']['degree']=='bachelor' and state['profile']['discipline']=='computer_science' and float(state['profile']['budget']['amount'])==20000
    page.wait_for_url('**/global/dashboard',timeout=T_LOAD);expect(page.get_by_role('heading',name='Your admissions dashboard')).to_be_visible()
    hit('synthetic applicant actual onboarding/PUT and personalized dashboard')
    goto(page,'/global/explore','Explore the world');expect(page.get_by_role('group',name='World university catalogue map')).to_be_visible(timeout=T)
    china=page.get_by_role('button',name=re.compile(r'^China, \d+ indexed universities$')).first;china.focus();china.press('Enter');expect(china).to_have_attribute('aria-pressed','true')
    page.get_by_role('button',name='Toggle institution location markers').click();expect(page.get_by_text(re.compile(r'1,?053 registry locations plotted')).last).to_be_visible(timeout=T_LOAD)
    shot(page,'map-keyboard-selection');hit('actual map keyboard selection and registry marker view')
    goto(page,'/global/directory','University directory');expect(page.locator('.g-university-row').first).to_be_visible(timeout=T)
    r=search(page,'Jiangsu University');assert any(x['id']==UJS for x in r['items'])
    expect(page.get_by_role('link',name='Jiangsu University',exact=True).first).to_be_visible()
    s=save_name(page,'Jiangsu University');assert UJS in s['saved']
    page.get_by_role('link',name='Jiangsu University',exact=True).first.click();expect(page.get_by_role('heading',name='Jiangsu University',level=1)).to_be_visible(timeout=T);expect(page.locator('.g-program-detail').first).to_be_visible(timeout=T_LOAD)
    goto(page,'/global/university/'+UJS,'Jiangsu University');expect(page.locator('.g-program-detail').first).to_be_visible(timeout=T_LOAD)
    goto(page,'/global/university/'+quote(UJS,safe=''),'Jiangsu University');expect(page.locator('.g-program-detail').first).to_be_visible(timeout=T_LOAD)
    hit('actual clickable detail plus literal and encoded ROR URLs resolve real programme')
    goto(page,'/global/directory','University directory')
    r=search(page,'Northwestern Polytechnical University');assert any(x['id']==NWPU for x in r['items'])
    s=save_name(page,'Northwestern Polytechnical University');assert {UJS,NWPU}<=set(s['saved'])
    hit('keyboard real search, selected official institutional IDs and persisted shortlist')
    goto(page,'/global/shortlist','Your shortlist');expect(page.get_by_role('link',name='Jiangsu University',exact=True).first).to_be_visible(timeout=T);expect(page.get_by_role('link',name='Northwestern Polytechnical University',exact=True).first).to_be_visible()
    page.get_by_role('link',name='Compare shortlisted').click();page.wait_for_url('**/global/compare?**',timeout=T)
    with page.expect_response(lambda r:'/v3/compare' in r.url and r.request.method=='POST',timeout=T_LOAD) as response:page.get_by_role('button',name='Compare selected').click()
    comp=response.value.json();assert response.value.ok and {x['university']['id'] for x in comp['results']}=={UJS,NWPU}
    assert all(x['admission_probability'] is None for x in comp['results']);expect(page.get_by_text(re.compile('Jiangsu University')).first).to_be_visible()
    shot(page,'personalized-compare');hit('actual two-institution comparison; evidence criteria not admission probability')
    goto(page,'/global/university/'+quote(BUAA,safe=''),'Beihang University');program=page.locator('.g-program-detail').first;expect(program).to_be_visible(timeout=T)
    expect(page.get_by_role('heading',name='Source register')).to_be_visible();s=put(page,program.get_by_role('button',name='Start application',exact=True).click)
    assert any(a['university_id']==BUAA and a['program_id']=='buaa-cst' for a in s['applications'])
    goto(page,'/global/applications','Application workspace');panel=page.locator('.g-application').first;expect(panel).to_be_visible(timeout=T)
    s=put(page,lambda:panel.get_by_label('Application status').select_option('preparing'));assert s['applications'][0]['status']=='preparing'
    check=panel.get_by_role('checkbox').first;expect(check).to_be_enabled(timeout=T);s=put(page,check.click);assert s['applications'][0]['completed'];expect(check).to_be_checked(timeout=T)
    note='Verify published financial evidence and supporting documents.';panel.get_by_label('Planning notes (no personal identifiers)').fill(note)
    s=put(page,panel.get_by_role('button',name='Save notes').click);assert s['notes'][0]['text']==note
    with page.expect_download(timeout=T_LOAD) as dl:page.get_by_role('button',name='Export application plan').click()
    downloaded=json.loads(Path(dl.value.path()).read_text());assert downloaded['universities'] and downloaded['calendar'] and 'token' not in downloaded
    app=next(x for x in downloaded['universities'] if x['university_id']==BUAA);assert app['status']=='preparing' and app['progress']['completed']>=1 and app['notes']==note and app['sources']
    page.reload(wait_until='networkidle');panel=page.locator('.g-application').first;expect(panel.get_by_label('Application status')).to_have_value('preparing');expect(panel.get_by_role('checkbox').first).to_be_checked();expect(panel.get_by_label('Planning notes (no personal identifiers)')).to_have_value(note)
    shot(page,'persisted-application');hit('actual scoped application checklist, notes, export and status persistence after refresh')
    goto(page,'/global/calendar','Deadline calendar');expect(page.locator('.g-calendar')).to_be_visible(timeout=T);expect(page.locator('.g-date-list').last).to_contain_text(re.compile(r'2027-05-30|May\s+30|30\s+May'),timeout=T);shot(page,'calendar-published-source');hit('published application deadline visible in planner; no manually invented date')
    goto(page,'/global/scholarships','Scholarships & funding');expect(page.locator('.g-funding-row').first).to_be_visible(timeout=T_LOAD);expect(page.get_by_text('Financial evidence (not a cost)',exact=True).first).to_be_visible(timeout=T);shot(page,'typed-finance');hit('funding screen separates financial evidence and tuition')
    goto(page,'/global/advisor?university='+quote(SJTU,safe=''),'Research advisor')
    select=page.get_by_label('Programme (when known)');expect(select).to_be_visible(timeout=T);select.select_option('sjtu-gc-cst')
    page.get_by_label('Your research question').fill('What tuition, scholarship and financial evidence requirements can I confirm?')
    with page.expect_response(lambda r:'/v3/research/jobs' in r.url and r.request.method=='POST',timeout=T_LOAD) as response:page.get_by_role('button',name='Run research').click()
    assert response.value.status==202
    expect(page.locator('.g-advisor-result .g-result-head')).to_contain_text(re.compile('completed|partial|failed'),timeout=T_JOB);expect(page.locator('.g-research-steps')).to_be_visible(timeout=T);expect(page.get_by_role('heading',name='Actual trace & verification')).to_be_visible(timeout=T)
    expect(page.get_by_text(re.compile('conflict',re.I)).first).to_be_visible(timeout=T_LOAD)
    if not network_on:
        source_cards=page.locator('.g-source-checks article')
        expect(source_cards.first).to_be_visible(timeout=T)
        expect(source_cards.first).to_contain_text('Live checks disabled')
        expect(source_cards.first).to_contain_text('No current page snapshot')
        expect(source_cards.first.get_by_role('button',name='Save source snapshot')).to_have_count(0)
        hit('v3.1 actual source check shows disabled mode and no fabricated snapshot')
    shot(page,'actual-local-ace-research');hit('real research job, known source conflict, local trace and verification',official_source_network_enabled=network_on)
    # Browser-only injected research transport failure; restore actual local/public endpoint and retry.
    jobs_fault=re.compile(r'.*/v3/research/jobs$')
    page.route(jobs_fault,lambda r:r.fulfill(status=503,content_type='application/json',body='{"detail":"synthetic researcher outage for QA"}'))
    page.get_by_role('button',name='Run research').click();expect(page.get_by_role('alert').first).to_be_visible(timeout=T);expect(page.locator('.g-research-steps')).to_have_count(0);expect(page.get_by_role('heading',name='No research run yet')).to_be_visible(timeout=T)
    shot(page,'injected-research-outage','synthetic-ui-outage')
    page.unroute(jobs_fault);page.get_by_role('button',name='Run research').click();expect(page.locator('.g-advisor-result .g-result-head')).to_contain_text(re.compile('completed|partial|failed'),timeout=T_JOB);expect(page.locator('.g-research-steps')).to_be_visible(timeout=T)
    hit('browser-only research 503 shows error, no fabricated result; actual retry restores workflow')
    goto(page,'/global/settings','Settings & profile');expect(page.get_by_label('Annual tuition budget')).to_have_value('20000');page.get_by_label('Annual tuition budget').fill('19999')
    s=put(page,page.get_by_role('button',name='Save profile').click);assert float(s['profile']['budget']['amount'])==19999
    page.reload(wait_until='networkidle');expect(page.get_by_label('Annual tuition budget')).to_have_value('19999');hit('profile edit persists and saved applicant state survives reload')
    ctx.set_offline(True);expect(page.get_by_text("You're offline",exact=True)).to_be_visible(timeout=T);expect(page.get_by_label('Annual tuition budget')).to_have_value('19999')
    shot(page,'browser-offline-state','synthetic-browser-offline');ctx.set_offline(False);expect(page.get_by_text("You're offline",exact=True)).to_have_count(0,timeout=T);hit('browser-only offline notification preserves last local applicant state and recovers')
    # In a fresh browser context the owner capability is not present.
    other=browser.new_context(viewport={'width':390,'height':844});p2=other.new_page();goto(p2,'/global/shortlist','Your shortlist');expect(p2.get_by_text('Your shortlist is empty',exact=True)).to_be_visible(timeout=T);other.close();hit('fresh isolated browser context has no first synthetic user shortlist')
    # Fault injection, explicitly labelled and recovered against actual local API.
    fault=re.compile(r'.*/v3/universities(?:\?.*)?$')
    page.route(fault,lambda r:r.fulfill(status=503,content_type='application/json',body='{"detail":"synthetic outage for QA"}'))
    goto(page,'/global/directory','University directory');expect(page.get_by_role('button',name='Retry').first).to_be_visible(timeout=T);expect(page.locator('.g-university-row')).to_have_count(0);shot(page,'injected-directory-outage','synthetic-ui-outage')
    page.unroute(fault);page.get_by_role('button',name='Retry').first.click();expect(page.locator('.g-university-row').first).to_be_visible(timeout=T)
    empty=search(page,'zzzz-no-synthetic-university-00000');assert empty['total']==0;expect(page.locator('.g-university-row')).to_have_count(0);hit('explicit synthetic 503 with no fake results, real retry, honest empty search')
    if not A.public:
        # Fresh no-profile context: compare exact Oxford programme document requirements,
        # never blend advice from different Oxford graduate routes.
        docctx=browser.new_context(viewport={'width':390,'height':844})
        docpage=docctx.new_page()
        oxford='/global/advisor?university='+quote('ror:052gg0110',safe='')
        goto(docpage,oxford,'Research advisor')
        prog=docpage.get_by_label('Programme (when known)')
        expect(prog.locator('option[value="oxford-msc-advanced-cs"]')).to_have_count(1,timeout=T_LOAD)
        prog.select_option('oxford-msc-advanced-cs')
        docpage.get_by_label('Your research question').fill('Should I upload my CV?')
        docpage.get_by_role('button',name='Run research').click()
        expect(docpage.locator('.g-advisor-result .g-result-head')).to_contain_text(re.compile('completed|partial|failed'),timeout=T_JOB)
        expect(docpage.get_by_text(re.compile('Upload a separate CV for this course',re.I)).first).to_be_visible(timeout=T)
        expect(docpage.get_by_role('heading',name='Questions to confirm with admissions')).to_be_visible()
        expect(docpage.get_by_text('Choose a programme in the form and run the question again.')).to_have_count(0)

        expect(docpage.get_by_text(re.compile('do not upload a separate CV',re.I))).to_have_count(0)
        docpage.get_by_text(re.compile('Upload a separate CV for this course',re.I)).first.scroll_into_view_if_needed()
        overflow(docpage,390,oxford);shot(docpage,'v31-oxford-computer-science-documents')
        prog.select_option('oxford-msc-economics-development')
        docpage.get_by_label('Your research question').fill('Should I upload my CV? Do I need essays?')
        docpage.get_by_role('button',name='Run research').click()
        expect(docpage.locator('.g-advisor-result .g-result-head')).to_contain_text(re.compile('completed|partial|failed'),timeout=T_JOB)
        expect(docpage.get_by_text(re.compile('do not upload a separate CV',re.I)).first).to_be_visible(timeout=T)
        expect(docpage.get_by_text(re.compile('2,000–4,000 words each',re.I)).first).to_be_visible(timeout=T)
        expect(docpage.get_by_text(re.compile('Upload a separate CV for this course',re.I))).to_have_count(0)
        expect(docpage.get_by_role('heading',name='Questions to confirm with admissions')).to_be_visible()
        docpage.get_by_text(re.compile('do not upload a separate CV',re.I)).first.scroll_into_view_if_needed()
        overflow(docpage,390,oxford);shot(docpage,'v31-oxford-economics-documents')
        docctx.close()
        hit('v3.1 actual Oxford CV and essay advice differs by selected programme; no cross-programme inheritance')
    # Every required screen, four widths. One page load per route; resize means real responsive DOM.
    routes=[('landing','/global',re.compile('Discover your\\s+next chapter',re.I)),('onboarding','/global/onboarding','Build your applicant profile'),('dashboard','/global/dashboard','Your admissions dashboard'),('explorer','/global/explore','Explore the world'),('directory','/global/directory','University directory'),('detail','/global/university/'+quote(UJS,safe=''),'Jiangsu University'),('compare','/global/compare?ids='+quote(UJS+','+NWPU,safe=''),'Compare universities'),('scholarships','/global/scholarships','Scholarships & funding'),('advisor','/global/advisor','Research advisor'),('shortlist','/global/shortlist','Your shortlist'),('applications','/global/applications','Application workspace'),('calendar','/global/calendar','Deadline calendar'),('settings','/global/settings','Settings & profile'),('reliability','/global/reliability','Evidence & reliability')]
    for name,path,title in routes:
        page.set_viewport_size({'width':1440,'height':960});goto(page,path,title)
        if name=='compare':
            page.get_by_role('button',name='Compare selected',exact=False).click();expect(page.locator('.g-comparison-grid .g-match')).to_have_count(2,timeout=T_LOAD)
        if name=='directory':expect(page.locator('.g-university-row').first).to_be_visible(timeout=T_LOAD)
        if name=='detail':expect(page.locator('.g-program-detail').first).to_be_visible(timeout=T_LOAD)
        if name=='applications':expect(page.locator('.g-application')).to_have_count(1,timeout=T_LOAD)
        if name=='shortlist':expect(page.locator('.g-university-row')).to_have_count(2,timeout=T_LOAD)
        if name=='scholarships':expect(page.locator('.g-funding-row').first).to_be_visible(timeout=T_LOAD)
        if name=='reliability':expect(page.get_by_text('Recorded evaluation available',exact=True)).to_be_visible(timeout=T_LOAD);expect(page.get_by_role('region',name='Independent v2 comparison')).to_be_visible(timeout=T_LOAD)
        for width in (1440,1280,768,390):
            page.set_viewport_size({'width':width,'height':960 if width>=768 else 844});page.wait_for_timeout(100);overflow(page,width,path)
            expect(page.get_by_role('heading',level=1)).to_be_visible()
            hit(f'{name} {width}px actual responsive heading and no page overflow')
            if width in (1440,390) or name in ('landing','directory','applications','advisor'):
                shot(page,f'{name}-{width}')
    page.set_viewport_size({'width':390,'height':844});goto(page,'/global/dashboard','Your admissions dashboard');menu=page.get_by_role('button',name='Open workspace menu');menu.focus();menu.press('Enter');expect(page.get_by_role('button',name='Close workspace menu')).to_have_attribute('aria-expanded','true');page.keyboard.press('Escape');expect(page.get_by_role('button',name='Open workspace menu')).to_have_attribute('aria-expanded','false');hit('mobile workspace menu keyboard open and Escape close')
    # Owner-authorized deletion of only this isolated synthetic workspace.
    page.set_viewport_size({'width':1440,'height':960});goto(page,'/global/settings','Settings & profile');page.get_by_role('button',name='Delete workspace',exact=True).click()
    with page.expect_response(lambda r:'/v3/workspace?' in r.url and r.request.method=='DELETE',timeout=T) as response:page.get_by_role('button',name='Confirm delete workspace').click()
    assert response.value.status==204;goto(page,'/global/shortlist','Your shortlist');expect(page.get_by_text('Your shortlist is empty',exact=True)).to_be_visible(timeout=T);hit('explicit deletion/reset of only synthetic test workspace verified')
    ctx.close();browser.close()
manifest={'kind':'frontend-global-v3-independent','scope':('actual approved public frontend runtime' if A.public else 'actual local combined FastAPI and production Next')+'; synthetic applicants, local SDK, explicit source network status, 503 browser-only injection separate','base_url':A.base,'public':A.public,'catalog_sha256':catalog_sha,'official_source_network_enabled':network_on,'timestamp_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'results':records}
(A.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(sum(not x['check'].startswith('screenshot ') for x in records),'actual browser behavior records; screenshots',sum(x['check'].startswith('screenshot ') for x in records))
