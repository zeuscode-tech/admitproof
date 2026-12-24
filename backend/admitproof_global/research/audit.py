"""Reproducible operator smoke; published enum prompt only, with/without a compiled global registry."""
from __future__ import annotations
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import tempfile
from .api import Request
from .observation import PublicObserver
from .registry import seeds
from .store import Snapshots,utc
from .workflow import run

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--university',required=True);p.add_argument('--program')
    p.add_argument('--topic',choices=('deadline','language','tuition','scholarship','documents','application_fee'),default='deadline')
    p.add_argument('--online',action='store_true',help='Allow only the bounded, approved public source GETs.')
    p.add_argument('--source-register-only',action='store_true',help='Use reviewed university IDs and exact URLs, without pretending to test the ranked catalog or HTTP API.')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.source_register_only:
        if args.university not in seeds():p.error('The ID is not in the reviewed source register.')
        inst={'id':args.university}
    else:
        from admitproof_global.catalog import get_catalog
        with get_catalog() as cat:inst=cat.university(args.university)
        if inst is None:p.error('The ID is absent from the approved global catalog.')
    req=Request(university_id=args.university,program_id=args.program,question='What is the '+args.topic.replace('_',' ')+' requirement?')
    with tempfile.TemporaryDirectory(prefix='admitproof-public-smoke-') as td:
        out=run(req,inst,PublicObserver(Snapshots(Path(td)/'observations.sqlite3'),online=args.online))
    h=hashlib.sha256()
    for file in sorted(Path(__file__).parent.glob('*.py')):h.update(file.name.encode()+b'\0'+file.read_bytes()+b'\0')
    from .registry import SEED_SHA,LEGACY_SHA
    report={'schema_version':1,'research_implementation_sha256':h.hexdigest(),'reviewed_seed_sha256':SEED_SHA,'v2_seed_sha256':LEGACY_SHA,'sdk_versions':{'fi-instrumentation-otel':version('fi-instrumentation-otel'),'agent-learning-kit':version('agent-learning-kit')},'checked_at':utc(),'scope':'reviewed_official_source_register_workflow' if args.source_register_only else 'compiled_global_catalog_workflow','public_deployment_tested':False,'source_network_requested':args.online,'synthetic_input':True,'paid_provider_calls':0,'hosted_tracing':False,'university_id':args.university,'program_id':args.program,'topic':args.topic,
            **{k:out[k] for k in ('status','steps','source_checks','evidence','findings','next_steps','clarification_questions','trace','evaluation','limitations')}}
    text=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if args.output:args.output.write_text(text)
    else:print(text,end='')
    print(f"{out['status']} | {len(out['source_checks'])} source checks | {out['evaluation']['passed']}/{out['evaluation']['total']} local output invariants | {len(out['trace']['spans'])} captured spans",file=__import__('sys').stderr)
    return 1 if out['status']=='failed' else 0
if __name__=='__main__':raise SystemExit(main())
