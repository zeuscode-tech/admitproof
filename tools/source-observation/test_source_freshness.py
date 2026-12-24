import hashlib, io, json, pathlib, socket, tempfile, unittest
from unittest.mock import patch, Mock
from source_freshness import *

def sleeping_worker(q,s,p):
    time.sleep(5)

HERE=pathlib.Path(__file__).resolve().parent
CAT=HERE/"catalog.json"
class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=load_registry(CAT)
    def test_exact_reviewed_registry(self):
        self.assertEqual(set(self.registry),SOURCE_IDS)
        self.assertEqual(len(self.registry),10)
        self.assertEqual(sha256(CAT.read_bytes()),CATALOG_SHA256)
        self.assertEqual(sum(s.kind=="pdf" for s in self.registry.values()),2)
    def test_catalog_tamper_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"catalog.json"
            p.write_bytes(CAT.read_bytes().replace(b"https://oec.ujs.edu.cn",b"https://example.invalid",1))
            with self.assertRaisesRegex(ProbeError,"catalog_hash_mismatch"):load_registry(p)
    def test_unsafe_host_and_query(self):
        for url in ["http://oec.ujs.edu.cn/a","https://evil.invalid/a","https://oec.ujs.edu.cn:443/a","https://user@oec.ujs.edu.cn/a","https://oec.ujs.edu.cn/a?q=x","https://oec.ujs.edu.cn/a#x"]:
            with self.subTest(url=url),self.assertRaises(ProbeError):url_parts(Source("js_prog",url,"html",()))
    def test_dns_public_pinning(self):
        addr=(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",("8.8.8.8",443))
        with patch("socket.getaddrinfo",return_value=[addr,addr]):
            self.assertEqual(checked_addresses("oec.ujs.edu.cn"),[(socket.AF_INET,("8.8.8.8",443))])
        for ip in ["10.0.0.1","127.0.0.1","169.254.169.254","100.64.0.1","224.0.0.1","0.0.0.0"]:
            bad=(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",(ip,443))
            with self.subTest(ip=ip),patch("socket.getaddrinfo",return_value=[addr,bad]),self.assertRaisesRegex(ProbeError,"non_public_dns_answer"):
                checked_addresses("oec.ujs.edu.cn")
    def test_nonregistered_path_on_approved_host_rejected(self):
        with self.assertRaisesRegex(ProbeError,'registry_url_rejected'):
            url_parts(Source('js_prog','https://oec.ujs.edu.cn/unrelated-path','html',()))
    def test_ipv4_mapped_private_refused(self):
        ans=(socket.AF_INET6,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",("::ffff:127.0.0.1",443,0,0))
        with patch("socket.getaddrinfo",return_value=[ans]),self.assertRaises(ProbeError):checked_addresses("oec.ujs.edu.cn")
    def test_pinned_https_tls_sni(self):
        sock=Mock();sock.getpeername.return_value=("8.8.8.8",443)
        with patch("socket.socket",return_value=sock) as factory,patch("ssl.create_default_context") as ctx:
            conn=PinnedHTTPS("oec.ujs.edu.cn",(socket.AF_INET,("8.8.8.8",443)))
            conn.connect()
            sock.connect.assert_called_once_with(("8.8.8.8",443))
            ctx.return_value.wrap_socket.assert_called_once_with(sock,server_hostname="oec.ujs.edu.cn")
    def test_redirect_never_followed_transport(self):
        s=self.registry["js_prog"];conn=Mock()
        r=conn.getresponse.return_value;r.status=302;r.getheader.side_effect=lambda k: {"Content-Type":"text/html","Location":"https://evil.invalid/"}.get(k)
        with patch("source_freshness.checked_addresses",return_value=[(socket.AF_INET,("8.8.8.8",443))]),patch("source_freshness.PinnedHTTPS",return_value=conn) as factory:
            o=observe(s)
        self.assertEqual(o["reason"],"redirect_not_followed");self.assertEqual(factory.call_count,1)
        conn.request.assert_called_once();r.read.assert_not_called()
        self.assertIsNone(o["body_sha256"])
    def fixture_html(self):
        s=self.registry["js_prog"]
        b=("<html><main>"+" ".join(value for _,value in s.anchors)+"</main></html>").encode()
        return s,b
    def test_first_observed_not_fresh(self):
        s,b=self.fixture_html()
        o=observe(s,transport=lambda _:Response(200,"text/html","identity",b))
        self.assertEqual(o["access_status"],"accessible_matching_format")
        self.assertEqual(o["content_status"],"first_observation")
        self.assertEqual(o["factual_freshness"],"not_assessed")
        self.assertEqual(o["diagnostics"]["state"],"all_fragments_observed")
        self.assertTrue(o["requires_human_review"])
    def test_identical_bytes_not_factual_freshness(self):
        s,b=self.fixture_html()
        o=observe(s,sha256(b),transport=lambda _:Response(200,"text/html","identity",b))
        self.assertEqual(o["content_status"],"byte_identical_to_prior_observation")
        self.assertTrue(o["requires_human_review"])
        self.assertEqual(o["factual_freshness"],"not_assessed")
    def test_changed_html_missing_fragments_script_ignored(self):
        s,b=self.fixture_html()
        altered=b"<html><main>Different public text</main><script>"+b+b"</script></html>"
        o=observe(s,sha256(b),transport=lambda _:Response(200,"text/html","identity",altered))
        self.assertEqual(o["content_status"],"body_bytes_changed")
        self.assertEqual(o["diagnostics"]["state"],"some_fragments_not_observed")
        self.assertTrue(o["requires_human_review"])
    def test_sjtu_conflict_fragments_diagnostic_only(self):
        s=self.registry["sj_gcfees"]
        self.assertEqual(len(s.anchors),2)
        b=("<html><main>"+" ".join(v for _,v in s.anchors)+"</main></html>").encode()
        o=observe(s,transport=lambda _:Response(200,"text/html","identity",b))
        self.assertEqual(o["diagnostics"]["state"],"all_fragments_observed")
        self.assertEqual(o["factual_freshness"],"not_assessed")
    def test_pdf_bytes_only_and_block_page(self):
        s=self.registry["js_brochure"]
        good=observe(s,transport=lambda _:Response(200,"application/pdf","identity",b"%PDF-1.7\nsynthetic\n"))
        self.assertEqual(good["diagnostics"]["method"],"pdf_byte_digest_only")
        self.assertEqual(good["diagnostics"]["state"],"not_assessed")
        blocked=observe(s,transport=lambda _:Response(200,"text/html","identity",b"<html>blocked</html>"))
        self.assertEqual(blocked["reason"],"unexpected_content_type")
        fake=observe(s,transport=lambda _:Response(200,"application/pdf","identity",b"<html>blocked</html>"))
        self.assertEqual(fake["reason"],"pdf_magic_missing")
    def test_non200_no_body_evidence(self):
        s=self.registry["js_elig"]
        for code in (403,404,429,500):
            o=observe(s,transport=lambda _:Response(code,"text/html","identity",b"<html>blocked</html>"))
            self.assertEqual(o["access_status"],"not_verified")
            self.assertIsNone(o["body_sha256"])
    def test_caps_and_encodings(self):
        s=self.registry["js_prog"]
        for enc,body,why in [("gzip",b"x","encoded_body_not_accepted"),("identity",b"x"*(s.cap+1),"body_too_large")]:
            self.assertEqual(observe(s,transport=lambda _:Response(200,"text/html",enc,body))["reason"],why)
    def test_bounded_read_header_and_chunk_overflow(self):
        r=Mock();r.getheader.return_value="5000"
        with self.assertRaisesRegex(ProbeError,"body_too_large"):bounded_read(r,100)
        r.read.assert_not_called()
        r.getheader.return_value=None;r.read.return_value=b"a"*101
        with self.assertRaisesRegex(ProbeError,"body_too_large"):bounded_read(r,100)
        r.read.assert_called_once_with(101)
        r.getheader.return_value="50";r.read.return_value=b"a"
        with self.assertRaisesRegex(ProbeError,"incomplete_body"):bounded_read(r,100)
    def test_malformed_content(self):
        s=self.registry["js_prog"]
        for b in (b"",b"plain",b"<html></html>"):
            o=observe(s,transport=lambda _:Response(200,"text/html","identity",b))
            self.assertEqual(o["access_status"],"not_verified")
    def test_failure_and_invalid_baseline(self):
        s,b=self.fixture_html()
        def fail(_):raise socket.timeout()
        o=observe(s,transport=fail)
        self.assertEqual(o["access_status"],"not_verified")
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"prior.json"
            p.write_text(json.dumps({"schema_version":1,"catalog_sha256":CATALOG_SHA256,"observations":[{"source_id":s.id,"source_url":"https://different.invalid","body_sha256":"0"*64,"access_status":"accessible_matching_format"}]}))
            with self.assertRaisesRegex(ProbeError,"baseline_source_invalid"):prior_hashes(self.registry,p)
    def test_valid_prior_only_observation(self):
        s,b=self.fixture_html()
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"prior.json"
            o=observe(s,transport=lambda _:Response(200,"text/html","identity",b))
            p.write_text(json.dumps({"schema_version":1,"catalog_sha256":CATALOG_SHA256,"observations":[o]}))
            self.assertEqual(prior_hashes(self.registry,p),{s.id:sha256(b)})
    def test_hard_timeout_terminates_worker(self):
        q=Mock();q.get.side_effect=TimeoutError();p=Mock();p.is_alive.side_effect=[True,True]
        ctx=Mock();ctx.Queue.return_value=q;ctx.Process.return_value=p
        with patch("source_freshness.mp.get_context",return_value=ctx):
            row=bounded_observe(self.registry["js_prog"],None,0.1)
        self.assertEqual(row["reason"],"hard_wall_budget_or_worker_error");p.terminate.assert_called_once();p.kill.assert_called_once()

    def test_actual_child_wall_budget_with_sleep_fixture(self):
        started=time.monotonic()
        result=bounded_observe(self.registry['js_prog'],None,0.10,worker_target=sleeping_worker)
        self.assertLess(time.monotonic()-started,2.0)
        self.assertEqual(result['reason'],'hard_wall_budget_or_worker_error')
    def test_total_budget(self):
        sid="js_prog";second="js_elig"
        with patch("source_freshness.time.monotonic",side_effect=[0,0,TOTAL_SECONDS+1]),patch("source_freshness.bounded_observe",return_value={"synthetic":True}) as mocked:
            out=run(self.registry,[sid,second],{})
        mocked.assert_called_once();self.assertEqual(out["observations"][1]["reason"],"total_budget_exhausted")

if __name__=="__main__":unittest.main()

