#!/usr/bin/env python3
"""Check exact independent oracle and immutable v2 test/source bytes before acceptance."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ORACLE_SHA = '79cfea564ab70c48ea37080398fb4ea9e21202955fb6155cb1c3b8fe6e16a991'
BASELINE = '4719a63903d317372ed59d3fa9a7df7313afeaaf'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    oracle = HERE/'oracle-v3.json'
    if sha(oracle) != ORACLE_SHA:
        raise SystemExit('Independent v3 semantic acceptance oracle changed after freeze')
    data=json.loads(oracle.read_text())
    assert data['baseline_sha']==BASELINE and len(data['cases'])==66 and len({r['id'] for r in data['cases']})==66
    pins=json.loads((HERE/'v2-regression-pins.json').read_text())
    assert pins['baseline_sha']==BASELINE and pins['original_automated_tests']==157 and pins['original_browser_behaviors']==38
    mismatches=[name for name,h in pins['files'].items() if not (ROOT/name).is_file() or sha(ROOT/name)!=h]
    if mismatches:
        raise SystemExit('Original v2 immutable tests/data/oracle modified: '+', '.join(mismatches))
    print(f'Frozen independent v3 oracle {ORACLE_SHA}: 66 requirements; {len(pins["files"])} exact prior v2 test/source/data files preserved')


if __name__=='__main__':
    main()
