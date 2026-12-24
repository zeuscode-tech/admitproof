#!/usr/bin/env python3
"""Explicit source/evidence allowlist, fail-closed local checks, deterministic manifest.

This is a narrowly scoped pre-publication check, not a claim that arbitrary secrets
or personal information are detectable. A human still reviews source rights and video.
Never run against the parent workspace, and never print matching content.
"""
import argparse
import hashlib
import gzip
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib

MANIFEST = 'RELEASE-MANIFEST.json'
TOP_FILES = {'.gitignore', 'README.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md'}
TOP_DIRS = {'.github', 'backend', 'frontend', 'docs', 'qa', 'tools'}
EXCLUDED_DIRS = {'.git', '.venv', 'node_modules', '.next', '.pytest_cache', '__pycache__', '.cache', 'test-results', 'playwright-report', 'coverage', '.aws', '.ssh', '.codex', '.agents'}
EXCLUDED_NAMES = {'.DS_Store', '.npmrc', '.pypirc', '.netrc', 'credentials.json', 'service-account.json'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.pyd', '.tsbuildinfo', '.sqlite3', '.sqlite', '.db', '.pem', '.key', '.p12', '.pfx', '.crt', '.zip', '.gz', '.tgz', '.tar', '.mp4', '.mov', '.webm', '.pdf', '.xlsx', '.xls', '.xlsm'}
PUBLIC_SUFFIXES = {'.py', '.md', '.txt', '.lock', '.json', '.mjs', '.js', '.ts', '.tsx', '.css', '.yml', '.yaml', '.sh'}
MAX_BYTES = 5 * 1024 * 1024
MAX_DECOMPRESSED = 16 * 1024 * 1024
# CI's specifically named structured synthetic raw evaluation, not arbitrary archives.
ALLOWED_CI_GZIP = {'v2-raw.json.gz'}

SIGNATURES = {
    'private-key': r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----',
    'github-token': r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b',
    'api-secret-key': r'\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{24,}\b',
    'stripe-live-key': r'\b(?:sk|rk|pk)_live_[A-Za-z0-9]{20,}\b',
    'aws-key': r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b',
    'slack-token': r'\bxox[baprs]-[A-Za-z0-9-]{16,}\b',
    'google-private-api-key': r'\bAIza[0-9A-Za-z_-]{35}\b',
    'jwt-like-token': r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{12,}\b',
    'credential-url': r'(?i)\b(?:https?|postgres(?:ql)?|redis|mysql)://[^/@\s"\']+:[^/@\s"\']+@',
    'bearer-value': r'(?i)\bBearer\s+[A-Za-z0-9_./+=-]{20,}',
    'credential-assignment': r'(?i)\b(?:api[_-]?key|api[_-]?secret|access[_-]?token|auth[_-]?token|password|client[_-]?secret|private[_-]?key)["\']?\s*[:=]\s*["\'][A-Za-z0-9_/+*.=-]{12,}["\']',
    'specific-machine-path': r'(?i)/(?:workspace/scratch/|home/agent/|Users/[^/\s"\']+/)',
    'email-address': r'\b[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[a-zA-Z]{2,}\b',
}

# Exact intentionally invalid security-test strings, and only in their intended files.
# Never blanket-allow a test directory, provider prefix, domain or email pattern.
ALLOW_EXACT = {
    ('frontend/tests/domain.test.mjs', 'credential-url'): {'https://' + 'student:o' + '@'},
    ('frontend/tests/domain.test.mjs', 'email-address'): {'o' + '@' + 'oec.ujs.edu.cn'},
    ('tools/source-observation/test_source_freshness.py', 'email-address'): {'user' + '@' + 'oec.ujs.edu.cn'},
    ('qa/independent-api-qa.py', 'email-address'): {'qa-example.invalid' + '@' + 'example.invalid'},
    ('qa/root-safety-check.py', 'email-address'): {'qa-privacy-sentinel' + '@' + 'example.invalid'},
    ('backend/tests/test_research_agent.py', 'email-address'): {x + '@' + 'example.invalid' for x in ('private-test', 'privacy-check', 'secret-key')},
    ('qa/eval-v2/supplemental-final.py', 'email-address'): {'qa-probe-never-echo' + '@' + 'example.invalid'},
    ('backend/tests/test_v3_independent_transport.py','credential-url'): {'https://'+'user:secret'+'@'},
    ('backend/tests/test_v3_independent_transport.py','email-address'): {'secret'+'@'+'www.example.edu'},
    ('backend/tests/test_v3_independent_research_jobs.py','email-address'): {'synthetic-no-echo'+'@'+'example.invalid'},
    ('backend/tests/test_global_catalog.py','email-address'): {'private-v3-check'+'@'+'example.invalid'},
    ('backend/tests/test_global_workspace.py','email-address'): {'synthetic'+'@'+'example.invalid'},
    ('tools/global-catalogue/test_ingest.py','email-address'): {'u'+'@'+'university.example.org'},
    ('frontend/tests/global-domain.test.mjs','credential-url'): {'https://'+'name:secret'+'@'},
    ('frontend/tests/global-domain.test.mjs','email-address'): {'secret'+'@'+'example.edu'},
}


def excluded(parts):
    filename = parts[-1]
    if filename == '.env.example' and parts == ('frontend', '.env.example'):
        return False
    if any(x in EXCLUDED_DIRS for x in parts):
        return True
    if filename in EXCLUDED_NAMES or filename.startswith('.env'):
        return True
    return Path(filename).suffix.lower() in EXCLUDED_SUFFIXES


def approved(rel):
    p = Path(rel)
    parts = p.parts
    if p.is_absolute() or '..' in parts or not parts:
        return False
    if excluded(parts):
        return False
    if len(parts) == 1:
        return rel in TOP_FILES or rel == MANIFEST
    if parts[0] not in TOP_DIRS:
        return False
    if parts[0] == '.github':
        return rel == '.github/workflows/ci.yml'
    if any(part.startswith('.') for part in parts[1:-1]):
        return False
    if p.name.startswith('.'):
        return rel in ('backend/.gitignore', 'frontend/.gitignore', 'frontend/.env.example')
    if rel == 'qa/eval-v3/oracle-v3.sha256':
        return True
    if p.suffix.lower() == '.png':
        return parts[0] == 'qa'
    if p.suffix.lower() == '.log':
        return parts[0] == 'qa'
    return p.suffix.lower() in PUBLIC_SUFFIXES


def png_findings(data, rel):
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return [f'{rel}: invalid PNG signature']
    i, end = 8, False
    while i + 12 <= len(data):
        size, kind = struct.unpack('>I4s', data[i:i+8]); i += 8
        if i + size + 4 > len(data):
            return [f'{rel}: truncated PNG']
        body = data[i:i+size]
        crc = struct.unpack('>I', data[i+size:i+size+4])[0]; i += size + 4
        if zlib.crc32(kind + body) & 0xffffffff != crc:
            return [f'{rel}: invalid PNG checksum']
        if kind in (b'tEXt', b'zTXt', b'iTXt', b'eXIf'):
            return [f'{rel}: screenshot contains metadata/text; review original and omit metadata before publication']
        if kind == b'IEND':
            end = True
            break
    return [] if end and i == len(data) else [f'{rel}: trailing or invalid PNG data']


def scan_file(path, rel):
    if path.is_symlink() or not path.is_file():
        return [f'{rel}: must be regular file']
    if path.stat().st_size > MAX_BYTES:
        return [f'{rel}: file exceeds 5 MiB public-source limit']
    data = path.read_bytes()
    if rel in ALLOWED_CI_GZIP:
        try:
            with gzip.open(path, 'rb') as stream:
                data = stream.read(MAX_DECOMPRESSED + 1)
            if len(data) > MAX_DECOMPRESSED:
                return [f'{rel}: decompressed evaluation exceeds limit']
            if not isinstance(json.loads(data), list):
                return [f'{rel}: raw evaluation is not a JSON list']
        except (OSError, EOFError, ValueError):
            return [f'{rel}: invalid compressed JSON evaluation']
    if path.suffix.lower() == '.png':
        return png_findings(data, rel)
    if b'\x00' in data:
        return [f'{rel}: unreviewed binary file']
    try:
        body = data.decode('utf-8')
    except UnicodeDecodeError:
        return [f'{rel}: unexpected non-UTF8 file']
    findings = []
    for name, pattern in SIGNATURES.items():
        for match in re.finditer(pattern, body):
            if match.group() in ALLOW_EXACT.get((rel, name), set()):
                continue
            line = body.count('\n', 0, match.start()) + 1
            findings.append(f'{rel}:{line}: {name}')
    return findings


def files(root, tracked):
    if tracked:
        top = subprocess.check_output(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], text=True).strip()
        if Path(top).resolve() != root:
            raise SystemExit('Refusing to scan a parent Git repository')
        names = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode().split('\x00')
        return sorted(set(name for name in names if name))
    result = []
    for base, dirs, names in os.walk(root, followlinks=False):
        path = Path(base)
        dirs[:] = sorted(d for d in dirs if not excluded((path / d).relative_to(root).parts))
        if any((path / d).is_symlink() for d in dirs):
            raise SystemExit(f'Symlink under public source: {path.relative_to(root)}')
        for name in names:
            rel = (path / name).relative_to(root)
            if not excluded(rel.parts):
                result.append(rel.as_posix())
    return sorted(result)


