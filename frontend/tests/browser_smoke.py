#!/usr/bin/env python3
"""Actual Chromium UI interactions on locally served Next.js; no external account/traffic.
Preview checks use explicitly fictional admissions passages. The contract checks intercept only v1.
For actual FastAPI integration, use --live. Never count these as an agent reliability result."""
import argparse,json,os,pathlib,time,hashlib
from playwright.sync_api import sync_playwright,expect
P=argparse.ArgumentParser()
P.add_argument("--base",default="http://127.0.0.1:4197")
P.add_argument("--out",default="/tmp/admitproof-ui-smoke")
P.add_argument("--live",action="store_true")
A=P.parse_args()
OUT=pathlib.Path(A.out);OUT.mkdir(parents=True,exist_ok=True)
records=[]
def hit(label,**extra):
 records.append({"check":label,"result":"pass",**extra});print("PASS",label,flush=True)
def shot(page,name,kind):
 file=OUT/(name+".png");page.screenshot(path=str(file),full_page=False,animations="disabled"); hit("screenshot "+name,kind=kind,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
def in_view(page):
 bounds=page.evaluate("""()=>({width:document.documentElement.scrollWidth,viewport:innerWidth,overflow:[...document.querySelectorAll('body *')].map(e=>({tag:e.tagName,cls:typeof e.className==='string'?e.className:'',right:e.getBoundingClientRect().right,left:e.getBoundingClientRect().left})).filter(e=>e.right>innerWidth+1||e.left< -1).slice(0,12)})""")
 assert bounds["width"]<=bounds["viewport"]+1, f"unexpected horizontal page overflow: {bounds}"
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
 for w in (1440,1280,768,390,320):
  page=browser.new_page(viewport={"width":w,"height":900 if w>=768 else 844},device_scale_factor=1)
  page.goto(A.base+"/preview",wait_until="networkidle");expect(page.get_by_role("heading",name="Program ledger")).to_be_visible();expect(page.locator(".program")).to_have_count(5);in_view(page);hit(f"{w}px fictional ledger / 5 rows / no overflow")
  expect(page.get_by_text("Illustrative preview.",exact=True)).to_be_visible()
  if w==390:expect(page.locator(".profile-head")).to_have_attribute("aria-expanded","false")
  shot(page,"preview-"+str(w),"fictional-preview")
  page.get_by_role("button",name="Aster School of Computing",exact=False).click();b=page.get_by_role("button",name="Inspect sources for English test").first;b.click();expect(page.get_by_role("dialog")).to_be_visible();expect(page.get_by_text("Fictional source",exact=True)).to_be_visible();in_view(page)
  if w in (390,1440):shot(page,"source-"+str(w),"fictional-preview")
  page.keyboard.press("Tab");page.keyboard.press("Escape");expect(page.get_by_role("dialog")).to_have_count(0);expect(b).to_be_focused();hit(f"{w}px source inspector Escape and focus return")
  page.close()
 # Linux fallback font widths used to overflow the unwrappable header at 320px.
 # Keep the exact default-width regression above; stress intrinsic widths separately.
 for w,font in ((320,"DejaVu Sans"),(320,"DejaVu Sans Mono"),(280,"DejaVu Sans Mono")):
  page=browser.new_page(viewport={"width":w,"height":844},device_scale_factor=1)
  page.goto(A.base+"/preview",wait_until="networkidle")
  page.add_style_tag(content=f'body{{font-family:"{font}",monospace;}}')
  expect(page.get_by_role("heading",name="Program ledger")).to_be_visible()
  in_view(page)
  expect(page.get_by_role("navigation",name="Workspace views").get_by_role("button",name="Compare",exact=True)).to_be_visible()
  nav=page.get_by_role("navigation",name="Workspace views").get_by_role("button",name="Reliability",exact=True)
  expect(nav).to_be_visible()
  assert nav.evaluate("(el)=>el.getBoundingClientRect().right<=innerWidth+1"), "navigation clipped at narrow fallback-font viewport"
  nav.click();expect(page.get_by_text("No evaluation in this interface example")).to_be_visible();in_view(page)
  hit(f"{w}px {font} fallback-font header and reliability navigation / no overflow");page.close()
 page=browser.new_page(viewport={"width":1280,"height":900})
 page.goto(A.base+"/preview",wait_until="networkidle");page.get_by_role("button",name="Aster School of Computing",exact=False).click();expect(page.locator(".program.open").get_by_text("Not met",exact=True).first).to_be_visible()
 page.get_by_label("IELTS overall",exact=False).fill("6.5")
 expect(page.get_by_text("Profile edited.",exact=False)).to_be_visible()
 page.get_by_role("button",name="Update comparison").click()
 expect(page.locator(".program.open").get_by_text("Minimum met",exact=True).first).to_be_visible()
 expect(page.locator(".program.open .criterion").get_by_text("CNY 20,000 · academic year",exact=True)).to_be_visible();hit("one-field change recomputes strict language, preserves annual tuition")
 page.get_by_role("button",name="Unmet checks",exact=False).click();expect(page.locator(".program")).to_have_count(3)
 page.get_by_role("button",name="All",exact=False).filter(has_text="5").first.click()
 page.get_by_role("button",name="Cedar Engineering School",exact=False).click()
 page.get_by_role("button",name="Inspect sources for Housing allowance").click()
 expect(page.locator("dialog .source")).to_have_count(2);page.keyboard.press("Escape");hit("filters and two-locator source conflict")
 page.get_by_role("button",name="Reliability",exact=True).click();expect(page.get_by_text("No evaluation in this interface example")).to_be_visible();expect(page.locator(".stats")).to_have_count(0);hit("no invented evaluation result on preview")
 page.close()
 page=browser.new_page();page.route("**/v1/programs",lambda r:r.fulfill(status=503,content_type="application/json",body='{"detail":"test outage"}'));page.goto(A.base,wait_until="networkidle");expect(page.get_by_role("region",name="Program comparison").get_by_role("alert")).to_contain_text("HTTP 503");expect(page.locator(".program")).to_have_count(0);expect(page.get_by_role("link",name="Open labeled UI example")).to_be_visible();hit("injected catalog outage: no fake results; explicit preview only");page.close()
 if A.live:
  page=browser.new_page(viewport={"width":1280,"height":900});page.goto(A.base,wait_until="networkidle");expect(page.locator(".program")).to_have_count(5,timeout=20000);expect(page.locator(".preview-note")).to_have_count(0);in_view(page)
  for w in (1440,1280,768,390):
   pg=browser.new_page(viewport={"width":w,"height":900 if w>=768 else 844});pg.goto(A.base,wait_until="networkidle");expect(pg.locator(".program")).to_have_count(5);in_view(pg);shot(pg,"catalog-live-"+str(w),"live-local-catalog");pg.close()
  page.get_by_role("button",name="Jiangsu University",exact=False).first.click()
  first=page.locator(".program.open");expect(first).to_contain_text("Jiangsu");expect(first.get_by_text("IELTS > 6.0 overall",exact=True)).to_be_visible()
  funds=first.locator(".criterion").filter(has=page.get_by_role("heading",name="Bank funds (not tuition)",exact=True));tuition=first.locator(".criterion").filter(has=page.get_by_role("heading",name="Tuition (not proof of funds)",exact=True));expect(funds).to_contain_text("USD 5,000");expect(funds).to_contain_text("recommended");expect(tuition).to_contain_text("CNY 20,000");expect(tuition).to_contain_text("Within tuition budget")
  first.get_by_role("button",name="Inspect sources for IELTS overall",exact=True).click();expect(page.locator("dialog .source-link").first).to_have_attribute("href",__import__("re").compile(r"https://oec\.ujs\.edu\.cn/"));shot(page,"jiangsu-ielts-source","live-local-catalog");page.keyboard.press("Escape");hit("real Jiangsu 6.0 fails strict IELTS route; tuition and recommended financial evidence separated")
  page.get_by_role("button",name="Northwestern Polytechnical University",exact=False).first.click()
  panel=page.locator(".program.open");expect(panel.get_by_text("IELTS ≥ 6.0 overall",exact=True)).to_be_visible();expect(panel.get_by_text("IELTS ≥ 5.5 in each specified band",exact=True)).to_be_visible()
  sec=panel.locator(".criterion").filter(has=page.get_by_role("heading",name="IELTS component minimum",exact=True));expect(sec).to_contain_text("Needs information");hit("real NWPU equality meets overall; missing component values remain unknown")
  page.get_by_role("button",name="Shanghai Jiao Tong",exact=False).first.click()
  curr=page.locator(".program.open");con=curr.locator(".criterion").filter(has=page.get_by_role("heading",name="Scholarship amount (not guaranteed)",exact=True));expect(con).to_contain_text("Sources disagree");expect(con).to_contain_text("1,000");expect(con).to_contain_text("1,100");con.get_by_role("button",name="Inspect sources",exact=False).click();expect(page.locator("dialog .source").first).to_be_visible();assert page.locator("dialog .source").count()>=2;shot(page,"sjtu-official-conflict","live-local-catalog");page.keyboard.press("Escape");hit("Shanghai Jiao Tong: real conflicting housing amounts and both source locators")
  page.get_by_role("button",name="Ask",exact=True).click();page.get_by_label("Ask about the current catalog").fill("Is proof of funds the same as tuition?");page.locator(".ask").get_by_role("button",name="Ask",exact=True).click();expect(page.get_by_text("Follow-up:",exact=False)).to_be_visible();expect(page.locator(".program")).to_have_count(5);page.get_by_role("button",name="Jiangsu University",exact=False).first.click();expect(page.locator(".program.open .criterion").filter(has=page.get_by_role("heading",name="Bank funds (not tuition)",exact=True))).to_have_count(1);expect(page.locator(".program.open .criterion").filter(has=page.get_by_role("heading",name="Tuition (not proof of funds)",exact=True))).to_have_count(1);hit("follow-up retains separate tuition and bank criteria; multi-intent may add application fees and required documents")
  page.get_by_label("Ask about the current catalog").fill("Zorp blorth flarm");page.locator(".ask").get_by_role("button",name="Ask",exact=True).click();expect(page.get_by_text("Are you asking about language",exact=False)).to_be_visible();hit("unknown follow-up returns backend clarification; not an empty fake result")
  page.get_by_role("button",name="Reliability",exact=True).click();expect(page.get_by_text("Recorded evaluation available",exact=True)).to_be_visible();expect(page.locator(".engine-record").get_by_text("Future AGI Agent Learning Kit",exact=False)).to_be_visible();expect(page.get_by_text("Guard controls blocked",exact=True)).to_be_visible();shot(page,"measured-futureagi","measured-local-qa");hit("actual stored Future AGI evaluation rendered including guard controls and scope limitation");page.close()
 browser.close()
(OUT/"manifest.json").write_text(json.dumps({"kind":"frontend-browser-smoke","live_backend_checked":A.live,"timestamp_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"results":records},indent=2)+"\n")
print(f"{len(records)} assertions/artifacts recorded; not an admissions or Future AGI metric.")
