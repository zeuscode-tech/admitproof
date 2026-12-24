#!/usr/bin/env python3
"""Record a continuous real browser demo (no interpolated or fictional UI).
Start production Next and FastAPI with the reviewed catalog + actual measured evaluation.
English captions are a separate timeline; rendered onto a padded video by ffmpeg.
"""
import argparse
from pathlib import Path
import json
import os
import re
import time
from playwright.sync_api import sync_playwright, expect
P=argparse.ArgumentParser()
P.add_argument("--base",required=True)
P.add_argument("--out",required=True)
P.add_argument("--quick",action="store_true",help="short rehearsal only; not contest video")
A=P.parse_args()
out=Path(A.out);out.mkdir(parents=True,exist_ok=True)
segments=[]
def timestamp(s):
    msec=max(0,int(s*1000))
    h,msec=divmod(msec,3600000); m,msec=divmod(msec,60000); sec,msec=divmod(msec,1000)
    return f"{h:02}:{m:02}:{sec:02},{msec:03}"
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM","/usr/bin/chromium"),headless=True,
      args=["--no-sandbox","--disable-dev-shm-usage"])
    ctx=browser.new_context(viewport={"width":1440,"height":900},device_scale_factor=1,
      record_video_dir=str(out),record_video_size={"width":1440,"height":900})
    page=ctx.new_page()
    start=time.monotonic()
    def say(text,seconds=10):
        t=time.monotonic()-start
        page.wait_for_timeout(1000 if A.quick else int(seconds*850))
        segments.append({"start":t,"end":time.monotonic()-start,"caption":text})
        print("captured",text,flush=True)
    def view(loc):
        loc.scroll_into_view_if_needed()
        expect(loc).to_be_visible()
    def program(name):
        p=page.get_by_role("button",name=re.compile(name,re.I)).filter(has=page.locator(".program-name")).first
        if p.count()==0:p=page.locator(".program-head").filter(has_text=re.compile(name,re.I)).first
        if p.get_attribute("aria-expanded")!="true":p.click()
        return page.locator(".program.open")
    def ask(text):
        toggle=page.locator(".follow-btn")
        if toggle.get_attribute("aria-expanded")!="true":toggle.click()
        q=page.get_by_label("Ask about the current catalog")
        q.fill(text)
        page.locator(".ask").get_by_role("button",name="Ask",exact=True).click()
        expect(page.get_by_text("Follow-up:",exact=False)).to_be_visible(timeout=20000)
        expect(page.get_by_role("region",name="Program comparison")).to_have_attribute("aria-busy","false",timeout=20000)
    page.goto(A.base,wait_until="networkidle")
    expect(page.locator(".program")).to_have_count(5,timeout=20000)
    expect(page.locator(".preview-note")).to_have_count(0)
    say("AdmitProof: one evidence-first desk for five reviewed Fall 2027 CS programmes. Synthetic applicant, real local API.",10)
    panel=program("Jiangsu University")
    strict=panel.locator(".criterion").filter(has=page.get_by_role("heading",name="IELTS overall",exact=True))
    view(strict);expect(strict).to_contain_text("IELTS > 6.0 overall")
    say("IELTS 6.0 does not meet Jiangsu's strict greater-than-6.0 threshold. A minimum is not an admission guarantee.",13)
    strict.get_by_role("button",name="Inspect sources for IELTS overall",exact=True).click()
    expect(page.get_by_role("dialog")).to_be_visible()
    say("Every material conclusion opens the reviewed official source, locator, scope and observation status.",10)
    page.keyboard.press("Escape")
    tuition=panel.locator(".criterion").filter(has=page.get_by_role("heading",name="Tuition (not proof of funds)",exact=True))
    view(tuition);expect(tuition).to_contain_text("CNY 20,000")
    say("Annual tuition is CNY 20,000. The tuition budget excludes living costs and other fees.",7)
    funds=panel.locator(".criterion").filter(has=page.get_by_role("heading",name="Bank funds (not tuition)",exact=True))
    view(funds);expect(funds).to_contain_text("USD 5,000")
    say("Recommended USD 5,000 financial evidence is a separate documented requirement, not a charge.",7)
    page.locator(".profile-head").scroll_into_view_if_needed()
    if page.locator(".profile-head").get_attribute("aria-expanded")!="true":page.locator(".profile-head").click()
    page.get_by_text("CSCA scores, exam language & official report",exact=True).click()
    page.get_by_label("CSCA mathematics score").fill("75")
    page.get_by_label("CSCA exam language").select_option("en")
    page.get_by_label("Official CSCA score report available").select_option("no")
    view(page.get_by_label("CSCA exam language"))
    say("Add CSCA score, exam language and report availability. Missing or unpublished requirements remain unknown.",10)
    page.locator("#profile-fields summary").filter(has_text="Bank evidence").first.click()
    page.get_by_label("Financial evidence document").select_option("sponsor_bank_statements")
    page.get_by_label("Financial evidence balance").fill("4999")
    page.get_by_label("Months of statement coverage").fill("6")
    page.get_by_label("Guarantor letter available").select_option("no")
    view(page.get_by_label("Guarantor letter available"))
    say("Enter a synthetic six-month USD 4,999 statement, not actual documents or personal information.",10)
    page.locator(".profile .primary, #profile-fields .primary").first.click()
    expect(page.get_by_role("region",name="Program comparison")).to_have_attribute("aria-busy","false",timeout=20000)
    panel=program("Northwestern Polytechnical University")
    view(panel.locator('[data-facet="bank_evidence"]'))
    say("Personalized findings inspect bank evidence, required statement coverage and missing conditions separately from tuition.",10)
    ask("For Jiangsu University, my IELTS is 7.5. Is this score enough?")
    clarify=page.get_by_text("Clarification needed",exact=True)
    view(clarify)
    say("Correction: the question says IELTS 7.5 but the submitted profile says 6.0. The agent stops and requests clarification.",13)
    ask("For Shanghai Jiao Tong University what is the first-class scholarship accommodation subsidy and how much deposit proof of funds is required?")
    expect(page.locator(".program")).to_have_count(1,timeout=20000)
    view(page.get_by_text("AGENT PLAN",exact=True))
    say("A corrected, multi-intent question selects SJTU and plans scholarship plus financial-evidence checks.",10)
    panel=program("Shanghai Jiao Tong")
    conflict=panel.locator(".criterion").filter(has=page.get_by_role("heading",name="Scholarship amount (not guaranteed)",exact=True))
    view(conflict);expect(conflict).to_contain_text("1,000");expect(conflict).to_contain_text("1,100")
    conflict.get_by_role("button",name="Inspect sources",exact=False).click()
    expect(page.get_by_role("dialog")).to_be_visible()
    say("Two official locators disagree: CNY 1,000 and 1,100 per month. No amount is chosen and no award is promised.",13)
    page.keyboard.press("Escape")
    trace=page.get_by_text("Inspect run steps",exact=False).first
    view(trace);trace.click()
    view(page.get_by_text("Future AGI instrumentation",exact=True))
    say("Live run steps and genuine local FITracer events are inspectable. This is not a hosted trace receipt.",12)
    page.get_by_role("button",name="Reliability",exact=True).click()
    expect(page.get_by_text("Recorded evaluation available",exact=True)).to_be_visible(timeout=20000)
    # Current release includes actual independently measured comparison, never a hardcoded count.
    baseline=page.get_by_text(re.compile(r"22\s*/\s*48|22\s+of\s+48")).first
    view(baseline)
    say("Same frozen 48-case oracle: baseline 22/48; candidate 48/48, 525/525 evaluator assertions. Not a general hallucination metric.",12)
    repair=page.locator(".repair-case").filter(has_text="V2-13").first
    view(repair)
    repair.get_by_text("Inspect the baseline’s actual failed assertions",exact=False).click()
    view(repair.locator(".assertion-list li:visible").first)
    say("A reproducible failure: old routing omitted the subsidy conflict. Inspect the evaluator’s real expected and actual values.",8)
    repair.get_by_text("Inspect the baseline’s actual failed assertions",exact=False).click()
    repair.get_by_text("Inspect the candidate’s recorded evaluator assertions",exact=False).click()
    view(repair.locator(".assertion-list li:visible").first)
    say("The corrected agent passes that same case without modifying the oracle or the approved university facts.",8)
    source=page.get_by_role("heading",name="Official source register",exact=True)
    view(source)
    say("Actual operator source checks are separate from synthetic controls. DNS failed here; factual freshness is not asserted. No paid calls.",12)
    ctx.close(); video=Path(page.video.path())
    browser.close()
    srt="\n\n".join(f"{i+1}\n{timestamp(x['start'])} --> {timestamp(x['end'])}\n{x['caption']}" for i,x in enumerate(segments))+"\n"
    (out/"captions.srt").write_text(srt)
    (out/"timeline.json").write_text(json.dumps({"video":video.name,"continuous_real_browser_recording":True,"rehearsal":A.quick,"segments":segments},indent=2)+"\n")
    print(video)
