import {test} from "node:test";
import assert from "node:assert/strict";
import {sourceCheckSummary} from "../components/global/source-status.ts";
const id="s_"+"a".repeat(32), time="2026-12-24T06:37:31.811546Z";
test("live HTTP success is not an admission or freshness conclusion",()=>{
 const s=sourceCheckSummary({status:"first_observation",snapshot_id:id,http_status:200,checked_at:time,version:1,attempts:1});
 assert.equal(s.label,"Page observed");assert.equal(s.detail,"HTTP 200 · 1 page attempt");assert.match(s.checked,/Check recorded/);assert.match(s.explanation,/not verified admission requirements/);
});
test("cached prior check clearly shows original date, not a new fetch",()=>{
 const s=sourceCheckSummary({status:"unchanged_bytes",snapshot_id:id,checked_at:time,cache_hit:true,version:1});
 assert.equal(s.checked,"Cached check from "+time);assert.equal(s.version,"Snapshot version: 1");
});
test("failed HTTP or parsing does not become observation, even when HTTP 200",()=>{
 const s=sourceCheckSummary({status:"unsupported_media",http_status:200,attempts:1,previous_checked_at:time,previous_version:2});
 assert.equal(s.label,"Unsupported response type");assert.equal(s.version,null);assert.match(s.previous,/Not a current check/);assert.match(s.explanation,/No current page snapshot/);
});
test("changed content stays under review",()=>{
 const s=sourceCheckSummary({status:"changed_bytes",snapshot_id:id,version:2,requires_review_after_change:true});
 assert.match(s.explanation,/human review/);assert.match(s.explanation,/No approved facts were automatically changed/);
});
test("invalid or unknown diagnostic metadata is not printed to the user",()=>{
 const s=sourceCheckSummary({status:"value containing secrets",checked_at:"name"+"@"+"example.org",diagnostic:{phase:"private"+"@"+"example.org",http_status:-1},attempts:-1,snapshot_id:"wrong"});
 assert.deepEqual(s,{label:"Source not confirmed",checked:"Observation time not recorded",detail:"",version:null,previous:null,explanation:"No current page snapshot. Published requirements remain unconfirmed by this check."});
});
test("blocked source check shows phase and HTTP response without asserting outage",()=>{
 const s=sourceCheckSummary({status:"robots_unavailable",attempts:0,diagnostic:{phase:"robots",http_status:403}});
 assert.equal(s.detail,"Robots policy · HTTP 403 · 0 page attempts");assert.match(s.explanation,/unconfirmed/);
});
test("cached diagnostic is bounded and timeouts remain non-factual",()=>{
 const s=sourceCheckSummary({status:"time_budget_exhausted",cache_hit:true,attempts:0,diagnostic:{phase:"shared_wait",reason:"shared_wait_deadline",elapsed_ms:1200}});
 assert.equal(s.detail,"Shared request · Shared request wait ended · 0 page attempts · Original check: 1.20 s");
 assert.match(s.explanation,/unconfirmed/);
});
test("shared robots decision shows original check time and zero dispatched page attempts",()=>{
 const s=sourceCheckSummary({status:"time_budget_exhausted",attempts:0,diagnostic:{phase:"robots",reason:"request_timeout",http_status:null,robots_cache_hit:true,robots_checked_at:time}});
 assert.match(s.detail,/Reused robots check from 2026-12-24/); assert.match(s.detail,/0 page attempts/);assert.match(s.explanation,/No current page snapshot/);
});
test("prototype-looking statuses are not interpreted as labels",()=>{
 const s=sourceCheckSummary({status:"constructor",diagnostic:{phase:"__proto__"}});
 assert.equal(s.label,"Source not confirmed");assert.equal(s.detail,"");
});
