#!/usr/bin/env python3
"""Bind CI outputs to the checked-out commit; never include server logs or credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from public_manifest import scan_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--sha', required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if not re.fullmatch(r'[0-9a-f]{40}', args.sha):
        raise SystemExit('Expected full Git SHA')
    actual = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != args.sha:
        raise SystemExit('Evidence SHA does not match checked-out HEAD')
    root = args.directory.resolve(strict=True)
    required = {'independent-api.json', 'futureagi-evaluation.json', 'safety.json', 'supplemental.json', 'v2-report.json', 'v2-raw.json.gz', 'browser/manifest.json', 'browser-v2/manifest-v2.json', 'browser-v2-synthetic/manifest-v2.json'}
    entries = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise SystemExit('Symlink in evidence artifact')
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel == 'manifest.json':
            continue
        if rel not in required and not (Path(rel).parent.as_posix() in {'browser', 'browser-v2', 'browser-v2-synthetic'} and path.suffix == '.png'):
            raise SystemExit(f'Unexpected evidence artifact: {rel}')
        findings = scan_file(path, rel)
        if findings:
            raise SystemExit('Evidence scan failed: ' + ', '.join(findings))
        payload = path.read_bytes()
        entries.append({'path': rel, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
    if not required.issubset({entry['path'] for entry in entries}):
        raise SystemExit('Missing required measured evidence')
    v2 = json.loads((root / 'v2-report.json').read_text())
    if not (v2['cases_total'] == 48 and v2['cases_passed'] == 48 and v2['source_stable_during_run'] is True and v2['network_attempts'] == 0 and v2['hosted_exported'] is False and v2['llm_calls'] == 0):
        raise SystemExit('Expanded local reliability suite failed')
    supplemental = json.loads((root / 'supplemental.json').read_text())
    if not (supplemental['passed'] == supplemental['total'] >= 6 and supplemental['network_attempts'] == 0):
        raise SystemExit('Supplementary source/trace/privacy checks failed')
    safety = json.loads((root / 'safety.json').read_text())
    if not (safety['checks_passed'] >= 246 and safety['network_attempts'] == 0):
        raise SystemExit('Independent safety assertion count or egress gate failed')
    suites = [('browser','manifest.json',14,'live_backend_checked',True),
              ('browser-v2','manifest-v2.json',14,'synthetic_source_observations',False),
              ('browser-v2-synthetic','manifest-v2.json',2,'synthetic_source_observations',True)]
    png_count = 0
    for directory, name, minimum, field, expected in suites:
        browser = json.loads((root / directory / name).read_text())
        if browser.get(field) is not expected or not all(row.get('result') == 'pass' for row in browser['results']):
            raise SystemExit(f'Missing actual/labelled browser proof: {directory}')
        screenshots = {row['check'].removeprefix('screenshot ')+'.png': row['sha256'] for row in browser['results'] if row.get('sha256')}
        actual_pngs = {Path(row['path']).name: row['sha256'] for row in entries if Path(row['path']).parent.as_posix() == directory and row['path'].endswith('.png')}
        if len(actual_pngs) < minimum or screenshots != actual_pngs:
            raise SystemExit(f'Browser screenshot evidence mismatch: {directory}')
        png_count += len(actual_pngs)
    print(f'Validated {png_count} separate screenshot paths with exact suite manifests')
    (root / 'manifest.json').write_text(json.dumps({'git_sha': actual, 'scope': 'real local catalogue, synthetic profiles, separate preview fixtures; no hosted provider', 'files': entries}, indent=2)+'\n')
    print(f'Examined and hashed {len(entries)} synthetic evidence files for {actual}')


if __name__ == '__main__':
    main()
