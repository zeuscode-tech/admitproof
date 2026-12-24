"""Operator-run connectivity and content-observation audit for one reviewed AdmitProof catalog.

No applicant data, inference, credential auth, redirects, service integration or catalog writes.
HTTP response digests are observations; never evidence of admissions factual validity.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import http.client
import ipaddress
import json
import multiprocessing as mp
from pathlib import Path
import re
import socket
import ssl
import time
import unicodedata
from urllib.parse import urlsplit

CATALOG_SHA256 = "99b55d9ec44834ef8be3910aa465b11b2e5cecc136578d70ff7230a8cde18c38"
CATALOG_VERSION = "CN-CS-2027A-20261224.v1"
SOURCE_IDS = frozenset(("js_prog","js_elig","js_brochure","js_clarify","npu_guide","jn_guide","bh_guide","bh_subjects","sj_guide","sj_gcfees"))
EXACT_URLS = {
    "js_prog": "https://oec.ujs.edu.cn/en/PROGRAMS/Bachelor/Computer_Science___Technology.htm",
    "js_elig": "https://oec.ujs.edu.cn/en/ADMISSIONS/Eligibility_and_Requirements.htm",
    "js_brochure": "https://oec.ujs.edu.cn/pdf/2027jiangsudaxuelaihualiuxueshengzhaoshengzheyeyingwenban.pdf",
    "js_clarify": "https://phy.ujs.edu.cn/info/2043/24942.htm",
    "npu_guide": "https://studyat.nwpu.edu.cn/info/1089/2124.htm",
    "jn_guide": "https://zsb.jnu.edu.cn/2026/1208/c40322a868602/page.htm",
    "bh_guide": "https://is.buaa.edu.cn/en/info/1515/3617.htm",
    "bh_subjects": "https://is.buaa.edu.cn/en/2027nianbeijinghangkonghangtiandaxueguojixueshengbenkezhuanyeCSCAceshikemuyaoqiu.pdf",
    "sj_guide": "https://global.sjtu.edu.cn/en/study-sjtu/prospective/degree-programs/278",
    "sj_gcfees": "https://gc.sjtu.edu.cn/admission/international-undergraduate-admission/fees-and-scholarships/",
}
HOSTS = frozenset(("oec.ujs.edu.cn","phy.ujs.edu.cn","studyat.nwpu.edu.cn","zsb.jnu.edu.cn","is.buaa.edu.cn","global.sjtu.edu.cn","gc.sjtu.edu.cn"))
HTML_MAX = 1024 * 1024
PDF_MAX = 5 * 1024 * 1024
BASELINE_MAX = 128 * 1024
PER_SOURCE_SECONDS = 10.0
TOTAL_SECONDS = 75.0
SOCKET_TIMEOUT = 3.0
PDF_IDS = frozenset(("js_brochure","bh_subjects"))
HEX64 = re.compile(r"[a-f0-9]{64}\Z")
class ProbeError(Exception):
    """Fixed reason code only; don't persist arbitrary response/exception text."""

def utc_now():return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
def sha256(b):return hashlib.sha256(b).hexdigest()

@dataclass(frozen=True)
class Source:
    id: str
    url: str
    kind: str
    anchors: tuple[tuple[str,str],...]
    @property
    def cap(self):return HTML_MAX if self.kind=="html" else PDF_MAX

def url_parts(src):
    u=urlsplit(src.url)
    if (u.scheme!="https" or u.netloc not in HOSTS or u.hostname not in HOSTS or
        u.query or u.fragment or not u.path.startswith("/") or src.id not in SOURCE_IDS or EXACT_URLS.get(src.id)!=src.url):
        raise ProbeError("registry_url_rejected")
    return u.hostname,u.path

