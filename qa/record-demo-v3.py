#!/usr/bin/env python3
"""Real v3 browser capture; no API mocks, UI injections, fabricated metrics or private data.

Supply a production Next URL connected to the combined FastAPI app, the measured
legacy evaluator reports and a compiled real world catalog. An isolated synthetic
browser creates, refreshes, exports and deletes its own anonymous workspace.
Raw video/MP4/timeline belong in an external private directory, never in Git.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import textwrap
import time
from playwright.sync_api import sync_playwright, expect

P=argparse.ArgumentParser()
P.add_argument("--base",required=True)
P.add_argument("--out",required=True)
P.add_argument("--quick",action="store_true",help="Short selector rehearsal; not a contest recording.")
P.add_argument("--build-id",default=None,help="Actual Next production build identifier.")
P.add_argument("--chromium",default=os.environ.get("CHROMIUM","/tmp/ap-v2-chrome/chromium"))
A=P.parse_args()
OUT=Path(A.out).resolve();OUT.mkdir(parents=True,exist_ok=True)
WIDTH,HEIGHT=1440,900
captions=[]
measurement={}
anchor=0.0

def command(args):
    return subprocess.check_output(args,text=True).strip()

def sec(v):
    milliseconds=max(0,round(v*1000));s,ms=divmod(milliseconds,1000);m,s=divmod(s,60);h,m=divmod(m,60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def nav(path):
    page.goto(A.base.rstrip("/")+path,wait_until="domcontentloaded")
    page.locator(".g-content, .g-landing").first.wait_for(timeout=20000)

def view(element,center=True):
    expect(element).to_be_visible(timeout=25000)
    if center:
        element.evaluate("(e) => e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})")
    page.wait_for_timeout(250)

def scene(text,focus=None,hold=8):
    global anchor
    if focus is not None:view(focus)
    at=time.monotonic()-started
    if A.quick:page.screenshot(path=str(OUT/f"scene-{len(captions)+1:02d}.png"))
    page.wait_for_timeout(1000 if A.quick else hold*1000)
    end=time.monotonic()-started
    # Preserve real screen frames; omit prolonged wait/navigation time between
    # scenes, never accelerate or fabricate UI. Transition tail remains visible.
    begin=max(anchor,at-3.0)
    captions.append({"raw_start":begin,"shown_at":at,"raw_end":end,"caption":text})
    anchor=end
    print("captured:",text,flush=True)

def response_json(action,method,path):
    with page.expect_response(lambda r:r.url.split("?")[0].endswith(path) and r.request.method==method,timeout=25000) as hit:
        action()
    r=hit.value
    assert r.ok, f"Unexpected {method} {path} HTTP {r.status}"
    return r.json() if r.status!=204 else None

def search_save(name):
    field=page.get_by_label("Search universities")
    field.fill(name);page.get_by_role("button",name="Search",exact=True).click()
    row=page.locator(".g-university-row").filter(has=page.get_by_role("link",name=name,exact=True)).first
    view(row,center=False)
    button=row.get_by_role("button",name="Save university "+name,exact=True)
    response_json(button.click,"PUT","/v3/workspace")
    expect(row.get_by_role("button",name="Remove university "+name,exact=True)).to_be_visible()
    return row

def run_and_wait(question):
    field=page.get_by_label("Your research question")
    field.fill(question)
    create=response_json(page.get_by_role("button",name="Run research",exact=True).click,"POST","/v3/research/jobs")
    # Actual bounded asynchronous browser polling, with no job capability printed.
    expect(page.get_by_role("button",name="Run research",exact=True)).to_be_enabled(timeout=95000)
    response=page.request.get(A.base.rstrip("/") + "/v3/research/jobs/" + create["job_id"])
    assert response.ok
    job=response.json()
    assert job["status"] in ("completed","partial","failed")
    return job

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=A.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
    ctx=browser.new_context(viewport={"width":WIDTH,"height":HEIGHT},device_scale_factor=1,
                            record_video_dir=str(OUT),record_video_size={"width":WIDTH,"height":HEIGHT})
    page=ctx.new_page()
    started=time.monotonic()
    nav("/global")
    # The backend, not a caption, supplies the catalogue counts.
    catalog=page.request.get(A.base.rstrip("/")+"/v3/catalog").json()
    assert catalog["total"]==1000 and catalog["supplementary_total"]==53
    expect(page.locator(".g-landing-stats")).to_contain_text("1,000")
    expect(page.locator(".g-landing-stats")).to_contain_text("53")
    measurement["ranked"]=catalog["total"];measurement["supplements"]=catalog["supplementary_total"]
    measurement["catalog_sha256"]=catalog.get("catalog_sha256")
    scene("International applicants face fragmented official websites. AdmitProof connects discovery, verified evidence and personal planning.",hold=8)

    page.get_by_role("link",name="Explore",exact=True).click()
    expect(page.get_by_role("heading",name="Explore the world",exact=True)).to_be_visible()
    expect(page.locator(".g-explorer-layout")).to_contain_text("1,000")
    expect(page.locator(".g-explorer-layout")).to_contain_text("53")
    scene("Explore 1,000 research-ranked universities and 53 separately labelled country supplements. Indexing is not verified admission eligibility.",page.locator(".g-map-panel"),hold=8)

    nav("/global/onboarding")
    page.get_by_role("button",name="Use sample applicant (synthetic)",exact=True).click()
    for _ in range(3):page.get_by_role("button",name="Continue",exact=True).click()
    expect(page.get_by_label("Annual tuition budget")).to_have_value("26000")
    scene("Use a synthetic applicant: vocational background, computer science bachelor's, 2027 autumn, IELTS 6.0 and CNY 26,000 annual tuition budget.",
          page.locator(".g-profile-form"),hold=8)
    response_json(page.get_by_role("button",name="Save profile",exact=True).click,"PUT","/v3/workspace")
    expect(page.get_by_role("heading",name="Your admissions dashboard",exact=True)).to_be_visible(timeout=25000)

    nav("/global/directory")
    search_save("Jiangsu University")
    row=search_save("Beihang University")
    beihang=row.get_attribute("data-university-id")
    scene("Save real institutions from the searchable directory. Official course evidence remains scoped by program and intake.",row,hold=8)

    nav("/global/shortlist")
    page.get_by_role("link",name="Compare shortlisted").click()
    compared=response_json(page.get_by_role("button",name="Compare selected",exact=True).click,"POST","/v3/compare")
    assert len(compared["results"])==2
    comparison=page.locator(".g-comparison-grid")
    expect(comparison).to_contain_text("Jiangsu University")
    expect(comparison).to_contain_text("Beihang University")
    scene("The same profile drives an actual comparison. Documented criteria, unmet checks and unresolved requirements remain distinct.",comparison.locator(".g-match-head").first,hold=8)

    jiangsu=comparison.locator(".g-match").filter(has_text="Jiangsu University").first
    jiangsu.get_by_text("Inspect actual checked criteria",exact=True).click()
    verdict=jiangsu.locator(".g-finding-list article").filter(has_text=re.compile(r"IELTS",re.I)).first
    view(verdict)
    assert re.search(r"6(?:\.0)?|greater|strict",verdict.inner_text(),re.I)
    scene("Jiangsu's reviewed rule requires above IELTS 6.0. This synthetic 6.0 score is not an admission guarantee or scholarship result.",verdict,hold=8)

    nav("/global/advisor")
    page.get_by_label("Research university search").fill("Shanghai Jiao Tong University")
    pick=page.locator(".g-pick-list li").filter(has_text="Shanghai Jiao Tong University").first
    pick.get_by_role("button",name="Select",exact=True).click()
    expect(page.get_by_label("Programme (when known)").locator('option[value="sjtu-gc-cst"]')).to_have_count(1,timeout=20000)
    page.get_by_label("Programme (when known)").select_option("sjtu-gc-cst")
    correction=run_and_wait("For this program, my IELTS is 7.5. Do I meet the language requirement?")
    assert correction["clarification_questions"]
    clarification=page.get_by_role("heading",name="Clarification needed",exact=True)
    scene("The question says IELTS 7.5, but the saved profile says 6.0. The agent's real research job stops and requests clarification.",clarification,hold=8)

    result=run_and_wait("What are the annual tuition, financial evidence and first-class scholarship accommodation subsidy?")
    assert any(f["status"]=="conflict" for f in result["findings"]), "Expected the reviewed SJTU subsidy conflict"
    source=page.locator(".g-finding-list article").filter(has_text=re.compile(r"1[,.]?000|1[,.]?100")).first
    if not source.count():source=page.locator(".g-finding-list article").filter(has_text=re.compile(r"conflict",re.I)).first
    scene("Official SJTU sources disagree on first-class housing support: CNY 1,000 vs 1,100 per month. The agent withholds a single figure.",source,hold=10)

    mode=page.request.get(A.base.rstrip("/")+"/v3/research/status").json()
    online=mode.get("live_source_requests") is True
    trace=result["trace"];ev=result["evaluation"]
    assert trace["mode"]=="future_agi_local_memory" and trace["hosted"] is False and trace["spans"]
    assert isinstance(ev["passed"],int) and ev["total"]>0 and ev["passed"]<=ev["total"]
    measurement.update({"source_mode":"on" if online else "off","research_status":result["status"],
                       "source_statuses":[c["status"] for c in result["source_checks"]],
                       "runtime_trace_spans":len(trace["spans"]),"runtime_evaluator_passed":ev["passed"],
                       "runtime_evaluator_total":ev["total"],"hosted":False})
    if page.get_by_role("heading",name="Checked official sources",exact=True).count():
        source_block=page.get_by_role("heading",name="Checked official sources",exact=True)
        message=("Current bounded source checks are shown. A network failure or changed page is not verified content."
                 if online else "Live source fetching is disabled in this local demonstration. Historical evidence remains cited; freshness is not asserted.")
        scene(message,source_block,hold=8)
    end_trace=page.get_by_role("heading",name="Actual trace & verification",exact=True)
    page.get_by_text("Inspect returned trace & evaluator checks",exact=True).click()
    scene(f"Actual Future AGI local run: {len(trace['spans'])} trace spans and {ev['passed']}/{ev['total']} output checks. Hosted tracing and evaluations remain unverified.",
          end_trace,hold=8)

    from urllib.parse import quote
    nav("/global/university/"+quote(beihang,safe=""))
    program=page.locator(".g-program-detail").first
    response_json(program.get_by_role("button",name="Start application",exact=True).click,"PUT","/v3/workspace")
    nav("/global/applications")
    panel=page.locator(".g-application").first
    expect(panel).to_contain_text("Computer Science")
    choice=panel.get_by_label("Application status")
    response_json(lambda:choice.select_option("preparing"),"PUT","/v3/workspace")
    checkbox=panel.locator(".g-check-item input").first
    response_json(checkbox.click,"PUT","/v3/workspace")
    expect(checkbox).to_be_checked(timeout=20000)
    notes=panel.get_by_label("Planning notes (no personal identifiers)")
    notes.fill("Confirm the scholarship document checklist.")
    response_json(panel.get_by_role("button",name="Save notes",exact=True).click,"PUT","/v3/workspace")
    expect(panel.get_by_label("Planning notes (no personal identifiers)")).to_have_value("Confirm the scholarship document checklist.",timeout=20000)
    scene("Build a real application plan: prepare a course-specific checklist, record a status and save a non-identifying note. Nothing is submitted.",
          panel.get_by_role("heading",name="Document checklist",exact=False),hold=8)

    page.reload(wait_until="domcontentloaded")
    panel=page.locator(".g-application").first
    expect(panel.get_by_label("Application status")).to_have_value("preparing",timeout=20000)
    expect(panel.locator(".g-check-item input").first).to_be_checked(timeout=20000)
    expect(panel.get_by_label("Planning notes (no personal identifiers)")).to_have_value("Confirm the scholarship document checklist.")
    with page.expect_download(timeout=20000) as download:
        page.get_by_role("button",name="Export application plan",exact=True).first.click()
    export_file=download.value.path()
    plan=json.loads(Path(export_file).read_text())
    assert plan["universities"] and plan["calendar"] and plan["universities"][0]["sources"]
    scene("Refresh: the status, checked document and note persist. A real JSON export contains the application plan and supporting sources.",
          panel.get_by_label("Planning notes (no personal identifiers)"),hold=8)

    nav("/global/calendar")
    dates=page.get_by_role("heading",name="Published dates across your plan",exact=True)
    expect(page.locator(".g-calendar")).to_be_visible(timeout=20000)
    expect(page.get_by_text("2027-04-30",exact=True).first).to_be_visible(timeout=20000)
    expect(page.get_by_text("2027-05-30",exact=True).first).to_be_visible()
    scene("Scholarship deadline April 30, admission deadline May 30. The calendar preserves distinct sourced dates without inventing closing times.",
          dates,hold=8)

    nav("/global/scholarships")
    q=page.get_by_label("Search programmes or universities")
    q.fill("Beihang")
    funding=page.locator(".g-funding-row").first
    expect(funding).to_contain_text("120,000",timeout=20000)
    scene("Tuition, application fee, living expenses and CNY 120,000 proof of funds are separate. Potential aid is never deducted from your budget.",
          funding.locator(".g-money-grid"),hold=8)

    nav("/global/reliability")
    measured=page.request.get(A.base.rstrip("/")+"/v1/reliability").json()
    expect(page.get_by_text("Recorded evaluation available",exact=True)).to_be_visible(timeout=25000)
    comp=page.get_by_label("Independent v2 comparison")
    expect(comp.locator(".comparison-stats")).to_contain_text("22 / 48")
    expect(comp.locator(".comparison-stats")).to_contain_text("48 / 48")
    assert measured["measured"] is True
    measurement["frozen_v2_comparison"]="22/48 baseline, 48/48 guarded; identical independent oracle"
    measurement["frozen_v2_scope"]="reviewed China evidence revision comparison, not global model accuracy"
    scene("Real local Future AGI evaluators on the same frozen suite: baseline 22/48, guarded candidate 48/48. Not a universal hallucination rate.",
          comp.locator(".comparison-stats"),hold=11)

    # Close the isolated browser. The corresponding disposable SQL database is
    # private to the recording runner and must never be delivered or published.
    # Authorization never appears in a screenshot, caption, exported plan or log.
    ctx.close()
    raw=Path(page.video.path())
    browser.close()

# Render only actual frames, using ordinary edits for time and a separate caption band.
timeline={"utc":datetime.now(timezone.utc).isoformat(),"source":"real local production Next / combined FastAPI",
          "raw_video":raw.name,"viewport":[WIDTH,HEIGHT],"synthetic_profile":True,"public_site":False,
          "metrics":measurement,"next_build_id":A.build_id,"rehearsal":A.quick,"segments":captions}
(OUT/"timeline.json").write_text(json.dumps(timeline,indent=2)+"\n",encoding="utf-8")
if A.quick:
    print("Selector rehearsal complete:",raw)
    raise SystemExit(0)
raw_duration=float(command(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(raw)]))
clips=[];subtitle=[];ass_lines=[];offset=0.0
for i,segment in enumerate(captions,1):
    start=max(0,segment["raw_start"])
    end=min(raw_duration,segment["raw_end"])
    assert end>start
    duration=end-start
    clips.append(f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{i}]")
    caption=textwrap.fill(segment["caption"],90)
    subtitle.append(f"{i}\n{sec(offset)} --> {sec(offset+duration)}\n{caption}")
    def ass_time(v):
        cents=round(v*100); whole,cs=divmod(cents,100); mins,secs=divmod(whole,60); hours,mins=divmod(mins,60)
        return f"{hours}:{mins:02}:{secs:02}.{cs:02}"
    ass_lines.append(f"Dialogue: 0,{ass_time(offset)},{ass_time(offset+duration)},Caption,,0,0,0,,"+caption.replace("\n",r"\N"))
    offset+=duration
assert 120<=offset<=180, f"Real retained scenes total {offset:.2f}s; adjust hold times, not playback speed"
srt=OUT/"captions.srt";srt.write_text("\n\n".join(subtitle)+"\n",encoding="utf-8")
style=OUT/"captions.ass"
style.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1440
PlayResY: 1020
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,27,&H00FFFFFF,&H00FFFFFF,&H0015252A,&H0015252A,0,0,0,0,100,100,0,0,1,0,0,2,65,65,18,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""+"\n".join(ass_lines)+"\n",encoding="utf-8")
concat="".join(f"[v{i}]" for i in range(1,len(captions)+1))
filter_path=OUT/"edit.ffscript"
filter_path.write_text(";".join(clips+[concat+f"concat=n={len(captions)}:v=1:a=0[clip]","[clip]pad=1440:1020:0:0:color=0x15252a,ass="+str(style)+"[final]"]))
mp4=OUT/"AdmitProof-v3-demo.mp4"
subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(raw),"-filter_complex_script",str(filter_path),
                "-map","[final]","-an","-c:v","libx264","-threads","3","-preset","veryfast","-crf","21","-pix_fmt","yuv420p",
                "-r","25","-movflags","+faststart",str(mp4)],check=True)
duration=float(command(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(mp4)]))
assert 120<=duration<=180
timeline.update({"edited_only_for_wait_time":True,"raw_duration_seconds":raw_duration,"video_duration_seconds":duration,
                 "file":mp4.name,"sha256":hashlib.sha256(mp4.read_bytes()).hexdigest(),"audio":False})
(OUT/"timeline.json").write_text(json.dumps(timeline,indent=2)+"\n",encoding="utf-8")
print(str(mp4),duration,timeline["sha256"],flush=True)
