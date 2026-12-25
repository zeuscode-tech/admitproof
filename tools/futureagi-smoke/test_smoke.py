"""Offline contract tests and one real fixed-case ASGI rehearsal. No hosted requests."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import rehearse
import run_case


class SafetyTests(unittest.TestCase):
    def test_no_applicant_url_key_or_upload_flags(self):
        for flag in ("--question", "--profile", "--endpoint", "--secret", "--send"):
            with self.subTest(flag=flag), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rehearse.main(["--out", "unused", flag, "not-used"])

    def test_transfer_preparation_needs_both_flags(self):
        for lone in ("--prepare-transfer", "--confirmed-free-isolated-observe"):
            with self.subTest(lone=lone), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rehearse.main(["--out", "unused", lone])

    def test_no_reuse_symlink_or_repo_output(self):
        with tempfile.TemporaryDirectory() as d:
            td = Path(d)
            link = td / "link"
            link.symlink_to(td / "new")
            for p in (td, link, rehearse.ROOT / "not-an-output"):
                with self.subTest(p=p), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    rehearse.main(["--out", str(p)])

    def test_worker_does_not_inherit_secrets_or_exporter_settings(self):
        sentinel = "UNRELATED_PRIVATE" + "_UNIT_SENTINEL"
        with patch.dict(os.environ, {"FI_API_KEY": sentinel, "OTEL_EXPORTER_OTLP_ENDPOINT": sentinel,
                                     "ADMITPROOF_CATALOG": sentinel, "HTTP_PROXY": sentinel}):
            env = rehearse.child_env(Path("/tmp/synthetic"))
            self.assertNotIn(sentinel, env.values())
            self.assertEqual(env["FI_AUTO_INSTRUMENT"], "0")
            self.assertEqual(env["OTEL_TRACES_EXPORTER"], "none")
            self.assertEqual(env["ADMITPROOF_RESEARCH_NETWORK"], "off")

    def test_dns_connect_and_datagram_attempts_denied(self):
        guard = run_case.NetworkBlock()
        for event in ("socket.getaddrinfo", "socket.connect", "socket.sendto", "socket.sendmsg"):
            with self.assertRaises(RuntimeError):
                guard(event, ())
        self.assertEqual(guard.attempts, 4)

    def test_dirty_checkout_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            subprocess.run(["git", "init", "-q", str(p)], check=True)
            subprocess.run(["git", "-C", str(p), "-c", "user.name=QA", "-c", "user.email=unit",
                            "commit", "--allow-empty", "-qm", "clean"], check=True)
            self.assertRegex(rehearse.checkout_sha(p), r"^[a-f0-9]{40}$")
            (p / "untracked").write_text("not in SHA")
            with self.assertRaisesRegex(ValueError, "clean"):
                rehearse.checkout_sha(p)


def fixture_span(events=("plan", "answer")):
    # Projection-policy fixture, not a hosted record and not the end-to-end case.
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import SpanLimits, TracerProvider
    from opentelemetry.sdk.trace.sampling import ALWAYS_ON
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    marker = "DO_NOT_EXPORT_THIS_PRIVATE_FIELD"
    provider = TracerProvider(sampler=ALWAYS_ON, resource=Resource({"private_resource": marker}), shutdown_on_exit=False,
                              span_limits=SpanLimits(max_events=100))
    exp = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exp))
    with provider.get_tracer("private.scope." + marker).start_as_current_span("AdmitProof.ask") as span:
        span.set_attribute("private_profile", marker)
        for n in events:
            span.add_event(n, {"private_event": marker})
    captured, = exp.get_finished_spans()
    provider.shutdown()
    return captured, marker


class ProjectionTests(unittest.TestCase):
    def test_packet_matches_real_span_and_drops_all_arbitrary_attributes(self):
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
        source, marker = fixture_span()
        b = run_case.project_span(source, "f" * 40, {"x": True})
        self.assertLessEqual(len(b), rehearse.MAX_PACKET)
        self.assertNotIn(marker.encode(), b)
        req = ExportTraceServiceRequest.FromString(b)
        rs, = req.resource_spans
        self.assertEqual({a.key for a in rs.resource.attributes}, {"project_name", "project_type", "service.name"})
        self.assertEqual(next(a.value.string_value for a in rs.resource.attributes if a.key == "project_name"),
                         "admitproof-synthetic-smoke")
        scope, = rs.scope_spans
        s, = scope.spans
        self.assertEqual(s.trace_id.hex(), format(source.context.trace_id, "032x"))
        self.assertEqual(s.span_id.hex(), format(source.context.span_id, "016x"))
        self.assertEqual((s.start_time_unix_nano, s.end_time_unix_nano), (source.start_time, source.end_time))
        self.assertEqual([(x.name, x.time_unix_nano) for x in s.events], [(e.name, e.timestamp) for e in source.events])
        self.assertTrue(all(len(x.attributes) == 0 for x in s.events))

    def test_unknown_event_refuses_packet(self):
        with self.assertRaisesRegex(ValueError, "Unexpected event"):
            run_case.project_span(fixture_span(("new_unreviewed_event",))[0], "f" * 40, {})

    def test_too_many_events_refuses_packet(self):
        with self.assertRaisesRegex(ValueError, "Unexpected source span"):
            run_case.project_span(fixture_span(tuple(["plan"] * 65))[0], "f" * 40, {})

    def test_freeform_identifiers_refused(self):
        with self.assertRaisesRegex(ValueError, "Unexpected source span"):
            run_case.project_span(fixture_span()[0], "not-a-commit", {})


class EntrypointTests(unittest.TestCase):
    def test_actual_fixed_application_and_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "run"
            sentinel = "SYNTHETIC_DO_NOT_COPY_LOCAL_TEST"
            p = subprocess.run([sys.executable, "-B", str(rehearse.HERE / "rehearse.py"), "--out", str(out)],
                               cwd=d, capture_output=True, timeout=120, env=dict(os.environ, FI_API_KEY=sentinel,
                               ADMITPROOF_CATALOG=sentinel, OTEL_EXPORTER_OTLP_ENDPOINT=sentinel))
            self.assertEqual(p.returncode, 0, p.stderr.decode())
            self.assertEqual({f.name for f in out.iterdir()}, {"local-case.json", "manifest.json"})
            manifest = json.loads((out / "manifest.json").read_text())
            report_data = (out / "local-case.json").read_bytes()
            local = json.loads(report_data)
            self.assertEqual(hashlib.sha256(report_data).hexdigest(), manifest["case_report_sha256"])
            self.assertNotIn(sentinel.encode(), report_data + (out / "manifest.json").read_bytes() + p.stdout + p.stderr)
            self.assertEqual(stat.S_IMODE((out / "local-case.json").stat().st_mode), 0o600)
            self.assertTrue(local["passed"])
            self.assertEqual(local["git_sha"], rehearse.checkout_sha(rehearse.ROOT))
            self.assertEqual((manifest["case_id"], local["network_attempts"]), ("V2-13", 0))
            self.assertEqual((len(local["local_checks"]), sum(local["local_checks"].values())), (14, 14))
            self.assertEqual(local["trace"]["spans"], 1)
            self.assertGreater(local["trace"]["events"], 0)
            self.assertRegex(local["trace"]["trace_id"], r"^[a-f0-9]{32}$")
            self.assertEqual([c["amount"] for c in local["selected_facts"]["housing_subsidy_candidates"]], [1000, 1100])
            self.assertIsNone(local["selected_facts"]["resolved"])
            self.assertEqual(local["selected_facts"]["proof_of_funds"], {"amount": 100000, "currency": "CNY"})
            self.assertIsNone(manifest["transfer_packet"])
            self.assertEqual((manifest["hosted_ingest"], manifest["hosted_readback"], manifest["hosted_eval"]),
                             ("not_attempted", "not_verified", "not_run"))


if __name__ == "__main__":
    unittest.main()
