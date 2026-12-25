#!/usr/bin/env python3
"""Run the fixed synthetic AdmitProof case locally. This tool has no upload mode."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAX_PACKET = 8192
CASE = "V2-13"


def checkout_sha(root):
    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "core.fsmonitor=false", "-C", str(root), *args],
            env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull},
            stderr=subprocess.DEVNULL, text=True, timeout=15).strip()

    sha = git("rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or Path(git("rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("Run from a complete Git checkout.")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Use a clean, committed checkout so the SHA identifies the run.")
    return sha


def emit(path, data):
    # Files have fixed names in a newly created private directory.
    with open(path, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as f:
        f.write(data)


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def child_env(tmp):
    # Do not pass applicant settings, user configuration, API keys, agents or exporter settings.
    return {"PATH": os.defpath, "HOME": str(tmp), "TMPDIR": str(tmp),
            "XDG_CACHE_HOME": str(tmp / "cache"), "FI_AUTO_INSTRUMENT": "0",
            "LITELLM_LOCAL_MODEL_COST_MAP": "True", "ADMITPROOF_RESEARCH_NETWORK": "off",
            "OTEL_TRACES_EXPORTER": "none", "OTEL_METRICS_EXPORTER": "none",
            "OTEL_LOGS_EXPORTER": "none", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--out", type=Path, required=True, help="New directory OUTSIDE the repository.")
    ap.add_argument("--prepare-transfer", action="store_true", help="Also save one redacted OTLP packet; still no upload.")
    ap.add_argument("--confirmed-free-isolated-observe", action="store_true",
                    help="I verified the isolated workspace, free allowance and disabled paid automations.")
    args = ap.parse_args(argv)
    if args.prepare_transfer != args.confirmed_free_isolated_observe:
        ap.error("Transfer preparation requires both flags. Omit both for the normal offline rehearsal.")
    out = args.out.resolve()
    if out.is_relative_to(ROOT) or out.exists() or args.out.is_symlink() or not out.parent.is_dir():
        ap.error("--out must be a new directory with an existing parent, outside the checkout.")

    sha = checkout_sha(ROOT)
    with tempfile.TemporaryDirectory(prefix="admitproof-one-case-") as raw:
        tmp = Path(raw)
        command = [sys.executable, "-I", "-B", str(HERE / "run_case.py"), sha]
        if args.prepare_transfer:
            command.append("prepare-transfer")
        p = subprocess.run(command, cwd=tmp, env=child_env(tmp), stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=False)
        if p.returncode or not (tmp / "result.json").is_file():
            reason = {3: "frozen inputs or package versions did not match", 4: "the real local application or SDK was unavailable",
                      5: "a prohibited network operation was attempted"}.get(p.returncode, "the worker did not complete")
            raise ValueError("No accepted rehearsal: " + reason + ". Check the pinned environment and run the backend tests.")
        report = json.loads((tmp / "result.json").read_bytes())
        if checkout_sha(ROOT) != sha or report["git_sha"] != sha:
            raise ValueError("Source changed during the rehearsal.")
        report_data = json_bytes(report)
        packet = None
        if report["passed"] and args.prepare_transfer:
            packet = (tmp / "one-trace.pb").read_bytes()
            if not 0 < len(packet) <= MAX_PACKET:
                raise ValueError("Invalid packet size; not saving.")
        manifest = {"schema": 1, "case_id": CASE, "git_sha": sha,
                    "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                    "mode": "synthetic_local_rehearsal", "result": "pass" if report["passed"] else "fail",
                    "hosted_ingest": "not_attempted", "hosted_readback": "not_verified",
                    "hosted_eval": "not_run", "network_attempts": report["network_attempts"],
                    "case_report_sha256": hashlib.sha256(report_data).hexdigest(), "transfer_packet": None}
        if packet is not None:
            manifest["transfer_packet"] = {"file": "one-trace.pb", "bytes": len(packet), "spans": 1,
                                           "sha256": hashlib.sha256(packet).hexdigest(), "state": "prepared_not_sent"}
        out.mkdir(mode=0o700)
        emit(out / "local-case.json", report_data)
        if packet is not None:
            emit(out / "one-trace.pb", packet)
        emit(out / "manifest.json", json_bytes(manifest))
        n = sum(report["local_checks"].values())
        print(f"{CASE}: {n}/{len(report['local_checks'])} local checks; SHA {sha}; hosted trace and hosted eval NOT RUN.")
        return 0 if report["passed"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # Do not echo paths, subprocess output, credentials or unexpected data.
        msg = str(exc) if type(exc) is ValueError and str(exc).startswith(("Run from", "Use a clean", "No accepted", "Source changed", "Invalid packet")) else "Cannot complete rehearsal; check checkout, dependencies and output directory."
        print(msg, file=sys.stderr)
        sys.exit(2)
