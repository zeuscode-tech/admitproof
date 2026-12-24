#!/usr/bin/env python3
"""V2 browser acceptance against real local FastAPI. Source-observation fixture mode is explicit."""
import argparse,json,os,pathlib,re,time,hashlib
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:4197");p.add_argument("--out",required=True);p.add_argument("--synthetic-source-observations",action="store_true");p.add_argument("--expect-evaluation",action="store_true");a=p.parse_args()
out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);records=[]
def hit(label,**extra):
 records.append({"check":label,"result":"pass",**extra});print("PASS",label,flush=True)
def shot(page,name):
 f=out/(name+".png");page.screenshot(path=str(f),animations="disabled");hit("screenshot "+name,kind="synthetic-source-observation" if a.synthetic_source_observations else "actual-local-fastapi",sha256=hashlib.sha256(f.read_bytes()).hexdigest())
def overflow(page):
 assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"horizontal overflow"
def goto(page):
 page.goto(a.base,wait_until="networkidle");expect(page.locator(".program")).to_have_count(5,timeout=20000);expect(page.locator(".preview-note").filter(has_text="Illustrative preview.")).to_have_count(0)
def expand(page,section):
 elem=page.get_by_text(section,exact=True).first
 elem.click()
def ask(page,q):
 panel=page.locator(".ask")
 if panel.count()==0:page.get_by_role("button",name="Ask",exact=True).click()
 page.get_by_label("Ask about the current catalog").fill(q)
 with page.expect_response(lambda r:"/v1/ask" in r.url and r.request.method=="POST") as response:
  panel.get_by_role("button",name="Ask",exact=True).click()
 assert response.value.ok,response.value.status
 return response.value.json()
