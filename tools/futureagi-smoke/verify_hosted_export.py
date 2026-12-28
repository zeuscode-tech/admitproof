#!/usr/bin/env python3
"""Offline verification of one actual Future AGI raw trace export against a local packet.

The input export may contain private service identifiers. Output only a strict
public synthetic projection. This utility never contacts Future AGI, evaluates
with a hosted model, accepts credentials, edits the local manifest or uploads.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read_limited(path, limit):
    p = Path(path)
    require(not p.is_symlink() and p.is_file() and p.stat().st_size <= limit, "Invalid input file")
    data = p.read_bytes()
    require(len(data) <= limit, "Input too large")
    return data


def verify(local_bytes, manifest_bytes, packet_bytes, export_bytes):
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
    local, manifest, exported = map(json.loads, (local_bytes, manifest_bytes, export_bytes))
    require(local['passed'] is True and local['network_attempts'] == 0, 'Local case failed or made network attempts')
    require(manifest['case_report_sha256'] == digest(local_bytes), 'Local report hash mismatch')
    require(manifest['transfer_packet']['sha256'] == digest(packet_bytes), 'Local packet hash mismatch')
    require(manifest['transfer_packet']['bytes'] == len(packet_bytes), 'Local packet size mismatch')
    sha, case = local['git_sha'], local['case_id']
    require(re.fullmatch(r'[0-9a-f]{40}', sha) and case == 'V2-13', 'Unexpected release or case')
    require(manifest['git_sha'] == sha and manifest['case_id'] == case, 'Manifest case or SHA mismatch')
    checks = local['local_checks']
    require(len(checks) == 14 and all(v is True for v in checks.values()), 'Local checks incomplete')
    require(local['hosted_eval'] == 'not_run' and manifest['hosted_eval'] == 'not_run', 'Incorrect local evidence label')
    request = ExportTraceServiceRequest.FromString(packet_bytes)
    spans = [s for rs in request.resource_spans for ss in rs.scope_spans for s in ss.spans]
    require(len(spans) == 1, 'Expected one packet span')
    planned = spans[0]
    trace = exported['trace']
    rows = exported['observation_spans']
    require(len(rows) == 1 and exported['summary']['total_spans'] == 1, 'Unexpected hosted span count')
    span = rows[0]['observation_span']
    trace_id, span_id = local['trace']['trace_id'], local['trace']['span_id']
    require(planned.trace_id.hex() == trace_id == trace['id'].replace('-', ''), 'Trace ID mismatch')
    require(planned.span_id.hex() == span_id == span['id'], 'Span ID mismatch')
    require(planned.name == span['name'] == trace['name'] == 'AdmitProof.ask', 'Span name mismatch')
    require(not any(x for x in (trace['input'],trace['output'],span['input'],span['output'])), 'Unexpected input/output payload')
    attrs = dict(span['span_attributes'])
    expected = {'admitproof.case_id':case,'admitproof.git_sha':sha,'admitproof.synthetic':True,
        'admitproof.eval_mode':'local_alk_equals','admitproof.local_checks_passed':14,'admitproof.local_checks_total':14}
    require(attrs == expected, 'Unexpected hosted attributes')
    events = span['span_events']
    names = [e['name'] for e in events]
    require(names == [e.name for e in planned.events] and len(names) == local['trace']['events'] == 24, 'Event sequence mismatch')
    require(all(not e['attributes'] for e in events), 'Unexpected hosted event attributes')
    require(span['total_tokens'] == 0 and span['cost'] == 0 and exported['summary']['total_cost'] == 0, 'Nonzero model token/cost receipt')
    require(span['status'] in ('UNSET','OK') and exported['summary']['error_count'] == 0, 'Unexpected hosted error status')
    require(rows[0]['eval_scores'] == [], 'Unexpected hosted eval result')
    return {'schema':1,'mode':'hosted_observe_raw_export_verified_against_local_packet','synthetic':True,
        'case_id':case,'tested_git_sha':sha,'trace_id':trace_id,'span_id':span_id,
        'span_name':span['name'],'span_status':span['status'],'start_time_utc':span['start_time'],
        'duration_ms':span['latency_ms'],'spans':1,'events':len(names),'workflow_event_names':names,
        'local_eval':{'mode':'local_alk_equals','passed':14,'total':14},'hosted_eval':'not_run',
        'tokens':0,'reported_trace_cost':0,'raw_export_sha256':digest(export_bytes),
        'case_report_sha256':digest(local_bytes),'transfer_packet_sha256':digest(packet_bytes),
        'private_original':'not_published','no_applicant_input_output':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-case',required=True);parser.add_argument('--manifest',required=True)
    parser.add_argument('--packet',required=True);parser.add_argument('--export',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    receipt=verify(read_limited(args.local_case,65536),read_limited(args.manifest,65536),
        read_limited(args.packet,8192),read_limited(args.export,65536))
    path=Path(args.out)
    with path.open('x',encoding='utf-8') as out:
        json.dump(receipt,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS: exact trace/span IDs, event sequence, SHA, 14 local checks, no payload, no hosted eval/model cost.')

if __name__=='__main__':
    main()