def load_registry(path):
    # Reads only a local pinned artifact; untrusted edits including another URL are rejected.
    with open(path,"rb") as f:b=f.read(512*1024+1)
    if len(b)>512*1024 or sha256(b)!=CATALOG_SHA256:raise ProbeError("catalog_hash_mismatch")
    c=json.loads(b)
    if c.get("catalog_version")!=CATALOG_VERSION:raise ProbeError("catalog_version_mismatch")
    registry={}
    for row in c["sources"]:
        sid=row["id"]
        if sid not in SOURCE_IDS or sid in registry:raise ProbeError("registry_source_rejected")
        anchors=[(e["id"],e["excerpt"]) for e in c["evidence"] if e["source_id"]==sid and e["excerpt_type"]=="short_source_quote"]
        if not anchors and row.get("short_excerpt"):anchors=[(sid+".source_probe",row["short_excerpt"])]
        s=Source(sid,row["url"],"pdf" if sid in PDF_IDS else "html",tuple(anchors))
        url_parts(s);registry[s.id]=s
    if set(registry)!=SOURCE_IDS:raise ProbeError("registry_incomplete")
    return registry

def checked_addresses(host):
    if host not in HOSTS:raise ProbeError("registry_host_rejected")
    try:infos=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM,proto=socket.IPPROTO_TCP)
    except socket.gaierror:raise ProbeError("dns_unavailable") from None
    unique=[]
    for family,stype,proto,canon,addr in infos:
        if family not in (socket.AF_INET,socket.AF_INET6):raise ProbeError("non_ip_answer")
        ip=ipaddress.ip_address(addr[0])
        if getattr(ip,"scope_id",None):raise ProbeError("scoped_ip_answer")
        if getattr(ip,"ipv4_mapped",None):ip=ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_reserved or ip.is_loopback or ip.is_link_local:
            raise ProbeError("non_public_dns_answer")
        item=(family,addr)
        if item not in unique:unique.append(item)
    if not unique:raise ProbeError("dns_no_answer")
    # Reject the whole set if any address was unsafe. A single pinned address is used;
    # no fallback to a resolve-again connection or environment proxy.
    return unique[:2]

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,endpoint):
        super().__init__(host,443,timeout=SOCKET_TIMEOUT,context=ssl.create_default_context())
        self._endpoint=endpoint
    def connect(self):
        family,addr=self._endpoint
        raw=socket.socket(family,socket.SOCK_STREAM,socket.IPPROTO_TCP)
        raw.settimeout(SOCKET_TIMEOUT)
        try:
            # The numeric sockaddr is the exact checked DNS answer; no hostname re-resolution.
            raw.connect(addr)
            if ipaddress.ip_address(raw.getpeername()[0])!=ipaddress.ip_address(addr[0]):raise ProbeError("unexpected_peer")
            # TLS validates the original exact DNS name, not an attacker-selected certificate.
            self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:
            raw.close();raise

@dataclass
class Response:
    status: int
    media: str
    encoding: str
    body: bytes

def bounded_read(response,cap):
    limit=response.getheader("Content-Length")
    if limit is not None:
        if not limit.isdecimal():raise ProbeError("invalid_content_length")
        announced=int(limit)
        if announced>cap:raise ProbeError("body_too_large")
    data=response.read(cap+1)
    if len(data)>cap:raise ProbeError("body_too_large")
    if limit is not None and len(data)!=announced:raise ProbeError("incomplete_body")
    return data

def fetch(source):
    host,path=url_parts(source)
    addresses=checked_addresses(host)
    last="connect_or_tls_failed"
    for addr in addresses:
        conn=PinnedHTTPS(host,addr)
        try:
            conn.request("GET",path,headers={"Host":host,"Accept":"text/html,application/pdf","Accept-Encoding":"identity","User-Agent":"AdmitProof-SourceAudit/1.0","Connection":"close"})
            response=conn.getresponse()
            status=response.status
            media=(response.getheader("Content-Type") or "").split(";",1)[0].strip().lower()
            enc=(response.getheader("Content-Encoding") or "identity").strip().lower()
            # No redirection is ever followed; no body or location stored for non-200.
            if status!=200:return Response(status,media,enc,b"")
            if media not in ({"text/html","application/xhtml+xml"} if source.kind=="html" else {"application/pdf"}):
                raise ProbeError("unexpected_content_type")
            if enc!="identity":raise ProbeError("encoded_body_not_accepted")
            return Response(status,media,enc,bounded_read(response,source.cap))
        except (OSError,ssl.SSLError,http.client.HTTPException):
            # Fail once a server response was observed; no repeated request to retry a
            # denied status or a malformed document. Only connection/TLS errors fall through.
            if "response" in locals():raise ProbeError("response_transport_error") from None
            last="connect_or_tls_failed"
        finally:conn.close()
    raise ProbeError(last)

