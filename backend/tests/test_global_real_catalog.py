"""Release gate: the actual licensed seed, not synthetic fixtures, must exist and reconcile."""
from pathlib import Path
import json,hashlib
import pytest
from admitproof_global.catalog import compile_catalog,GlobalCatalog,LEGACY_SHA
BASE=Path(__file__).resolve().parents[1]
def test_actual_ranked_seed_and_reviewed_programs(tmp_path):
    seed=BASE/"data/global-universities.json"
    assert seed.is_file(),"Approved 1,000-university seed is a required release artifact"
    raw=json.loads(seed.read_text());assert raw.get("fixture") is not True
    assert len(raw["universities"])==1000
    extra=raw.get("country_supplement",[])
    assert len(extra)==53 and len({u["country_code"] for u in raw["universities"]})==69
    all_rows=raw["universities"]+extra
    assert len({u["id"] for u in all_rows})==1053 and len({u["country_code"] for u in all_rows})==122
    assert all(u["rank"]>1000 for u in extra)
    assert len({u["rank"] for u in all_rows})==1053
    result=compile_catalog(seed,tmp_path/"actual.sqlite3")
    assert result["total"]==1000 and result["supplementary_total"]==53
    with GlobalCatalog(tmp_path/"actual.sqlite3") as cat:
        s=cat.summary()
        assert s["total"]==1000 and s["supplementary_total"]==53 and len(s["countries"])==122
        assert s["catalog_sha256"]==hashlib.sha256(seed.read_bytes()).hexdigest()
        assert s["is_fixture"] is False
        assert len(cat.verified_programs())==5
        assert all(p["university_id"] is not None for p in cat.verified_programs())
        assert len(cat.all_programs())==13 and sum(p["verification_status"]=="partially_researched" for p in cat.all_programs())==8
        assert cat.search(page_size=100)["total"]==1000
        assert cat.search(include_supplementary=True)["total"]==1053
        assert cat.search(degree="master")["total"]>=1 and cat.search(degree="phd")["total"]>=1
        assert s["coverage"]["official_websites"]+s["coverage"]["missing_official_websites"]==1053
        assert s["coverage"]["map_coordinates"]<=1053
        assert all(cat.university(i)["research_status"]=="partially_researched" for i in ("ror:05a28rw58","ror:052gg0110","ror:042nb2s44"))
    assert hashlib.sha256((BASE/"data/catalog.json").read_bytes()).hexdigest()==LEGACY_SHA