def inventory(root, tracked):
    root = root.resolve(strict=True)
    names = files(root, tracked)
    if not {'README.md', 'backend/requirements.lock', 'frontend/package-lock.json', 'LICENSE', 'THIRD_PARTY_NOTICES.md'}.issubset(names):
        raise SystemExit('Missing required release source files. Confirm original-code license before public release.')
    entries, findings = [], []
    for rel in names:
        if rel == MANIFEST:
            continue
        if not approved(rel):
            findings.append(f'{rel}: outside or excluded by public-source allowlist')
            continue
        path = root / rel
        bad = scan_file(path, rel)
        findings.extend(bad)
        if not bad:
            data = path.read_bytes()
            entries.append({'path': rel, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    if findings:
        raise SystemExit('\n'.join(findings))
    if tracked and MANIFEST not in names:
        raise SystemExit('Manifest is not tracked')
    return entries


def payload(entries):
    return {'schema': 2,
            'status': 'source_and_evidence_inventory_not_a_submission_or_ci_attestation',
            'scope': 'AdmitProof v3 source, global index and scoped reviewed evidence, synthetic QA; actual coverage and external limitations in release report',
            'excluded': ['manifest itself', 'credentials and machine state', 'dependency/cache/build directories', 'database files', 'archives/video', 'unapproved binary files'],
            'source_and_evidence_files': entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('write', 'verify', 'paths'))
    parser.add_argument('--tracked', action='store_true', help='Inventory exact Git tracked tree; reject excluded paths')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    if args.mode == 'write' and args.tracked:
        parser.error('Generate from approved source inventory before staging, verify tracked afterward')
    root = args.root.resolve(strict=True)
    entries = inventory(root, args.tracked)
    path = root / MANIFEST
    expected = payload(entries)
    if args.mode == 'write':
        if path.is_symlink():
            raise SystemExit('Manifest may not be a symlink')
        path.write_text(json.dumps(expected, ensure_ascii=False, indent=2)+'\n')
    else:
        if scan_file(path, MANIFEST):
            raise SystemExit('Manifest failed safety scan')
        if json.loads(path.read_text()) != expected:
            raise SystemExit('Public release manifest stale or inconsistent; regenerate after approved changes.')
    if args.mode == 'paths':
        sys.stdout.buffer.write(('\0'.join([x['path'] for x in entries]+[MANIFEST])+'\0').encode())
    else:
        print(f'{len(entries)} source/evidence entries {args.mode}d; automated signature scan clean. Manual review still required.')


if __name__ == '__main__':
    main()
