export const EMPTY_PROFILE = Object.freeze({ielts:"",ieltsType:"academic",listening:"",reading:"",writing:"",speaking:"",diploma:"",subjects:[],budget:"",currency:"CNY"});
export const SAMPLE_PROFILE = Object.freeze({...EMPTY_PROFILE,ielts:"6.0",diploma:"secondary_school",budget:"26000"});
export const AXES = {funding:"Money & funding",language:"Language",csca:"CSCA",diploma:"Diploma",documents:"Documents",other:"Other criteria"};
export const STATUS = {met:"Minimum met",not_met:"Not met",documented:"Published",unknown:"Needs information",conflict:"Sources disagree"};
const validStatuses = new Set(Object.keys(STATUS));
export function profilePayload(f) {
 const out = {};
 function band(x){if(x===""||x==null)return undefined;const n=Number(x); if(!Number.isFinite(n)||n<0||n>9||Math.trunc(2*n)!==2*n)throw new Error("IELTS bands must be from 0 to 9 in half-band steps.");return n}
 const overall=band(f.ielts), components={}; for(const k of ["listening","reading","writing","speaking"]){const n=band(f[k]);if(n!==undefined)components[k]=n}
 if(overall!==undefined&&Object.keys(components).length===4&&Math.round(Object.values(components).reduce((x,y)=>x+y,0)/2)/2!==overall)throw new Error("The IELTS overall does not match these four components. Check your score report.");
 if(overall!==undefined)out.ielts_overall=overall;
 if(overall!==undefined||Object.keys(components).length)out.ielts_type=f.ieltsType;
 if(Object.keys(components).length)out.ielts_components=components;
 if(f.diploma)out.diploma_type=f.diploma;
 if(f.subjects?.length)out.csca_subjects=[...new Set(f.subjects)];
 if(f.budget!==""){const amt=String(f.budget).trim();if(!/^\d+(\.\d{1,2})?$/.test(amt)||Number(amt)>100000000)throw new Error("Enter a non-negative annual tuition budget, up to two decimals.");out.budget={amount:amt,currency:f.currency};}

 if(f.cscaScores && typeof f.cscaScores==="object"){
   const scores={};for(const [k,v] of Object.entries(f.cscaScores)){if(v===""||v==null)continue;const n=Number(v);if(!/^\d+(\.\d+)?$/.test(String(v))||!Number.isFinite(n)||n<0||n>100)throw new Error("CSCA scores must be between 0 and 100.");scores[k]=n;}if(Object.keys(scores).length)out.csca_scores=scores;
 }
 if(f.cscaLanguage)out.csca_exam_language=f.cscaLanguage;
 if(f.cscaReport==="yes"||f.cscaReport==="no")out.csca_official_report=f.cscaReport==="yes";
 const funds={};const present=x=>x!==undefined&&x!==null&&x!=="";
 if(f.fundDocument)funds.document=f.fundDocument;
 if(present(f.fundBalance)){const amt=String(f.fundBalance);if(!/^\d+(\.\d{1,2})?$/.test(amt)||Number(amt)>100000000)throw new Error("Financial evidence balance must be non-negative with up to two decimals.");funds.balance={amount:amt,currency:f.fundCurrency||"USD"};}
 if(present(f.fundMonths)){const n=Number(f.fundMonths);if(!Number.isInteger(n)||n<0||n>120)throw new Error("Statement period must be 0–120 whole months.");funds.months_covered=n;}
 if(f.guarantor==="yes"||f.guarantor==="no")funds.guarantor_letter=f.guarantor==="yes";
 if(Object.keys(funds).length){if(!funds.document)throw new Error("Select the financial evidence document type (or Other / not listed).");out.financial_evidence=funds;}
 if(f.alternateLanguage)out.alternate_language_route=f.alternateLanguage;
 if(f.approval)out.institution_approval=f.approval;
 if(f.applicationStage)out.application_stage=f.applicationStage;
 if(f.alternativeExams?.length)out.official_alternative_exams=[...new Set(f.alternativeExams)];
 if(f.asOf)out.as_of=f.asOf;
 return out;
}
export function officialLink(value){try{const u=new URL(value);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}}
const HOSTS=Object.freeze({"ujs-cst":["oec.ujs.edu.cn","phy.ujs.edu.cn"],"nwpu-cst":["studyat.nwpu.edu.cn"],"jnu-cst":["zsb.jnu.edu.cn"],"buaa-cst":["is.buaa.edu.cn"],"sjtu-gc-cst":["global.sjtu.edu.cn","gc.sjtu.edu.cn"]});
export function approvedSourceUrl(programId, raw){const link=officialLink(raw);if(!link)return null; const u=new URL(link);return !u.port&&(HOSTS[programId]??[]).includes(u.hostname)?u.href:null;}
export function cleanText(value,fallback=""){return typeof value==="string"?value:fallback}
export function axis(kind){const s=String(kind||"").toLowerCase();return /tuition|fee|amount|budget|bank|fund|deposit|cost|scholar|subsid/.test(s)?"funding":/english|language|ielts|toefl/.test(s)?"language":/csca|physics|subjects/.test(s)?"csca":/diploma|qualif|equival|secondary/.test(s)?"diploma":/document|transcript/.test(s)?"documents":"other"}
export function asObject(value){return value && typeof value==="object"&&!Array.isArray(value)?value:{}}
export function sourceObservation(e){
 const o=asObject(e?.source_observation||e?.observation);const synthetic=o.is_fixture===true||o.observation_mode==="synthetic_test";const label=text=>synthetic?"Synthetic test observation — "+text:text;
 if(o.content_status==="body_bytes_changed")return {status:"changed",label:label("Source bytes changed · human review needed")};
 if(o.access_status==="not_verified"||o.status==="unavailable")return {status:"unavailable",label:label("Latest source check not verified · review needed")};
 if(o.access_status==="accessible_matching_format")return {status:"observed",label:label("Source reachable at recorded check; facts not reverified")};
 return {status:"snapshot",label:label("Reviewed snapshot · no current reachability confirmed")};
}
export function answerStatements(data) {
 const rows=Array.isArray(data?.results)?data.results:[];
 return (Array.isArray(data?.answer?.statements)?data.answer.statements:[]).flatMap(s=>{
 const row=rows.find(r=>r.program.id===s.program_id);const c=row?.checks.find(c=>c.kind===s.kind);
 if(!c||s.status!==c.status||typeof s.text!=="string")return [];
 const expected=new Set([...(c.evidence_ids??[]),...(c.context_evidence_ids??[])]),ids=Array.isArray(s.evidence_ids)?s.evidence_ids:[];
 if(ids.some(id=>!expected.has(id))||[...expected].some(id=>!ids.includes(id))||(["met","not_met","documented","conflict"].includes(c.status)&&!c.evidence_ids.length))return [];
 return [{...s,evidence_ids:[...new Set(ids)],program_name:row.program.university||row.program.id}];
 });
}