def submit(page):
 with page.expect_response(lambda r:"/v1/compare" in r.url and r.request.method=="POST") as response:
  page.locator("#profile-fields").get_by_role("button",name=re.compile("Update comparison|Compare programs")).click()
 assert response.value.ok,response.value.status
 return response.value.request.post_data_json
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
 if not a.synthetic_source_observations:
  # Viewport coverage against the real catalog, including all extended form controls.
  for w in (1440,1280,768,390,320):
   pg=browser.new_page(viewport={"width":w,"height":960 if w>=768 else 844})
   goto(pg);overflow(pg);shot(pg,"catalog-v2-"+str(w))
   if w<=768 and pg.locator(".profile-head").get_attribute("aria-expanded")=="false":pg.locator(".profile-head").click()
   for t in ["Bank evidence","Alternative routes & timing"]:
    pg.locator(".profile-option summary").filter(has_text=t).first.click()
   pg.locator(".profile-option summary").filter(has_text="CSCA scores").click()
   overflow(pg);expect(pg.get_by_label("Financial evidence document")).to_be_visible();expect(pg.get_by_label("CSCA mathematics score")).to_be_visible()
   if w in (1440,390):
    pg.get_by_label("Financial evidence document").scroll_into_view_if_needed();shot(pg,"expanded-profile-"+str(w))
   hit(f"{w}px actual catalog and extended profile; no horizontal overflow")
   pg.close()
  page=browser.new_page(viewport={"width":1440,"height":960})
  goto(page)
  # Select reviewed universities and preserve old snapshot until submission.
  page.locator("#program-select summary").click();page.get_by_role("button",name="Deselect all").click()
  expect(page.locator("#profile-fields .primary")).to_be_disabled()
  page.locator("#program-select").get_by_role("checkbox",name="Jiangsu University",exact=True).check()
  page.locator("#program-select").get_by_role("checkbox",name="Northwestern Polytechnical University",exact=True).check()
  expect(page.get_by_text("Profile edited.",exact=False)).to_be_visible()
  expect(page.locator(".program")).to_have_count(5)
  page.get_by_text("Component scores",exact=True).click()
  for k,v in {"listening":"6","reading":"5","writing":"6","speaking":"6"}.items():page.get_by_label("IELTS "+k,exact=True).fill(v)
  page.locator(".subject-group").get_by_role("checkbox",name="mathematics",exact=True).check()
  page.locator(".subject-group").get_by_role("checkbox",name="physics",exact=True).check()
  page.get_by_text("CSCA scores, exam language & official report",exact=True).click()
  page.get_by_label("CSCA mathematics score").fill("0");page.get_by_label("CSCA physics score").fill("81")
  page.get_by_label("CSCA exam language").select_option("en");page.get_by_label("Official CSCA score report available").select_option("no")
  page.locator(".profile-option summary").filter(has_text="Bank evidence").click()
  page.get_by_label("Financial evidence document").select_option("applicant_bank_statements")
  page.get_by_label("Financial evidence balance").fill("5000");page.get_by_label("Evidence currency").select_option("USD")
  page.get_by_label("Months of statement coverage").fill("3");page.get_by_label("Guarantor letter available").select_option("no")
  page.get_by_text("Alternative routes & timing",exact=True).click();page.get_by_label("Alternative language evidence").select_option("all_high_school_courses_english");page.get_by_label("University approval, as reported").select_option("pending")
  page.get_by_label("Application stage").select_option("preliminary_screening");page.get_by_label("Evaluate published dates as of").fill("2027-02-15")
  page.get_by_role("checkbox",name="SAT",exact=True).check()
  req=submit(page)
  expected=["ujs-cst","nwpu-cst"];assert set(req["program_ids"])==set(expected)
  assert req["profile"]["csca_scores"]=={"mathematics":0,"physics":81};assert req["profile"]["csca_official_report"] is False;assert req["profile"]["csca_exam_language"]=="en"
  assert req["profile"]["financial_evidence"]=={"document":"applicant_bank_statements","balance":{"amount":"5000","currency":"USD"},"months_covered":3,"guarantor_letter":False}
  assert req["profile"]["institution_approval"]=="pending" and req["profile"]["application_stage"]=="preliminary_screening" and req["profile"]["as_of"]=="2027-02-15"
  expect(page.locator(".program")).to_have_count(2)
  hit("Real compare request contains selected IDs, CSCA zero score and report/language, bank evidence balance/period/guarantor, alternate route and dates without merging tuition")
  page.get_by_role("button",name="Northwestern Polytechnical University",exact=False).first.click()
  r=page.locator(".program.open")
  expect(r.locator('[data-facet="ielts"]')).to_contain_text("One or more checks not met")
  expect(r.locator('[data-facet="ielts"]')).to_contain_text("reading")
  expect(r.locator('[data-facet="bank_evidence"]')).to_contain_text("Balance sufficient; statement period too short")
  expect(r.locator('[data-facet="annual_tuition"]')).to_contain_text("Stated annual tuition fits budget")
  expect(r.locator('[data-facet="csca"]')).to_contain_text("mathematics");expect(r.locator('[data-facet="csca"]')).to_contain_text("physics")
  expect(r.locator('[data-facet="admission"]')).to_contain_text("Not determined")
  r.locator('[data-facet="bank_evidence"]').scroll_into_view_if_needed();shot(page,"personalized-bank-period")
  hit("Personalized facets actually rendered: failed reading band, separate annual tuition, bank period failure, CSCA papers, admission not determined")
  # Agent planner chooses one named university without changing form selection.
  response=ask(page,"Jiangsu University: IELTS, tuition and bank statements")
  assert response["plan"]["program_ids"]==["ujs-cst"]
  assert set(["language","fees","funds"])<=set(response["intents"])
  expect(page.locator(".program")).to_have_count(1)
  expect(page.locator(".plan-box")).to_contain_text("language");expect(page.locator(".plan-box")).to_contain_text("fees")
  page.locator(".agent-workflow").scroll_into_view_if_needed();shot(page,"named-multi-intent-plan")
  page.locator(".answer-panel summary").click();expect(page.locator(".answer-panel .issue").first).to_be_visible()
  page.locator(".answer-panel").get_by_role("button",name="Inspect statement evidence",exact=False).first.click();expect(page.get_by_role("dialog")).to_be_visible();page.keyboard.press("Escape")
  page.locator(".answer-panel summary").click()
  page.locator(".trace-panel>summary").click();expect(page.get_by_role("region",name="Actual Future AGI trace")).to_be_visible()
  page.locator(".span>summary").first.click();expect(page.locator(".span pre").first).to_contain_text("future_agi_local_guard");page.locator(".span").first.scroll_into_view_if_needed();shot(page,"actual-future-agi-trace")
  hit("Named multi-intent plan and grounded answer inspect evidence and real local FITracer span events")
  page.locator(".trace-panel>summary").click()
  # Named university outside selection and conflicting profile both yield no results.
  response=ask(page,"Shanghai Jiao Tong University scholarship");assert response["clarification"]["code"]=="university_selection_conflict";expect(page.locator(".clarify")).to_contain_text("outside your selected programs");expect(page.locator(".program")).to_have_count(0)
  resp=ask(page,"My IELTS is 7.0. What IELTS score do I need for Jiangsu University?");assert resp["clarification"]["code"]=="question_profile_conflict";expect(page.locator(".clarify")).to_contain_text("different information");expect(page.locator(".program")).to_have_count(0);expect(page.get_by_label("IELTS overall",exact=False)).to_have_value("6.0");page.locator(".clarify").scroll_into_view_if_needed();shot(page,"question-profile-conflict")
  hit("Named outside selection + contradictory question return clarification and no result; no profile overwrite")
  page.locator("#program-select").get_by_role("button",name="Select all",exact=True).click();submit(page)
  expect(page.locator(".program")).to_have_count(5)
  page.get_by_role("button",name="Jiangsu University",exact=False).first.click()
  expect(page.locator(".program.open .source-issues")).to_contain_text("potential stale example")
  expect(page.locator(".program.open .source-issues")).to_contain_text("September 2026")
  page.locator(".program.open .source-issues").scroll_into_view_if_needed();shot(page,"stale-source-context")
  hit("Real Jiangsu stale passport example and intake-uncertain CSCA cutoff surfaced with confirmation action")
  page.get_by_role("button",name="Shanghai Jiao Tong University",exact=False).first.click();r=page.locator(".program.open")
  expect(r.locator('[data-facet="scholarship_amount"]')).to_contain_text("Conflicting official figures");expect(r.locator('[data-facet="scholarship_amount"]')).to_contain_text("1,000");expect(r.locator('[data-facet="scholarship_amount"]')).to_contain_text("1,100")
  expect(r.locator('[data-facet="scholarship_selection"]')).to_contain_text("Not determined")
  r.locator('[data-facet="scholarship_amount"] .proof-btn').click();expect(page.locator("dialog .source")).to_have_count(3);shot(page,"official-conflict-source-v2");page.keyboard.press("Escape")
  hit("Known scholarship conflict retains both figures and all official locators; selection never promised")
  page.get_by_label("Financial evidence document").select_option("")
  page.locator("#profile-fields .primary").click();expect(page.get_by_role("region",name="Program comparison").get_by_role("alert")).to_contain_text("Select the financial evidence document type");expect(page.locator(".program")).to_have_count(5)
  hit("Invalid funds update blocks new request and clearly retains previous results")
  page.close()
  # Evaluation, registry and no current factual-freshness claim.
  page=browser.new_page(viewport={"width":1440,"height":960});goto(page);page.get_by_role("button",name="Reliability",exact=True).click()
  if a.expect_evaluation:
   expect(page.get_by_text("Recorded evaluation available",exact=True)).to_be_visible()
   expect(page.get_by_text("Guard controls blocked",exact=True)).to_be_visible()
   comp=page.get_by_role("region",name="Independent v2 comparison");expect(comp).to_be_visible(timeout=20000)
   measured=page.request.get(a.base+"/v1/reliability").json()["independent_v2"];assert measured["status"]=="measured"
   bp,cp=measured["baseline"],measured["candidate"];expect(comp.locator(".comparison-stats article").nth(0)).to_contain_text(f"{bp['cases_passed']} / {bp['cases_total']}");expect(comp.locator(".comparison-stats article").nth(1)).to_contain_text(f"{cp['cases_passed']} / {cp['cases_total']}");expect(comp.locator(".check-table-row").filter(has_text="typed")).to_contain_text(str(cp["checks_by_group"]["typed_passed"])+"/"+str(cp["checks_by_group"]["typed_total"]))
   comp.locator(".repair-case").first.get_by_text("Inspect the baseline’s actual failed assertions",exact=False).click();expect(comp.locator(".repair-case .assertion-list").first).to_be_visible();comp.locator(".repair-case").first.get_by_text("Inspect the candidate’s recorded evaluator assertions",exact=False).click();expect(comp.locator(".repair-case .assertion-list .assert-pass").first).to_be_visible()
   comp.scroll_into_view_if_needed();shot(page,"reliability-v2")
   hit("Exact measured evaluation record displayed")
  expect(page.get_by_role("heading",name="Official source register")).to_be_visible()
  cards=page.locator(".source-register .facet-card");assert cards.count()>0
  expect(cards.first).to_contain_text("Factual freshness");expect(cards.first).to_contain_text("Not assessed")
  page.get_by_role("heading",name="Official source register").scroll_into_view_if_needed();shot(page,"source-register")
  hit("Official source register from actual API; reachability never implies factual freshness",source_count=cards.count());page.close()
 else:
  page=browser.new_page(viewport={"width":1440,"height":960});goto(page);page.get_by_role("button",name="Reliability",exact=True).click()
  for state in ("changed","unavailable"):
   card=page.locator(f'[data-source-state="{state}"]').first
   expect(card).to_be_visible();expect(card).to_contain_text("Synthetic test observation");expect(card).to_contain_text("Not assessed")
   card.scroll_into_view_if_needed();shot(page,"synthetic-observation-"+state)
  hit("Actual local API serving separately labeled synthetic changed and unavailable observation records, no current-fact claim");page.close()
 browser.close()
(out/"manifest-v2.json").write_text(json.dumps({"kind":"frontend-browser-v2","synthetic_source_observations":a.synthetic_source_observations,"timestamp_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"results":records},indent=2)+"\n")
print(f"{sum(1 for r in records if not r['check'].startswith('screenshot '))} behavioral records, {sum(1 for r in records if r['check'].startswith('screenshot '))} screenshots")
