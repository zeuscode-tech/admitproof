#!/usr/bin/env python3
"""Independent acceptance assertions for the manually reviewed contextual program seeds.
Does not verify fresh official web content or promote the partial programs.
"""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

root=Path(__file__).resolve().parent.parent
seed=json.loads((root/"backend/data/global-research-seeds.json").read_text())
assert seed["schema_version"]==1
ids={}
source_urls=set()
record_count=0
disciplines=set()
levels=set()
seen_unis=set()
for u in seed["universities"]:
    uid=u["university_id"]
    assert re.fullmatch(r"ror:[0-9a-z]{9}",uid)
    assert uid not in seen_unis;seen_unis.add(uid)
    for source in u["sources"]:
        url=urlsplit(source["url"])
        assert url.scheme=="https" and not url.username and not url.password and not url.fragment
        assert url.hostname and source["url"] not in source_urls
        source_urls.add(source["url"])
        assert source["method"]=="official_search_cache"
        assert "content_sha256" not in source, "cache review is not an observed source-body digest"
        pid=source["program_id"]
        scope=(uid,source["program_name"],source["degree"],source["discipline"])
        if pid in ids:assert ids[pid]==scope
        ids[pid]=scope
        levels.add(source["degree"]);disciplines.add(source["discipline"])
        n=sum(len(e["excerpt"].split()) for e in source["evidence"])
        assert n<=25,source["url"]
        for item in source["evidence"]:
            assert item["excerpt"].strip() and item["locator"].strip() and item["fact"].strip()
            assert item["claim_type"] in {"language","tuition","application_fee","proof_of_funds","scholarship","deadline","documents","education","entrance","living_costs","program"}
            record_count+=1
assert len(seen_unis)==3 and len(ids)==8 and len(source_urls)==13 and record_count==40
# Pin all 33 accepted v3 claims, source dates and their order (hence citation IDs).
# Only the seven explicitly dated v3.1 additions may be removed to get the original bytes.
prior=json.loads(json.dumps(seed))
new_count=0
for u in prior["universities"]:
    for src in u["sources"]:
        additions=[e for e in src["evidence"] if e.get("review_process")=="official_course_page_extract"]
        if additions:
            assert src["program_id"].startswith("oxford-") and src["intake"]=="2027-autumn"
            assert all(e["checked_at"]=="2026-12-25T05:40:43Z" and e["claim_type"]=="documents" for e in additions)
            new_count+=len(additions)
            assert src["evidence"][-len(additions):]==additions
            del src["evidence"][-len(additions):]
assert new_count==7
assert hashlib.sha256((json.dumps(prior,ensure_ascii=False,indent=2)+"\n").encode()).hexdigest()=="147c56059640f6c59b2c4814200c7704e04e748f2c51a2818084e3ede1b22ffa"
assert levels=={"bachelor","master","phd"}
assert disciplines=={"computer_science","engineering","natural_sciences","social_sciences","arts_humanities"}
assert any(s.get("issue",{}).get("type")=="source_conflict" and s["program_id"]=="mit-eecs-phd" and s["intake"] is None
           for u in seed["universities"] for s in u["sources"])
print(json.dumps(dict(universities=len(seen_unis),partially_researched_programs=len(ids),official_cache_sources=len(source_urls),contextual_records=record_count,degree_levels=sorted(levels),disciplines=sorted(disciplines),freshness_claimed=False),indent=2))
