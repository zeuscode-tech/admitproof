"use client";
import {useCallback,useEffect,useRef,useState} from "react";
export type Obj=Record<string,any>;
export type University={id:string;name:string;country_code?:string;country_name?:string;rank?:number;official_url?:string|null;status?:string;research_status?:string;program_count?:number;verified_program_count?:number;ranking_value?:number;programs?:Obj[];[key:string]:any};
export type Applicant=Obj;
export type Application={university_id:string;program_id:string|null;status:"researching"|"preparing"|"submitted"|"decision_received"|"withdrawn";completed:string[]};
export type Workspace={revision:number;profile:Applicant;saved:string[];applications:Application[];notes:{university_id:string;text:string}[];research?:{university_id:string;snapshot_id:string}[];updated_at?:string};
export type Catalog=Obj&{total?:number;countries?:Obj[];coverage?:Obj;ranking?:Obj;disciplines?:Obj[];degrees?:Obj[]};
export const wsBlank=():Workspace=>({revision:0,profile:{},saved:[],applications:[],notes:[],research:[]});
export const array=(v:unknown):any[]=>Array.isArray(v)?v:[];
export const object=(v:unknown):Obj=>v&&typeof v==="object"&&!Array.isArray(v)?v as Obj:{};
export const words=(v:unknown)=>String(v??"Not stated").replaceAll("_"," ");
export const safeLink=(value:unknown)=>{try{const u=new URL(String(value));return ["http:","https:"].includes(u.protocol)&&!u.username&&!u.password?u.href:null}catch{return null}};
export const profileHasData=(p:Applicant)=>Object.values(p||{}).some(v=>v!=null&&v!==""&&(!Array.isArray(v)||v.length));
export const degreeOptions:[string,string][]=[["bachelor","Bachelor’s"],["master","Master’s"],["phd","PhD"]];
export const subjects:[string,string][]=[["computer_science","Computer Science"],["engineering","Engineering"],["business","Business"],["medicine_health","Medicine & Health"],["education","Education"],["law","Law"],["arts_humanities","Arts & Humanities"],["social_sciences","Social Sciences"],["natural_sciences","Natural Sciences"],["agriculture","Agriculture"],["mathematics","Mathematics"],["interdisciplinary","Interdisciplinary"],["other","Other"]];
const iso="AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW".split(" ");
const regions=new Intl.DisplayNames(["en"],{type:"region"});
export const countryOptions=iso.map(code=>({code,name:regions.of(code)||code})).sort((a,b)=>a.name.localeCompare(b.name));
export const countryName=(c:unknown)=>{const s=String(c??"");return /^[A-Z]{2}$/.test(s)?regions.of(s)||s:s||"Not specified"};
export const coverage=(u:Obj)=>String(u.research_status??u.status??"indexed");
export const coverageLabel=(s:string)=>s==="verified_programs"?"Verified program evidence":s==="partially_researched"||s==="partial"?"Partly researched":s==="indexed"?"Indexed university":"Coverage not established";
export function money(v:unknown){const m=object(v);const n=m.amount??m.value;if(n==null||!m.currency){if(m.range?.min!=null&&m.range?.max!=null&&m.range?.currency)return String(m.range.currency)+" "+String(m.range.min)+"–"+String(m.range.max)+" / "+words(m.range.period);if(array(m.alternatives).length)return "Several published rates · see conditions";return "Not documented"}return String(m.currency)+" "+(Number.isFinite(Number(n))?Number(n).toLocaleString("en-US",{maximumFractionDigits:2}):String(n))+(m.period?" / "+words(m.period):"")+(m.provisional?" · indicative":"")}
export class ApiError extends Error{status:number;constructor(status:number,message:string){super(message);this.status=status}}
export async function api<T=any>(path:string,options:RequestInit={},token?:string):Promise<T>{
 const headers:Record<string,string>={"Accept":"application/json"};
 if(options.body)headers["Content-Type"]="application/json";
 if(token)headers["Authorization"]="Bearer "+token;
 const timeout=(options.method??"GET").toUpperCase()==="GET"&&!path.startsWith("/v3/research/jobs/")?60000:18000;
 try{
  const response=await fetch(path,{...options,headers:{...headers,...(options.headers as Record<string,string>||{})},cache:"no-store",credentials:"same-origin",signal:options.signal?AbortSignal.any([options.signal,AbortSignal.timeout(timeout)]):AbortSignal.timeout(timeout)});
  if(!response.ok){let detail="";try{const body=await response.json();detail=typeof body.detail==="string"?body.detail:typeof body.detail?.message==="string"?body.detail.message:""}catch{};throw new ApiError(response.status,detail||({401:"Your anonymous workspace is no longer available.",404:"This record was not found.",409:"The previous revision has changed.",422:"Check the supplied fields.",429:"The free research queue is busy. Try again later.",503:"The service is temporarily unavailable."}[response.status as 401]??"Request failed (HTTP "+response.status+")."))}
  if(response.status===204)return undefined as T;
  return await response.json() as T;
 }catch(e){if(e instanceof ApiError||((e as Error).name==="AbortError"&&options.signal?.aborted))throw e;throw new ApiError(0,"Could not reach the service. Check your connection and retry.")}
}
export function jsonPost(body:any):RequestInit{return {method:"POST",body:JSON.stringify(body)}}
export type Remote<T>={value:T|null;loading:boolean;error:string;retry:()=>void};
export function useRemote<T=any>(path:string|null,opts?:RequestInit,token?:string):Remote<T>{
 const [data,setData]=useState<{value:T|null;loading:boolean;error:string}>({value:null,loading:!!path,error:""});const [epoch,setEpoch]=useState(0);
 const serialized=JSON.stringify(opts??{});
 useEffect(()=>{if(!path){setData({value:null,loading:false,error:""});return}const c=new AbortController();setData({value:null,loading:true,error:""});
 api<T>(path,{...JSON.parse(serialized),signal:c.signal},token).then(value=>{if(!c.signal.aborted)setData({value,loading:false,error:""})}).catch(e=>{if(!c.signal.aborted)setData({value:null,loading:false,error:e.message})});return()=>c.abort()},[path,serialized,token,epoch]);
 return {...data,retry:()=>setEpoch(x=>x+1)};
}
const KEY="admitproof-v3-anonymous-workspace",CACHE=KEY+"-saved-copy";
const cached=()=>{try{const w=JSON.parse(localStorage.getItem(CACHE)||"null");return w&&Number.isInteger(w.revision)&&Array.isArray(w.saved)&&Array.isArray(w.applications)&&Array.isArray(w.notes)&&w.profile&&typeof w.profile==="object"?w as Workspace:null}catch{return null}};
export type WorkspaceControl={workspace:Workspace;token:string|null;loading:boolean;busy:boolean;error:string;retry:()=>Promise<void>;update:(transform:(current:Workspace)=>Workspace)=>Promise<boolean>;reset:()=>Promise<boolean>;recovery:Workspace|null;restore:()=>Promise<boolean>;forgetCopy:()=>void};
export function useWorkspace():WorkspaceControl{
 const [workspace,setWorkspace]=useState<Workspace>(wsBlank),[token,setToken]=useState<string|null>(null),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(""),[recovery,setRecovery]=useState<Workspace|null>(null);
 const live=useRef<{token:string|null;workspace:Workspace}>({token:null,workspace:wsBlank()});const lock=useRef(false);
 const apply=useCallback((t:string|null,w:Workspace,save=true)=>{live.current={token:t,workspace:w};setToken(t);setWorkspace(w);if(t&&save){try{localStorage.setItem(CACHE,JSON.stringify(w));setRecovery(null)}catch{setError("Saved on the server; browser backup could not be written.")}}},[]);
 const load=useCallback(async()=>{setLoading(true);setError("");try{const t=localStorage.getItem(KEY);if(!t){const copy=cached();apply(null,copy??wsBlank(),false);setRecovery(copy);return}try{const w=await api<Workspace>("/v3/workspace",{},t);apply(t,w)}catch(e){if(e instanceof ApiError&&[401,404,410].includes(e.status)){const copy=cached();localStorage.removeItem(KEY);apply(null,copy??wsBlank(),false);setRecovery(copy);if(copy)setError("The server workspace is unavailable. Your previous device copy can be restored on request.")}else{const copy=cached();if(copy)apply(t,copy,false);throw e}}}catch(e){setError((e as Error).message)}finally{setLoading(false)}},[apply]);
 useEffect(()=>{void load()},[load]);
 const ensure=async()=>{if(live.current.token)return live.current;const r=await api<{token:string;workspace:Workspace}>("/v3/workspace",jsonPost({}));if(!r||typeof r.token!=="string"||!r.workspace)throw new Error("Workspace creation returned an unexpected response.");localStorage.setItem(KEY,r.token);apply(r.token,r.workspace);return live.current};
 const update=async(transform:(current:Workspace)=>Workspace)=>{if(lock.current||loading)return false;lock.current=true;setBusy(true);setError("");try{if(recovery)throw new Error("Restore or forget the saved device copy before changing the workspace.");const cur=await ensure();const n=transform(cur.workspace);const body={revision:cur.workspace.revision,profile:n.profile||{},saved:n.saved||[],applications:n.applications||[],notes:n.notes||[],research:n.research||[]};const w=await api<Workspace>("/v3/workspace",{method:"PUT",body:JSON.stringify(body)},cur.token!);apply(cur.token,w);return true}catch(e){if(e instanceof ApiError&&e.status===409&&live.current.token){try{const w=await api<Workspace>("/v3/workspace",{},live.current.token);apply(live.current.token,w)}catch{};setError("Your workspace changed in another session. Review the latest version and repeat your edit.")}else setError((e as Error).message);return false}finally{lock.current=false;setBusy(false)}};
 const reset=async()=>{if(lock.current||!live.current.token)return false;lock.current=true;setBusy(true);setError("");try{await api("/v3/workspace?revision="+live.current.workspace.revision,{method:"DELETE"},live.current.token);localStorage.removeItem(KEY);localStorage.removeItem(CACHE);setRecovery(null);apply(null,wsBlank(),false);return true}catch(e){setError((e as Error).message);return false}finally{lock.current=false;setBusy(false)}};
 const restore=async()=>{if(lock.current||!recovery)return false;lock.current=true;setBusy(true);setError("");try{const r=await api<{token:string;workspace:Workspace}>("/v3/workspace",jsonPost({}));const n=recovery;const w=await api<Workspace>("/v3/workspace",{method:"PUT",body:JSON.stringify({revision:r.workspace.revision,profile:n.profile,saved:n.saved,applications:n.applications,notes:n.notes,research:n.research||[]})},r.token);localStorage.setItem(KEY,r.token);apply(r.token,w);return true}catch(e){setError((e as Error).message);return false}finally{lock.current=false;setBusy(false)}};
 const forgetCopy=()=>{if(live.current.token)return;localStorage.removeItem(CACHE);setRecovery(null);apply(null,wsBlank(),false);setError("")};
 return {workspace,token,loading,busy,error,retry:load,update,reset,recovery,restore,forgetCopy};
}
export const toggleSaved=(ws:Workspace,id:string)=>ws.saved.includes(id)?{...ws,saved:ws.saved.filter(x=>x!==id)}:ws.saved.length>=30?(()=>{throw new Error("Your shortlist is limited to 30 universities.")})():{...ws,saved:[...ws.saved,id]};
export function addApplication(ws:Workspace,id:string,programId:string|null=null):Workspace{if(ws.applications.some(a=>a.university_id===id&&a.program_id===programId))return ws;if(ws.applications.length>=30)throw new Error("You can track up to 30 applications.");return {...ws,applications:[...ws.applications,{university_id:id,program_id:programId,status:"researching",completed:[]}]}}
