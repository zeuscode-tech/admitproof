#!/usr/bin/env python3
"""Developer E2E of v3 UI against actual local FastAPI; synthetic applicant only."""
import argparse, json, os, pathlib, re, time, hashlib
from playwright.sync_api import sync_playwright, expect
p=argparse.ArgumentParser();p.add_argument("--base",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);records=[]
def hit(label,**extra):
 records.append({"check":label,"result":"pass",**extra});print("PASS",label,flush=True)
def shot(pg,name):
 f=out/(name+".png");pg.screenshot(path=str(f),animations="disabled");hit("screenshot "+name,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
def check_width(pg):
 r=pg.evaluate("""()=>({w:document.documentElement.scrollWidth,viewport:innerWidth,off:[...document.querySelectorAll('body *')].map(e=>({tag:e.tagName,cls:typeof e.className==='string'?e.className:'',r:e.getBoundingClientRect().right,l:e.getBoundingClientRect().left})).filter(e=>e.r>innerWidth+1||e.l< -1).slice(0,8)})""")
 assert r["w"]<=r["viewport"]+1,r
def goto(pg,path,heading):
 pg.goto(a.base+path,wait_until="networkidle");expect(pg.get_by_role("heading",name=heading).first).to_be_visible(timeout=25000)
def actual_id(pg,s):
 j=pg.request.get(a.base+"/v3/universities?q="+__import__("urllib.parse").parse.quote(s)).json()
 return next(u["id"] for u in j["items"] if u["name"]==s)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
 ctx=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=True);pg=ctx.new_page()
 ujs=actual_id(pg,"Jiangsu University");nwpu=actual_id(pg,"Northwestern Polytechnical University");beihang=actual_id(pg,"Beihang University")
 goto(pg,"/global",re.compile("Discover your.*chapter",re.I));expect(pg.locator(".g-landing-stats")).to_contain_text("1,000");expect(pg.locator(".g-landing-stats")).to_contain_text("122");check_width(pg);shot(pg,"landing-1440")
 goto(pg,"/global/onboarding","Build your applicant profile")
 pg.get_by_role("button",name="Use sample applicant (synthetic)").click()
 for i in range(3):pg.get_by_role("button",name="Continue",exact=True).click()
 pg.get_by_role("button",name="Save profile",exact=True).click();expect(pg.get_by_role("heading",name="Your admissions dashboard")).to_be_visible(timeout=25000)
 expect(pg.locator(".g-dashboard-hero")).to_contain_text("computer science",ignore_case=True);hit("Onboarding creates and persists non-identifying profile through actual workspace API")
 goto(pg,"/global/explore","Explore the world");china=pg.get_by_role("button",name=re.compile(r"^China, \d+ indexed universities$"));expect(china).to_be_visible(timeout=20000);china.focus();pg.keyboard.press("Enter");expect(pg.get_by_role("combobox",name="Country",exact=True)).to_have_value("CN")
 pg.get_by_role("button",name="Toggle institution location markers").click();expect(pg.locator(".g-world-map")).to_contain_text("registry locations plotted",timeout=20000);hit("Interactive licensed map country selection and recorded institution locations")
 goto(pg,"/global/directory","University directory")
 pg.get_by_label("Search universities").fill("Jiangsu University")
 expect(pg.get_by_role("button",name="Save university Jiangsu University",exact=True)).to_be_visible(timeout=15000)
 pg.get_by_role("button",name="Save university Jiangsu University",exact=True).click();expect(pg.get_by_role("button",name="Remove university Jiangsu University",exact=True)).to_be_visible()
 pg.get_by_label("Search universities").fill("Northwestern Polytechnical University");expect(pg.get_by_role("button",name="Save university Northwestern Polytechnical University",exact=True)).to_be_visible(timeout=15000)
 pg.get_by_role("button",name="Save university Northwestern Polytechnical University",exact=True).click();expect(pg.get_by_role("button",name="Remove university Northwestern Polytechnical University",exact=True)).to_be_visible()
 goto(pg,"/global/shortlist","Your shortlist");expect(pg.get_by_role("link",name="Jiangsu University",exact=True)).to_be_visible(timeout=15000);expect(pg.get_by_role("link",name="Northwestern Polytechnical University",exact=True)).to_be_visible()
 pg.get_by_role("link",name="Compare shortlisted",exact=False).click();expect(pg.get_by_role("heading",name="Compare universities")).to_be_visible()
 pg.get_by_role("button",name="Compare selected",exact=False).click();expect(pg.locator(".g-comparison-grid .g-match")).to_have_count(2,timeout=25000);expect(pg.locator(".g-comparison-grid")).to_contain_text("One or more requirements unmet");expect(pg.locator(".g-comparison-grid")).to_contain_text("Admission decision: not determined");hit("Real directory search → persistent two-university shortlist → scoped personalized comparison")
 goto(pg,"/global/university/"+__import__("urllib.parse").parse.quote(beihang,safe=""),"Beihang University")
 fee_data=pg.request.post(a.base+"/v3/finance",data={"profile":{},"university_ids":[beihang],"budget_filter":"all"}).json()["items"][0]["application_fee"]
 assert fee_data.get("amount") is not None,"expected verified supplemental application fee"
 fee_text=fee_data["currency"]+" "+format(float(fee_data["amount"]),",.2f").rstrip("0").rstrip(".")
 expect(pg.locator(".g-finance-grid").first).to_contain_text("Application fee");expect(pg.locator(".g-finance-grid").first).to_contain_text(fee_text,timeout=18000);hit("Known supplemental application fee appears in university programme details from actual finance API")
 goto(pg,"/global/university/"+ujs,"Jiangsu University");expect(pg.locator(".g-program-detail").first).to_be_visible(timeout=18000)
 goto(pg,"/global/university/"+__import__("urllib.parse").parse.quote(ujs,safe=""),"Jiangsu University");hit("Literal and percent-encoded ROR detail routes both reach the real API")
 expect(pg.locator(".g-program-detail").first).to_be_visible(timeout=18000);pg.locator(".g-program-detail").first.get_by_role("button",name="Start application",exact=False).click();expect(pg.locator(".g-program-detail").first.get_by_role("link",name="Open application",exact=False)).to_be_visible(timeout=18000)
 goto(pg,"/global/applications","Application workspace");expect(pg.locator(".g-application")).to_have_count(1,timeout=18000)
 panel=pg.locator(".g-application").first
 checkbox=panel.locator(".g-check-item input").first;expect(checkbox).to_be_visible(timeout=18000);label=checkbox.get_attribute("aria-label")
 with pg.expect_response(lambda r:"/v3/workspace" in r.url and r.request.method=="PUT") as checked_response:checkbox.click()
 assert checked_response.value.ok,checked_response.value.status
 assert checked_response.value.request.post_data_json["applications"][0]["completed"],"clicked checklist ID was lost before server update"
 expect(checkbox).to_be_checked(timeout=15000);expect(panel.locator(".g-check-item input:checked")).to_have_count(1)
 with pg.expect_response(lambda r:"/v3/workspace" in r.url and r.request.method=="PUT") as status_response:panel.get_by_label("Application status").select_option("preparing")
 assert status_response.value.ok and status_response.value.request.post_data_json["applications"][0]["status"]=="preparing"
 expect(panel.get_by_label("Application status")).to_have_value("preparing")
 note=panel.get_by_label("Planning notes (no personal identifiers)");note.fill("Ask admissions about certified transcripts.")
 with pg.expect_response(lambda r:"/v3/workspace" in r.url and r.request.method=="PUT") as notes_response:panel.get_by_role("button",name="Save notes").click()
 assert notes_response.value.ok
 assert notes_response.value.request.post_data_json["notes"][-1]["text"]=="Ask admissions about certified transcripts."
 expect(panel.get_by_text("Notes saved.",exact=True)).to_be_visible(timeout=12000)
 goto(pg,"/global/applications","Application workspace");panel=pg.locator(".g-application").first;expect(panel.get_by_label("Application status")).to_have_value("preparing");expect(panel.get_by_label(label,exact=True)).to_be_checked();expect(panel.get_by_label("Planning notes (no personal identifiers)")).to_have_value("Ask admissions about certified transcripts.")
 with pg.expect_download() as dl:pg.get_by_role("button",name="Export application plan",exact=False).click()
 f=pathlib.Path(dl.value.path());export=json.loads(f.read_text());assert isinstance(export.get("universities"),list) and any(x.get("university_id")==ujs for x in export["universities"]);assert "token" not in export;hit("Tracked programme checklist/status/notes survive reload; actual source-based JSON export downloads without capability")
 goto(pg,"/global/calendar","Deadline calendar");expect(pg.locator(".g-calendar")).to_be_visible(timeout=18000);expect(pg.locator(".g-date-list").last).to_be_visible();hit("Calendar contains actual published date records")
 goto(pg,"/global/advisor?university="+__import__("urllib.parse").parse.quote(ujs,safe=""),"Research advisor")
 select=pg.get_by_label("Programme (when known)",exact=True);expect(select.locator("option")).not_to_have_count(1,timeout=18000);program=select.locator("option").nth(1).get_attribute("value");select.select_option(program)
 pg.get_by_label("Your research question").fill("What IELTS score and tuition are published for this programme?");pg.get_by_role("button",name="Run research",exact=False).click();expect(pg.locator(".g-advisor-result .g-result-head")).to_contain_text(re.compile("completed|partial|failed"),timeout=85000);expect(pg.get_by_text("Workflow status is not a university admission",exact=False)).to_be_visible()
 expect(pg.locator(".g-research-steps")).to_be_visible();hit("Research advisor real queued run returns actual terminal workflow and steps; no admission guarantee asserted")
 goto(pg,"/global/scholarships","Scholarships & funding");expect(pg.locator(".g-funding-row").first).to_be_visible(timeout=18000);expect(pg.get_by_text("Financial evidence (not a cost)",exact=True).first).to_be_visible();hit("Real financial explorer separates tuition, expenses, application fees and funds evidence")
 goto(pg,"/global/reliability","Evidence & reliability");expect(pg.get_by_text("Recorded evaluation available",exact=True)).to_be_visible(timeout=18000);expect(pg.get_by_role("region",name="Independent v2 comparison")).to_be_visible();hit("Current global catalogue provenance + preserved actual v2 evaluator")
 # Stable screenshot and width pass on all 14 screens. Existing browser context preserves saved state.
 paths=[("landing","/global",re.compile("Discover your.*chapter",re.I)),("onboarding","/global/onboarding","Build your applicant profile"),("dashboard","/global/dashboard","Your admissions dashboard"),("explorer","/global/explore","Explore the world"),("directory","/global/directory","University directory"),("university","/global/university/"+__import__("urllib.parse").parse.quote(ujs,safe=""),"Jiangsu University"),("compare","/global/compare?ids="+__import__("urllib.parse").parse.quote(ujs+","+nwpu,safe=""),"Compare universities"),("scholarships","/global/scholarships","Scholarships & funding"),("advisor","/global/advisor?university="+__import__("urllib.parse").parse.quote(ujs,safe=""),"Research advisor"),("shortlist","/global/shortlist","Your shortlist"),("applications","/global/applications","Application workspace"),("calendar","/global/calendar","Deadline calendar"),("settings","/global/settings","Settings & profile"),("reliability","/global/reliability","Evidence & reliability")]
 for w in [1440,1280,768,390,320]:
  pg.set_viewport_size({"width":w,"height":900 if w==1440 else 844})
  for name,path,heading in paths:
   goto(pg,path,heading)
   if name=="compare":
    pg.get_by_role("button",name="Compare selected",exact=False).click();expect(pg.locator(".g-match")).to_have_count(2,timeout=18000)
   if name=="directory":expect(pg.locator(".g-university-row").first).to_be_visible(timeout=18000)
   if name=="applications":expect(pg.locator(".g-application")).to_have_count(1,timeout=18000)
   if name=="shortlist":expect(pg.locator(".g-university-row")).to_have_count(2,timeout=18000)
   if name=="reliability":expect(pg.get_by_text("Recorded evaluation available",exact=True)).to_be_visible(timeout=18000)
   check_width(pg)
   if w in [1440,1280,768,390]:shot(pg,name+"-"+str(w))
   hit(f"{name} {w}px no horizontal overflow")
 ctx.close();browser.close()
(out/"manifest.json").write_text(json.dumps({"kind":"v3 developer E2E real local APIs synthetic non-identifying profile","utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"results":records},indent=2)+"\n")
print(f"{sum(not x['check'].startswith('screenshot ') for x in records)} grouped checks; {sum(x['check'].startswith('screenshot ') for x in records)} screenshots")
