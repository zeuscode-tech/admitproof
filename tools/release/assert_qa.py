#!/usr/bin/env python3
"""Fail CI on independent QA regressions instead of merely uploading JSON."""
import argparse
import json
from pathlib import Path


def require(value, message):
    if not value:
        raise SystemExit(message)


def validate(report, reliability):
    gold = report['gold']
    adversarial = report['adversarial']
    require(len(gold) >= 10 and len({x['id'] for x in gold}) == len(gold), 'Missing or duplicated independent gold tests')
    require(len(adversarial) >= 6 and len({x['id'] for x in adversarial}) == len(adversarial), 'Missing or duplicated adversarial tests')
    require(all(x['passed'] is True for x in gold + adversarial), 'Independent API QA contains a failed case')
    require(all(x['required_refs'] == x['required_refs_present'] for x in gold), 'Independent API QA has missing evidence refs')
    require(report['contract']['evidence_lookup_count'] >= 113, 'Approved evidence coverage regressed')
    require(report['contract']['verified_program_count'] == 5, 'Five-programme release scope changed without approval')
    require(report['network_attempts'] == 0, 'Independent QA attempted egress')
    require(reliability['measured'] is True and reliability['total'] >= 10, 'Missing local measured evaluation')
    require(reliability['passed'] == reliability['total'], 'Evaluation case failed')
    require(reliability['controls_total'] >= 4 and reliability['controls_blocked'] == reliability['controls_total'], 'Invalid response control escaped')
    require(reliability['metrics']['local_fi_spans'] == reliability['total'], 'Real Future AGI trace missing')
    require(reliability['remote_exported'] is False and reliability['network_attempts'] == 0 and reliability['llm_calls'] == 0, 'Non-local provider activity')
    require(reliability['catalog_sha256'] == report['catalog_expected_sha256'] and reliability['oracle_sha256'] == report['oracle_expected_sha256'], 'Wrong catalogue/oracle evaluated')
    print(f"Verified independent API: {len(gold)} gold + {len(adversarial)} adversarial; Future AGI local eval: {reliability['passed']}/{reliability['total']}; invalid response controls: {reliability['controls_blocked']}/{reliability['controls_total']}; no egress")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--reliability', type=Path, required=True)
    args = parser.parse_args()
    validate(json.loads(args.report.read_text()), json.loads(args.reliability.read_text()))


if __name__ == '__main__':
    main()