export function selectPrograms(programs,ids){
 if(ids==null)return programs.slice(0,5);
 return programs.filter(p=>ids.includes(p.id)).slice(0,5);
}
export function safeEvidence(id,proof,program,illustrative=false){
 const e=asObject(proof[id]);return Boolean(proof[id]&&(illustrative||approvedSourceUrl(program.id,e.source_url))&&cleanText(e.locator).trim()&&cleanText(e.excerpt).trim()&&(!e.program_id||e.program_id===program.id)&&(!e.cycle||!program.cycle||String(e.cycle)===String(program.cycle)));
}
export function normalizeResult(raw, proof, illustrative=false){
 const rec=asObject(raw), program=asObject(rec.program), checks=(Array.isArray(rec.checks)?rec.checks:[]).map(c0=>{
 const c=asObject(c0), kind=cleanText(c.kind,"other"), original=validStatuses.has(c.status)?c.status:"unknown";
 const ids=(Array.isArray(c.evidence_ids)?[...new Set(c.evidence_ids)]:[]).filter(id=>typeof id==="string"&&proof[id]);
 const seen=new Set();const usable=ids.filter(id=>{ const e=asObject(proof[id]);const identity=JSON.stringify([e.source_url,e.locator,e.excerpt]);if(seen.has(identity))return false;seen.add(identity);return (illustrative||approvedSourceUrl(program.id,e.source_url))&&cleanText(e.locator).trim()&&cleanText(e.excerpt).trim()&&(!e.program_id||e.program_id===program.id)&&(!e.cycle||!program.cycle||String(e.cycle)===String(program.cycle)) });
 const stated=usable.map(id=>proof[id].value).filter(v=>v!=null);const sameStated=original==="conflict"&&stated.length===usable.length&&stated.length>0&&new Set(stated.map(v=>JSON.stringify(v))).size===1;
 const insufficient=original!=="unknown" && (usable.length < (original==="conflict"?2:1)||sameStated);
 return {kind,title:cleanText(c.title,kind),status:insufficient?"unknown":original,reason:insufficient?"The response did not include sufficient source evidence for this conclusion.":cleanText(c.reason,"The service did not provide an explanation."),next_question:insufficient?"Where does the published guide establish this requirement?":cleanText(c.next_question),evidence_ids:usable,context_evidence_ids:(Array.isArray(c.context_evidence_ids)?[...new Set(c.context_evidence_ids)]:[]).filter(id=>safeEvidence(id,proof,program,illustrative)),source_review:usable.some(id=>["changed","unavailable"].includes(sourceObservation(proof[id]).status)),value:insufficient||usable.length===0?null:c.value??null};
 });
 const facets=Object.fromEntries(Object.entries(asObject(rec.facets)).map(([name,value])=>{
 const f=asObject(value);const ids=Array.isArray(f.evidence_ids)?[...new Set(f.evidence_ids)]:[];const evidence_ids=ids.filter(id=>safeEvidence(id,proof,program,illustrative));
 const missing=ids.length!==evidence_ids.length||evidence_ids.length===0;
 if(missing&&!["admission","scholarship_selection"].includes(name))return [name,{status:"unknown",evidence_ids}];
 return [name,{...f,evidence_ids,source_review:evidence_ids.some(id=>["changed","unavailable"].includes(sourceObservation(proof[id]).status))}];
 }));
 return {program,checks,facets,source_issues:Array.isArray(rec.source_issues)?rec.source_issues:[]};
}
export function normalizedResponse(raw,illustrative=false){const obj=asObject(raw);if(!Array.isArray(obj.results))throw new Error("The comparison returned an unexpected format.");const evidence=asObject(obj.evidence);return {...obj,evidence,results:obj.results.map(r=>normalizeResult(r,evidence,illustrative))};}
export function moneyText(value){
 if(Array.isArray(value))return [...new Set(value.map(moneyText).filter(Boolean))].join(" / ");
 if(value==null||typeof value!=="object")return "";
 const o=asObject(value);const amt=o.amount??o.value;
 if(amt==null||!(typeof amt==="number"||typeof amt==="string")||typeof o.currency!=="string"||!o.currency)return "";
 const n=Number(amt), num=Number.isFinite(n)?new Intl.NumberFormat("en-US",{maximumFractionDigits:2}).format(n):String(amt);
 const p={academic_year:"academic year",year:"year",application_evidence:"balance evidence only",month:"month",application:"once per application"}[o.period]||cleanText(o.period).replaceAll("_"," ");
 const qualifier=[o.strength==="recommended"?"recommended":o.strength==="mandatory"?"required":"",o.is_provisional||o.is_estimate||o.estimated?"provisional / estimated":"",o.value_is_derived?"derived":""].filter(Boolean).join(", ");
 return [o.currency+" "+num,p,qualifier].filter(Boolean).join(" · ");
}
export function factLines(value,kind){
 const labels={gt:">",gte:"≥",lt:"<",lte:"≤",eq:"=",">":">",">=":"≥","<":"<","<=":"≤"};
 const clean=s=>String(s).replaceAll("_"," ");
 const vals=Array.isArray(value)?value:[value];
 return [...new Set(vals.flatMap(raw=>{
 const o=asObject(raw),v=o.value;if(v==null||typeof v==="object"||typeof v==="boolean"||moneyText(o))return [];
 const op=labels[o.operator]||"";const type=String(kind);
 if((type.startsWith("ielts_")||type==="english")&&typeof v==="number")return [`IELTS ${op} ${v.toFixed(1)}`+(type==="ielts_component_min"?" in each specified band":" overall")];
 const unit=typeof o.unit==="string"?clean(o.unit):"";
 let text=(op?op+" ":"")+clean(v)+(unit?(" "+unit):"");
 if(o.event)text=clean(o.event)+" · "+text;if(o.stage)text+=" · "+clean(o.stage);
 if(o.paper_language)text+=" · "+(o.paper_language==="en"?"English exam":clean(o.paper_language));
 if(o.on)text+=" · as of "+String(o.on); return [text];
 }))];
}
export async function readJson(url,init){const timeout=AbortSignal.timeout(15000),signal=init?.signal?AbortSignal.any([timeout,init.signal]):timeout;const res=await fetch(url,{cache:"no-store",...init,signal});if(!res.ok){if(res.status===422)throw new Error("The profile or question could not be validated (HTTP 422). Check IELTS bands, available fields and amounts.");throw new Error("The service returned HTTP "+res.status+".");}return res.json()}

