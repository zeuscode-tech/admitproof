"""Control fixtures for the private-export verifier; never represented as hosted evidence."""
import copy
import hashlib
import json
import unittest

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from verify_hosted_export import verify


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def control():
    case='V2-13'; revision='a'*40; tid='1'*32; sid='2'*16
    names=['plan']*23+['answer']
    req=ExportTraceServiceRequest()
    span=req.resource_spans.add().scope_spans.add().spans.add(trace_id=bytes.fromhex(tid),span_id=bytes.fromhex(sid),name='AdmitProof.ask')
    for name in names: span.events.add(name=name)
    packet=req.SerializeToString()
    local=encoded({'passed':True,'network_attempts':0,'git_sha':revision,'case_id':case,'local_checks':{str(i):True for i in range(14)},'hosted_eval':'not_run','trace':{'trace_id':tid,'span_id':sid,'events':24}})
    manifest=encoded({'case_report_sha256':sha(local),'transfer_packet':{'sha256':sha(packet),'bytes':len(packet)},'git_sha':revision,'case_id':case,'hosted_eval':'not_run'})
    attrs={'admitproof.case_id':case,'admitproof.git_sha':revision,'admitproof.synthetic':True,'admitproof.eval_mode':'local_alk_equals','admitproof.local_checks_passed':14,'admitproof.local_checks_total':14}
    export={'trace':{'id':tid,'name':'AdmitProof.ask','input':None,'output':None,'project':'PRIVATE_PROJECT_MARKER'},'observation_spans':[{'observation_span':{'id':sid,'name':'AdmitProof.ask','input':None,'output':None,'org_id':'PRIVATE_ORG_MARKER','span_attributes':attrs,'span_events':[{'name':x,'attributes':{}} for x in names],'total_tokens':0,'cost':0,'status':'UNSET','start_time':'2026-01-01T00:00:00Z','latency_ms':10},'eval_scores':[]}],'summary':{'total_spans':1,'total_cost':0,'error_count':0}}
    return local,manifest,packet,export


class TestHostedExport(unittest.TestCase):
    def test_projection_drops_private_identifiers(self):
        local,manifest,packet,export=control()
        result=verify(local,manifest,packet,encoded(export))
        self.assertEqual(result['events'],24)
        self.assertEqual(result['hosted_eval'],'not_run')
        self.assertNotIn('PRIVATE_',json.dumps(result))

    def test_rejects_mismatched_or_unsafe_data(self):
        local,manifest,packet,export=control()
        for name, mutate in [
            ('trace',lambda e:e['trace'].__setitem__('id','3'*32)),
            ('span',lambda e:e['observation_spans'][0]['observation_span'].__setitem__('id','4'*16)),
            ('raw_profile',lambda e:e['trace'].__setitem__('input','PRIVATE')),
            ('event',lambda e:e['observation_spans'][0]['observation_span']['span_events'][0].__setitem__('name','wrong')),
            ('event_private',lambda e:e['observation_spans'][0]['observation_span']['span_events'][0].__setitem__('attributes',{'private':True})),
            ('attr',lambda e:e['observation_spans'][0]['observation_span']['span_attributes'].__setitem__('unexpected','PRIVATE')),
            ('cost',lambda e:e['observation_spans'][0]['observation_span'].__setitem__('cost',1)),
            ('hosted_eval',lambda e:e['observation_spans'][0].__setitem__('eval_scores',[{'score':1}])),
            ('error',lambda e:e['observation_spans'][0]['observation_span'].__setitem__('status','ERROR')),
            ('span_count',lambda e:e['summary'].__setitem__('total_spans',2))]:
            with self.subTest(name=name):
                changed=copy.deepcopy(export);mutate(changed)
                with self.assertRaises(ValueError): verify(local,manifest,packet,encoded(changed))
        with self.assertRaises(ValueError):verify(local,manifest,packet+b'x',encoded(export))
        with self.assertRaises(ValueError):verify(local+b' ',manifest,packet,encoded(export))
