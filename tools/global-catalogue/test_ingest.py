"""Offline catalog ingestion regression tests (no HTTP, no synthetic ranking rows)."""
import hashlib,json,pathlib,shutil,tempfile,unittest
from collections import Counter
from urllib.parse import urlsplit
import ingest
EXPECTED="60d3bff5ce29a50daf75165123b8c3ebdc779e7e2d4d0e5c79d4cb4388ade922"
class GlobalCatalogTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.seed=json.loads((ingest.DATA/"global-universities.json").read_text())
  cls.top=cls.seed["universities"];cls.extra=cls.seed["country_supplement"];cls.rows=cls.top+cls.extra
  cls.by_id={r["id"]:r for r in cls.rows}
 def test_deterministic_replay_and_idempotence(self):
  with tempfile.TemporaryDirectory() as tmp:
   target=pathlib.Path(tmp)/"out.json"
   ingest.build(output=target);self.assertEqual(ingest.sha(target),EXPECTED)
   before=target.stat().st_mtime_ns
   ingest.build(output=target);self.assertEqual(target.stat().st_mtime_ns,before)
 def test_published_source_identity_and_exact_count(self):
  meta=ingest.metadata_rows(ingest.SRC)
  self.assertEqual(len(meta),3049)
  self.assertEqual(len({r[1] for r in meta}),3049)
  by={(r[0],r[1],r[2]) for r in meta}
  for row in self.rows:self.assertIn((row["name"],row["ror_id"],row["country_name"]),by)
  self.assertEqual(len(self.top),1000);self.assertEqual(len(self.extra),53)
  self.assertEqual(len(self.by_id),1053);self.assertEqual(len({r["cwts_id"] for r in self.rows}),1053)
  self.assertEqual(len({r["rank"] for r in self.rows}),1053)
 def test_actual_ranking_source_selection_exact(self):
  ranks=ingest.ranking_rows(ingest.SRC,ingest.metadata_rows(ingest.SRC))
  for actual,pub in zip(self.rows,ranks):
   for key in ("rank","cwts_id","ror_id","name","country_code","country_name","ranking_value"):self.assertEqual(actual[key],pub[key])
  self.assertEqual([x["rank"] for x in self.top],list(range(1,1001)))
  self.assertEqual((self.top[0]["name"],self.top[0]["ranking_value"]),("Shanghai Jiao Tong University",40968))
  self.assertEqual(self.top[-1]["ranking_value"],2147)
  self.assertTrue(all(a["ranking_value"]>=b["ranking_value"] for a,b in zip(self.rows,self.rows[1:])))
  self.assertIn("1001",self.seed["ranking"]["rank_method"])
 def test_missing_countries_supplement_distinct(self):
  covered={r["country_code"] for r in self.top};supp={r["country_code"] for r in self.extra}
  self.assertEqual((len(covered),len(supp),len(covered|supp)),(69,53,122))
  self.assertFalse(covered&supp);self.assertTrue(all(r["rank"]>1000 and r["is_supplementary"] for r in self.extra))
  self.assertTrue(all(not r["is_supplementary"] for r in self.top))
 def test_coordinate_provenance_and_license(self):
  for x in self.rows:
   self.assertTrue(-90<=x["latitude"]<=90 and -180<=x["longitude"]<=180)
   self.assertEqual(x["coordinate_license"],"CC-BY-4.0")
   self.assertEqual(x["coordinate_source_url"],"https://ror.org/"+x["ror_id"])
   self.assertIn("GeoNames",x["coordinate_attribution"])
  self.assertEqual(self.seed["ranking"]["license"],"CC0-1.0")
  self.assertEqual(self.seed["provenance"]["geonames"]["license"],"CC-BY-4.0")
 def test_website_provenance_and_missing(self):
  self.assertEqual(Counter(x["website_status"] for x in self.rows),{"registry_website":904,"registry_http":145,"unknown":4})
  for x in self.rows:
   if x["official_url"]:
    self.assertEqual(x["official_url"] in x["registry_homepage_candidates"],True)
    self.assertEqual(x["website_source_url"],"https://ror.org/"+x["ror_id"])
    self.assertEqual(urlsplit(x["official_url"]).scheme,"https" if x["website_status"]=="registry_website" else "http")
  self.assertEqual(sum(x["official_url"] is not None for x in self.top),997)
  for rid in ("00892tw58","01p93h210","030847t23","04vy5s568"):
   self.assertIsNone(self.by_id["ror:"+rid]["official_url"])
  cams=self.by_id["ror:02drdmm93"];self.assertEqual(cams["official_url"],"https://www.cams.ac.cn")
  self.assertEqual(cams["reviewed_joint_authority"]["alternate_homepage"],"https://www.pumc.edu.cn")
 def test_exact_legacy_evidence_links(self):
  links={x["ror_id"]:x["verified_program_ids"] for x in self.rows if x["verified_program_ids"]}
  self.assertEqual(links,ingest.LEGACY)
  self.assertTrue(all(x["research_status"] in ("indexed","verified_programs") for x in self.rows))
  self.assertTrue(all(x["research_status"]=="indexed" for x in self.rows if not x["verified_program_ids"]))
 def test_names_and_aliases_distinguish_entities(self):
  self.assertEqual(self.by_id["ror:05a28rw58"]["name"],"ETH Zürich")
  self.assertEqual(self.by_id["ror:052gg0110"]["name"],"University of Oxford")
  self.assertEqual(self.by_id["ror:042nb2s44"]["name"],"Massachusetts Institute of Technology")
  self.assertIn("MIT",self.by_id["ror:042nb2s44"]["aliases"])
  self.assertIn("上海交通大学",self.by_id["ror:0220qvk04"]["aliases"])
 def test_explicit_three_publisher_quote_exceptions(self):
  by={x["cwts_id"]:x for x in self.rows}
  for k,(name,ror,country,_) in ingest.EXCEPTIONS.items():
   row=by[k];self.assertEqual((row["name"],row["ror_id"],row["country_name"]),(name,ror,country));self.assertEqual(row["identity_method"],"reviewed_quoted_name_variant")
 def test_source_tamper_refused_without_overwriting_output(self):
  names=["cwts-2026-universities.json","cwts-visible-top1000.txt","cwts-visible-country-supplement.txt","ror-v2.15-subset.json"]
  for bad in names:
   with self.subTest(bad=bad),tempfile.TemporaryDirectory() as t:
    p=pathlib.Path(t);s=p/"source";s.mkdir()
    for n in names:shutil.copyfile(ingest.SRC/n,s/n)
    changed=s/bad;changed.write_bytes(changed.read_bytes()+b" ")
    target=p/"do-not-touch.json";target.write_text("original")
    with self.assertRaises(ValueError):ingest.build(s,target)
    self.assertEqual(target.read_text(),"original")
 def test_unsafe_or_ambiguous_website_not_invented(self):
  for val in ["","ftp://university.example.org","https://u@university.example.org","https://first.example.org;https://second.example.org","https://ror.org/123","http://localhost/","https://university.example.org:444/"]:
   self.assertEqual(ingest.homepage(val,"active"),(None,"unknown"))
  self.assertEqual(ingest.homepage("https://university.example.org","inactive"),(None,"unknown"))
  self.assertEqual(ingest.homepage("http://university.example.org","active"),("http://university.example.org","registry_http"))
if __name__=="__main__":unittest.main()