export function independentComparison(raw) {
 const b=asObject(raw?.baseline),c=asObject(raw?.candidate);
 const valid=r=>r.status==="measured"&&r.source_stable_during_run===true&&typeof r.oracle_v2_sha256==="string"&&r.oracle_v2_sha256.length===64&&typeof r.catalog_sha256==="string"&&r.catalog_sha256.length===64&&Number.isInteger(r.cases_total)&&r.cases_total>0&&Number.isInteger(r.cases_passed)&&r.cases_passed>=0&&r.cases_passed<=r.cases_total&&Array.isArray(r.cases)&&r.cases.length===r.cases_total&&r.cases.every(x=>typeof x?.id==="string"&&typeof x.passed==="boolean")&&r.cases.filter(x=>x.passed).length===r.cases_passed&&new Set(r.cases.map(x=>x.id)).size===r.cases_total;
 if(!valid(b)||!valid(c)||b.oracle_v2_sha256!==c.oracle_v2_sha256||b.catalog_sha256!==c.catalog_sha256||b.cases_total!==c.cases_total||b.cases.some(x=>!c.cases.some(y=>y.id===x.id)))return null;
 const bg=asObject(b.checks_by_group),cg=asObject(c.checks_by_group);const names=Object.keys(cg).filter(k=>k.endsWith("_total")).map(k=>k.slice(0,-6));
 if(!names.length||names.some(k=>!Number.isInteger(bg[k+"_total"])||bg[k+"_total"]!==cg[k+"_total"]||!Number.isInteger(bg[k+"_passed"])||!Number.isInteger(cg[k+"_passed"])||bg[k+"_passed"]<0||cg[k+"_passed"]<0||bg[k+"_passed"]>bg[k+"_total"]||cg[k+"_passed"]>cg[k+"_total"]))return null;
 const rows=names.map(name=>({name,total:cg[name+"_total"],baseline:bg[name+"_passed"],candidate:cg[name+"_passed"]}));
 return {baseline:b,candidate:c,rows,totals:rows.reduce((acc,r)=>({total:acc.total+r.total,baseline:acc.baseline+r.baseline,candidate:acc.candidate+r.candidate}),{total:0,baseline:0,candidate:0})};
}