def norm(text):
    text=unicodedata.normalize("NFKC",text).casefold()
    return " ".join(text.split())

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","template"):self.skip+=1
        elif tag in ("p","br","hr","div","li","tr","td","th","section","article","header","footer","h1","h2","h3","h4","h5","h6"):self.parts.append(" ")
    def handle_endtag(self,tag):
        if tag in ("script","style","template") and self.skip:self.skip-=1
        elif tag in ("p","div","li","tr","td","th","section","article","h1","h2","h3","h4","h5","h6"):self.parts.append(" ")
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)

def anchor_report(source,response):
    # PDF is byte-observed only. No PDF text parser or claim extraction.
    if source.kind=="pdf":
        if not response.body.startswith(b"%PDF-"):raise ProbeError("pdf_magic_missing")
        return {"method":"pdf_byte_digest_only","state":"not_assessed","probes":[]}
    # A UTF-8 source assumption is deliberately conservative: replacement characters
    # or markup anomalies can cause a false review flag, never a factual pass.
    if b"<" not in response.body[:2048]:raise ProbeError("html_magic_missing")
    parser=VisibleText()
    try:parser.feed(response.body.decode("utf-8",errors="replace"));parser.close()
    except Exception:raise ProbeError("html_parser_failed") from None
    txt=norm("".join(parser.parts))
    if not txt:raise ProbeError("html_empty_text")
    probes=[{"anchor_id":k,"state":"literal_fragment_found" if norm(v) in txt else "literal_fragment_not_found"} for k,v in source.anchors]
    return {"method":"html_diagnostic_literal_fragments","state":"no_anchors_configured" if not probes else "all_fragments_observed" if all(x["state"]=="literal_fragment_found" for x in probes) else "some_fragments_not_observed","probes":probes,"normalized_text_sha256":sha256(txt.encode())}

def prior_hashes(registry,path):
    if path is None:return {}
    with open(path,"rb") as f:raw=f.read(BASELINE_MAX+1)
    if len(raw)>BASELINE_MAX:raise ProbeError("baseline_too_large")
    data=json.loads(raw)
    if data.get("catalog_sha256")!=CATALOG_SHA256 or data.get("schema_version")!=1:raise ProbeError("baseline_scope_invalid")
    out={}
    for row in data["observations"]:
        sid=row["source_id"]
        if sid not in registry or sid in out or row["source_url"]!=registry[sid].url:raise ProbeError("baseline_source_invalid")
        digest=row.get("body_sha256")
        if digest is not None and (not isinstance(digest,str) or not HEX64.fullmatch(digest)):raise ProbeError("baseline_digest_invalid")
        out[sid]=digest if row.get("access_status")=="accessible_matching_format" else None
    return out

def failed(source,reason,status=None):
    return {"source_id":source.id,"source_url":source.url,"kind":source.kind,"observed_at_utc":utc_now(),"http_status":status,"access_status":"not_verified","reason":reason,"body_sha256":None,"content_status":"not_observed","requires_human_review":True,"factual_freshness":"not_assessed"}

