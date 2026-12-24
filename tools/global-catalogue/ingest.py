#!/usr/bin/env python3
"""Deterministic offline build of CC0 Leiden Open 2026 top 1,000 + country coverage.
Inputs pinned official workbook, published table snapshot, exact ROR ID subset.
Optional --ror-archive rebuilds the subset from the genuine versioned registry CSV.
No network, inferred rank, fuzzy join, applicant data, or fabricated admissions.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, math, os, re, tempfile, unicodedata, zipfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"backend/data"
SRC=DATA/"global-sources"
NS={"x":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
EDITION="CWTS Leiden Ranking Open Edition 2026"
RANK_URL="https://open.leidenranking.com/ranking/2026/list"
RANK_DOI="https://doi.org/10.5281/zenodo.23598718"
LICENSE="CC0-1.0"
LICENSE_URL="https://creativecommons.org/publicdomain/zero/1.0/"
ROR_DOI="https://doi.org/10.5281/zenodo.23500708"
ROR_VERSION="v2.15-2026-10-20"
ROR_MD5="5522990688eb1b94811a8145e131b41e"
OBSERVED_AT="2026-12-24T05:46:00Z"
# Snapshot capture occurred across a few minutes; this is the UTC date of the pinned
# public source acquisition, not a statement of current website health.
WORKBOOK_SHA="7a849143d8c24f58ecdfe0562cc521c0e81b7297a11679a6719f24930ef7bed9"
METADATA_SHA="af605368ce30a46ae796b2c2d49a5dbb8bab5fc03d0446d1edc100301bf25349"
ROR_SUBSET_SHA="550abcf3026c62571cb890f31a4b2487a4f8bd77d98ef597ee5b699a73149158"
ROR_ARCHIVE_SHA="7a7bf58d5ac18436ed98daf5da906913761d54869edf86d405e51966609dd133"
TOP_SHA="243e48bde0137339129b700f6c82fc2e0c0be0399990c5fc18ad8fbdc38ba94a"
SUP_SHA="a066eadfe3f97a557b6106d96990aefb271a307fb36bba23be7344b21915a06b"
# Three malformed title tooltip attributes are truncated by the site's unescaped
# double quotes. Manually verified visible abbreviated row and exact ID/country,
# plus the full name+ROR in the publisher's official workbook (documented).
EXCEPTIONS={
 433: ('University of Campania "Luigi Vanvitelli"','02kqnpp86','Italy','1aclnwu'),
 976: ('University of Medicine and Pharmacy "Carol Davila" Bucharest','04fm87419','Romania','1bjwy4s'),
 32054: ('University of Prishtina "Hasan Prishtina"','05t3p2g92','Kosovo','1hwc4eq'),
}
LEGACY={"03jc41j30":["ujs-cst"],"01y0j0j86":["nwpu-cst"],"02xe5ns62":["jnu-cst"],"00wk2mp56":["buaa-cst"],"0220qvk04":["sjtu-gc-cst"]}
COLS=["id","links.type.website","locations.geonames_details.country_code","locations.geonames_details.country_name","locations.geonames_details.lat","locations.geonames_details.lng","locations.geonames_details.name","names.types.acronym","names.types.alias","names.types.label","names.types.ror_display","status","types","admin.last_modified.date"]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stream_hash(p,algo):
 h=hashlib.new(algo)
 with p.open("rb") as f:
  for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
 return h.hexdigest()
def fnv(s):
 h=2166136261
 for b in s.encode("utf-8"):h=((h^b)*16777619)&0xffffffff
 return h
def name_hash(s):return fnv(re.sub(r"\s+"," ",unicodedata.normalize("NFKC",s).strip()))
def verify(p,want):
 if sha(p)!=want:raise ValueError("pinned input changed: "+p.name)
def workbook(p):
 verify(p,WORKBOOK_SHA)
 with zipfile.ZipFile(p) as z:
  st=[''.join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("x:si",NS)]
  result=[]
  for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//x:row",NS):
   arr=[]
   for c in row.findall("x:c",NS):
    v=c.findtext("x:v",None,NS);arr.append(st[int(v)] if c.get("t")=="s" else v)
   result.append(arr)
 if result[0]!=["University","ROR ID","Country"] or len(result)!=3050:raise ValueError("unexpected official workbook schema/count")
 return result[1:]
def write_json(path,obj):
 text=json.dumps(obj,ensure_ascii=False,indent=2)+"\n"
 if path.exists() and path.read_text(encoding="utf-8")==text:return False
 with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,prefix="."+path.name+".",delete=False) as f:
  tmp=Path(f.name)
  try:f.write(text);f.flush();os.fsync(f.fileno())
  except BaseException:tmp.unlink(missing_ok=True);raise
 try:os.replace(tmp,path)
 finally:tmp.unlink(missing_ok=True)
 return True
def metadata_rows(src,raw_workbook=None):
 p=src/"cwts-2026-universities.json"
 if raw_workbook:
  rows=workbook(Path(raw_workbook))
  write_json(p,{"schema_version":1,"source_doi":RANK_DOI,"source_workbook_sha256":WORKBOOK_SHA,"rows":rows})
 verify(p,METADATA_SHA);d=json.loads(p.read_text())
 if d["source_doi"]!=RANK_DOI or d["source_workbook_sha256"]!=WORKBOOK_SHA or len(d["rows"])!=3049:raise ValueError("workbook projection provenance mismatch")
 return d["rows"]
def ranking_rows(src,w):
 top=src/"cwts-visible-top1000.txt";sup=src/"cwts-visible-country-supplement.txt"
 verify(top,TOP_SHA);verify(sup,SUP_SHA)
 a=top.read_text().strip();b=sup.read_text().strip()
 if fnv(a)!=int("96748814",16) or fnv(b)!=int("fbc6300",16):raise ValueError("captured browser checksum mismatch")
 rs=[(i+1,*s.split(":")) for i,s in enumerate(a.split(","))]
 extra=[tuple(s.split(":")) for s in b.split(",")]
 if len(rs)!=1000 or len(extra)!=53:raise ValueError("exact top count and supplemental expected")
 by=defaultdict(list)
 for item in w:by[name_hash(item[0])].append(item)
 result=[]
 for rank,cwts,p,key,cc in rs+extra:
  rank,cwts,p=int(rank),int(cwts),int(p)
  candidates=by[int(key,36)]
  if len(candidates)==1:identity=candidates[0]
  elif cwts in EXCEPTIONS:
   n,r,c,k=EXCEPTIONS[cwts]
   if k!=key or [n,r,c] not in w:raise ValueError("exception proof mismatch")
   identity=[n,r,c]
  else:raise ValueError("unmatched/ambiguous source identity: "+str(cwts))
  name,ror,country=identity
  if not re.fullmatch(r"0[a-z0-9]{8}",ror):raise ValueError("invalid ROR ID "+str(ror))
  result.append(dict(rank=rank,cwts_id=cwts,ranking_value=p,ror_id=ror,name=name,country_code=cc,country_name=country,identity_method="reviewed_quoted_name_variant" if cwts in EXCEPTIONS else "exact_normalized_name_fingerprint_unique_publisher_workbook"))
 if len({r["cwts_id"] for r in result})!=1053 or len({r["ror_id"] for r in result})!=1053:raise ValueError("duplicate ID")
 if [r["rank"] for r in result[:1000]]!=list(range(1,1001)):raise ValueError("rank gap")
 if any(r["ranking_value"]<s["ranking_value"] for r,s in zip(result,result[1:])):raise ValueError("nonmonotone P")
 if len({x["country_code"] for x in result[:1000]})!=69 or len({x["country_code"] for x in result})!=122:raise ValueError("coverage mismatch")
 if len({x["country_code"] for x in result[1000:]})!=53 or {x["country_code"] for x in result[:1000]}&{x["country_code"] for x in result[1000:]}:raise ValueError("supplement not distinct")
 return result
def select_ror(archive,ids,subset):
 if archive.stat().st_size>64*1024*1024 or stream_hash(archive,"md5")!=ROR_MD5 or stream_hash(archive,"sha256")!=ROR_ARCHIVE_SHA:raise ValueError("ROR v2.15 archive checksum/size mismatch")
 found={}
 with zipfile.ZipFile(archive) as z:
  f=next(i for i in z.infolist() if i.filename==ROR_VERSION+"-ror-data.csv")
  if f.file_size>70*1024*1024:raise ValueError("unexpected ROR CSV length")
  with io.TextIOWrapper(z.open(f),encoding="utf-8") as file:
   rows=csv.DictReader(file)
   if not set(COLS)<=set(rows.fieldnames or []):raise ValueError("ROR CSV field mismatch")
   for row in rows:
    ident=row["id"].removeprefix("https://ror.org/")
    if ident in ids:
     if ident in found:raise ValueError("duplicate ROR registry record")
     found[ident]={k:row[k] for k in COLS}
 # Persist only exact chosen IDs/fields, not the entire 39 MB archive.
 payload={"schema_version":1,"source_doi":ROR_DOI,"source_version":ROR_VERSION,"source_license":LICENSE,"source_archive_md5":ROR_MD5,"source_archive_sha256":stream_hash(archive,"sha256"),"rows":[found[k] for k in sorted(found)],"missing_ids":sorted(ids-set(found))}
 write_json(subset,payload)
 return payload
def read_subset(path,ids):
 verify(path,ROR_SUBSET_SHA)
 r=json.loads(path.read_text(encoding="utf-8"))
 if r["source_archive_sha256"]!=ROR_ARCHIVE_SHA or r["source_doi"]!=ROR_DOI or r["source_archive_md5"]!=ROR_MD5 or r["source_version"]!=ROR_VERSION or r["source_license"]!=LICENSE:raise ValueError("ROR subset provenance mismatch")
 m={}
 for a in r["rows"]:
  if set(a)!=set(COLS):raise ValueError("ROR subset field mismatch")
  k=a["id"].removeprefix("https://ror.org/")
  if k not in ids or k in m:raise ValueError("foreign/duplicate ROR")
  m[k]=a
 if set(r["missing_ids"])!=ids-set(m):raise ValueError("incorrect missing ROR IDs")
 return r,m
def homepage(value,status):
 if not value or status!="active":return None,"unknown"
 # ROR v2 CSV uses '|' between entries; accept only one unambiguous registry website,
 # and never rewrite HTTP to HTTPS. Mark old HTTP as unsafe for automatic research.
 if "|" in value or ";" in value or "\n" in value:return None,"unknown"
 u=urlsplit(value)
 if u.scheme not in ("http","https") or not u.hostname or u.username is not None or u.password is not None or u.port not in (None,80,443) or not "." in u.hostname or u.hostname in ("ror.org","wikipedia.org","openalex.org") or u.hostname.endswith(".wikipedia.org"):return None,"unknown"
 return value,"registry_website" if u.scheme=="https" else "registry_http"
def coord(value,limit):
 try:
  f=float(value)
  return f if math.isfinite(f) and -limit<=f<=limit else None
 except (ValueError,TypeError):return None
def aliases(src,name):
 # ROR CSV aliases/acronyms are language-labelled; keep substantive segments
 # without inventing transliterations. CWTS full display name is primary.
 out=[]
 for field in ("names.types.ror_display","names.types.acronym","names.types.alias","names.types.label"):
  for part in re.split(r"\s*[;|]\s*",src.get(field,"")):
   t=re.sub(r"^(?:[a-z]{2,3}(?:-[A-Za-z0-9]+)?|no_lang_code):\s*","",part.strip())
   if t and t!=name and t not in out and len(t)<250:out.append(t)
 return out[:40]
def build(source=SRC,output=DATA/"global-universities.json",ror_archive=None,cwts_workbook=None):
 ranks=ranking_rows(source,metadata_rows(source,cwts_workbook))
 ids={r["ror_id"] for r in ranks}
 subset=source/"ror-v2.15-subset.json"
 if ror_archive:select_ror(Path(ror_archive),ids,subset)
 provenance,records=read_subset(subset,ids)
 result=[]
 for src in ranks:
  ror=src["ror_id"];row=records.get(ror,{})
  website,website_status=homepage(row.get("links.type.website",""),row.get("status"))
  registry_candidates=row.get("links.type.website","").split(";") if row.get("links.type.website") else []
  reviewed_joint_authority=None
  if ror=="02drdmm93":
   if row.get("status")!="active" or registry_candidates!=["https://www.cams.ac.cn","https://www.pumc.edu.cn"]:raise ValueError("CAMS/PUMC joint authority registry mismatch")
   website,website_status=registry_candidates[0],"registry_website"
   reviewed_joint_authority={"evidence_url":"https://www.cams.ac.cn/en/AboutCAMSPUMC/Introduction/index.htm","alternate_homepage":registry_candidates[1],"alternate_evidence_url":"https://www.pumc.edu.cn/en/","note":"The two exact registry websites represent the combined CAMS/PUMC authority; chosen registry homepage is not verified admissions criteria."}
  website_note=("combined CAMS/PUMC authority, two registry homepages" if reviewed_joint_authority else "historical/inactive ROR identity; no current admissions URL was asserted" if row.get("status")!="active" else "registry website unknown; official source inaccessible/unconfirmed" if website is None else "recorded ROR homepage; current admissions or HTTPS reachability not verified")
  lat=coord(row.get("locations.geonames_details.lat",""),90)
  lon=coord(row.get("locations.geonames_details.lng",""),180)
  if lat is None or lon is None:lat=lon=None
  # Coordinates are ROR approximate registered city/organization location, never a verified campus.
  legacy=LEGACY.get(ror,[])
  result.append({**src,"id":"ror:"+ror,"aliases":aliases(row,src["name"]),"official_url":website,"website_status":website_status,"website_source_url":"https://ror.org/"+ror if website else None,
  "website_source_license":LICENSE if website else None,"registry_homepage_candidates":registry_candidates,"website_note":website_note,"reviewed_joint_authority":reviewed_joint_authority,"latitude":lat,"longitude":lon,"coordinate_license":"CC-BY-4.0" if lat is not None else None,"coordinate_attribution":"GeoNames via Research Organization Registry (ROR)" if lat is not None else None,"coordinate_license_url":"https://creativecommons.org/licenses/by/4.0/" if lat is not None else None,"coordinate_source_url":"https://ror.org/"+ror if lat is not None else None,"coordinate_source_note":"ROR registered location (approximate, not campus verification)" if lat is not None else None,
  "ror_record_status":row.get("status"),"ror_country_code":row.get("locations.geonames_details.country_code") or None,"ror_metadata_version":ROR_VERSION if row else None,
  "source_id":"cwts-2026-open:"+str(src["cwts_id"]),"ranking_source_url":"https://open.leidenranking.com/ranking/2026/university/"+str(src["cwts_id"]),
  "research_status":"verified_programs" if legacy else "indexed","verified_program_ids":legacy,"is_supplementary":src["rank"]>1000})
 top=result[:1000];supp=result[1000:];tc=Counter(x["country_code"] for x in top);ac=Counter(x["country_code"] for x in result)
 meta={"schema_version":1,"ranking":{"edition":EDITION,"year":2026,"source_url":RANK_URL,"dataset_url":RANK_DOI,"license":LICENSE,"license_url":LICENSE_URL,"license_evidence_url":"https://open.leidenranking.com/resources","methodology_url":"https://open.leidenranking.com/information/indicators","responsible_use_url":"https://open.leidenranking.com/information/responsibleuse","observed_at_utc":OBSERVED_AT,"indicator":"P: research publication output (displayed rounded values)","period":"2021–2024","counting":"fractional counting; core publications only; all sciences; World; no minimum P; order by P","rank_method":"Exact ordinal position as displayed by selected CWTS official list; equal displayed values may have distinct published ordinals. Boundary rows 1000 and 1001 both displayed P=2147. No tie-breaking score or teaching quality rank invented.","scope_note":"Bibliometric research output, not educational quality or admission chance. No combined official league rank."},
 "provenance":{"ranking_universities_workbook_doi":RANK_DOI,"workbook_sha256":WORKBOOK_SHA,"workbook_projection_sha256":METADATA_SHA,"workbook_md5":"2af98924cd2b5372866776a81f12389f","ranking_table_snapshot_sha256":TOP_SHA,"supplement_snapshot_sha256":SUP_SHA,
 "ror":{"version":ROR_VERSION,"source_url":ROR_DOI,"license":LICENSE,"license_url":LICENSE_URL,"terms_url":"https://ror.org/about/terms/","source_archive_md5":ROR_MD5,"source_archive_sha256":provenance["source_archive_sha256"],"subset_sha256":sha(subset),"join":"exact ROR identifier from CWTS workbook; no name/domain guessing"},"geonames":{"source_url":"https://www.geonames.org/export/","license":"CC-BY-4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","attribution":"Location data from GeoNames, via Research Organization Registry (ROR) v2.15; coordinates from published metadata, not campus geocoding","license_evidence_url":"https://zenodo.org/records/23500708"}},
 "coverage":{"ranking_edition_universities":3049,"ranking_edition_countries":122,"top1000_count":len(top),"top1000_country_count":len(tc),"supplement_count":len(supp),"all_country_count":len(ac),"country_counts_top1000":dict(sorted(tc.items())),"country_counts_including_supplement":dict(sorted(ac.items())),"top1000_with_website":sum(x["official_url"] is not None for x in top),"all_with_website":sum(x["official_url"] is not None for x in result),"top1000_with_coordinates":sum(x["latitude"] is not None for x in top),"all_with_coordinates":sum(x["latitude"] is not None for x in result),"ror_records_found":len(records),"missing_ror_ids":provenance["missing_ids"],"legacy_university_links":sum(bool(x["verified_program_ids"]) for x in result),"scope_note":"Top 1000 are genuine displayed ranks. 53 supplemental universities are the highest displayed rank in each otherwise unrepresented country; not counted as top 1000. Registry website is a recorded homepage, not a live verified admissions source."},"universities":top,"country_supplement":supp}
 write_json(output,meta)
 return meta
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("--source",type=Path,default=SRC);a.add_argument("--output",type=Path,default=DATA/"global-universities.json");a.add_argument("--ror-archive",type=Path,help="optional exact publisher ROR v2.15 zip to regenerate selected subset")
 a.add_argument("--cwts-workbook",type=Path,help="optional exact publisher workbook to regenerate/verify metadata projection");o=a.parse_args();r=build(o.source,o.output,o.ror_archive,o.cwts_workbook);print(json.dumps(r["coverage"],ensure_ascii=False,sort_keys=True));print("sha256",sha(o.output))
if __name__=="__main__":main()
