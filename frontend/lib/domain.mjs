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
 return out;
}
export function officialLink(value){try{const u=new URL(value);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}}
const HOSTS=Object.freeze({"ujs-cst":["oec.ujs.edu.cn","phy.ujs.edu.cn"],"nwpu-cst":["studyat.nwpu.edu.cn"],"jnu-cst":["zsb.jnu.edu.cn"],"buaa-cst":["is.buaa.edu.cn"],"sjtu-gc-cst":["global.sjtu.edu.cn","gc.sjtu.edu.cn"]});
export function approvedSourceUrl(programId, raw){const link=officialLink(raw);if(!link)return null; const u=new URL(link);return !u.port&&(HOSTS[programId]??[]).includes(u.hostname)?u.href:null;}
export function cleanText(value,fallback=""){return typeof value==="string"?value:fallback}
export function axis(kind){const s=String(kind||"").toLowerCase();return /tuition|fee|amount|budget|bank|fund|deposit|cost|scholar|subsid/.test(s)?"funding":/english|language|ielts|toefl/.test(s)?"language":/csca|physics|subjects/.test(s)?"csca":/diploma|qualif|equival|secondary/.test(s)?"diploma":/document|transcript/.test(s)?"documents":"other"}
export function asObject(value){return value && typeof value==="object"&&!Array.isArray(value)?value:{}}
export function normalizeResult(raw, proof, illustrative=false){
 const rec=asObject(raw), program=asObject(rec.program), checks=(Array.isArray(rec.checks)?rec.checks:[]).map(c0=>{
 const c=asObject(c0), kind=cleanText(c.kind,"other"), original=validStatuses.has(c.status)?c.status:"unknown";
 const ids=(Array.isArray(c.evidence_ids)?[...new Set(c.evidence_ids)]:[]).filter(id=>typeof id==="string"&&proof[id]);
 const seen=new Set();const usable=ids.filter(id=>{ const e=asObject(proof[id]);const identity=JSON.stringify([e.source_url,e.locator,e.excerpt]);if(seen.has(identity))return false;seen.add(identity);return (illustrative||approvedSourceUrl(program.id,e.source_url))&&cleanText(e.locator).trim()&&cleanText(e.excerpt).trim()&&(!e.program_id||e.program_id===program.id)&&(!e.cycle||!program.cycle||String(e.cycle)===String(program.cycle)) });
 const stated=usable.map(id=>proof[id].value).filter(v=>v!=null);const sameStated=original==="conflict"&&stated.length===usable.length&&stated.length>0&&new Set(stated.map(v=>JSON.stringify(v))).size===1;
 const insufficient=original!=="unknown" && (usable.length < (original==="conflict"?2:1)||sameStated);
 return {kind,title:cleanText(c.title,kind),status:insufficient?"unknown":original,reason:insufficient?"The response did not include sufficient source evidence for this conclusion.":cleanText(c.reason,"The service did not provide an explanation."),next_question:insufficient?"Where does the published guide establish this requirement?":cleanText(c.next_question),evidence_ids:usable,value:insufficient||usable.length===0?null:c.value??null};
 });
 return {program,checks};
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