def observe(source,prior=None,transport=fetch):
    started=utc_now()
    try:
        r=transport(source)
        if r.status!=200:return failed(source,"redirect_not_followed" if 300<=r.status<400 else "http_non_200",r.status)
        if r.encoding!="identity":return failed(source,"encoded_body_not_accepted",r.status)
        if len(r.body)>source.cap:return failed(source,"body_too_large",r.status)
        if r.media not in ({"application/pdf"} if source.kind=="pdf" else {"text/html","application/xhtml+xml"}):return failed(source,"unexpected_content_type",r.status)
        diagnostics=anchor_report(source,r)
        digest=sha256(r.body)
        state="first_observation" if prior is None else "byte_identical_to_prior_observation" if digest==prior else "body_bytes_changed"
        # A previous byte observation is never a signed factual review. Report
        # accessible/changed only. Even identical bytes can contain outdated claims.
        return {"source_id":source.id,"source_url":source.url,"kind":source.kind,"observed_at_utc":started,"http_status":r.status,"access_status":"accessible_matching_format","body_sha256":digest,"body_bytes":len(r.body),"prior_observation_sha256":prior,"content_status":state,"diagnostics":diagnostics,"requires_human_review":True,"factual_freshness":"not_assessed"}
    except ProbeError as exc:return failed(source,str(exc))
    except Exception:return failed(source,"transport_or_parser_failed")

def worker(queue,source,prior):
    queue.put(observe(source,prior))

def bounded_observe(source,prior,max_seconds,worker_target=worker):
    # A subprocess enforces a hard wall-clock budget even on hanging DNS/read.
    ctx=mp.get_context("spawn")
    q=ctx.Queue(maxsize=1);p=ctx.Process(target=worker_target,args=(q,source,prior),daemon=True)
    p.start()
    started=time.monotonic()
    try:
        try:row=q.get(timeout=max_seconds)
        except Exception:return failed(source,"hard_wall_budget_or_worker_error")
        return row
    finally:
        p.join(timeout=min(0.1,max(0,max_seconds-(time.monotonic()-started))))
        if p.is_alive():p.terminate();p.join(timeout=0.4)
        if p.is_alive():p.kill();p.join(timeout=0.2)
        q.close();q.cancel_join_thread()

def run(registry,selected,prior):
    t=time.monotonic();obs=[]
    for sid in selected:
        s=registry[sid];remaining=TOTAL_SECONDS-(time.monotonic()-t)
        if remaining<=0:obs.append(failed(s,"total_budget_exhausted"));continue
        obs.append(bounded_observe(s,prior.get(sid),min(PER_SOURCE_SECONDS,remaining)))
    return {"schema_version":1,"catalog_version":CATALOG_VERSION,"catalog_sha256":CATALOG_SHA256,"created_at_utc":utc_now(),"observations":obs,"notes":["Operator-triggered public GET only; no provider or applicant data.","Byte-level comparisons can change due to layout or transient content. Prior snapshots are observations, not validated factual baselines.","An accessible document, matching fragment or identical bytes never proves factual freshness; a human checks exact program, year, and context.","Redirects were not followed. No automatic catalog or admissions decision updates."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog",type=Path,default=Path(__file__).resolve().parent/"catalog.json",help="exact pinned local catalog only")
    p.add_argument("--source",action="append",choices=sorted(SOURCE_IDS),help="select registered ID(s); defaults to ten reviewed sources")
    p.add_argument("--baseline",type=Path,help="optional prior local observation report; never a factual approval")
    args=p.parse_args()
    try:
        reg=load_registry(args.catalog)
        prev=prior_hashes(reg,args.baseline)
    except (ValueError,OSError,ProbeError,TypeError,KeyError) as e:
        p.error(str(e) if isinstance(e,ProbeError) else "invalid local catalog or baseline")
    selected=list(dict.fromkeys(args.source or list(reg.keys())))
    report=run(reg,selected,prev)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    # Any transport/format failure is a partial observation (process status 2), not acceptance.
    return 2 if any(r["access_status"]!="accessible_matching_format" for r in report["observations"]) else 0

if __name__=="__main__":raise SystemExit(main())

