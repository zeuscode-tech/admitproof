import type { Comparison, FieldState, Program, Evidence, Check } from "./types";

type Fixture={label:string;fee:number;min:number;strict?:boolean;bands?:number;funds?:number;disputed?:boolean};
const specs:Fixture[]=[
 {label:"Aster School of Computing",fee:20000,min:6,strict:true,funds:5000},
 {label:"Harbor Institute",fee:25000,min:6,bands:5.5},
 {label:"Meridian Polytechnic",fee:30000,min:5.5,bands:5},
 {label:"Vale Technical College",fee:30000,min:6.5},
 {label:"Cedar Engineering School",fee:45000,min:6.5,disputed:true}];
export const DEMO_PROGRAMS:Program[]=specs.map((p,i)=>({id:"fixture-"+(i+1),university:p.label,name:"Computer Science · BSc",cycle:2027,language:"English",level:"Bachelor"}));
export function previewCompare(f:FieldState):Comparison{
 const evidence:Record<string,Evidence>={};
 const results=specs.map((s,i)=>{const program=DEMO_PROGRAMS[i], id=program.id;
  const source=(n:string,loc:string,excerpt:string)=>{const eid=id+"-"+n;evidence[eid]={id:eid,program_id:id,source_url:"",locator:"Synthetic handbook · "+loc,excerpt,checked_at:"",kind:n,cycle:2027,scope_note:"Illustrative text written for interface testing. Not from a university."};return eid};
  const l=source("english","English test",s.strict?"An Academic IELTS overall band above 6.0 is required.":"Academic IELTS overall must be at least "+s.min+(s.bands?"; each band must be "+s.bands+" or higher.":"."));
  const t=source("tuition","Fees","Tuition is CNY "+s.fee+" per academic year. Living costs and deposits are excluded.");
  const bi=f.ielts!==""?Number(f.ielts):null, subs=[f.listening,f.reading,f.writing,f.speaking];
  let ok:Check["status"]="unknown",why="Enter the relevant IELTS result.";
  if(f.ieltsType==="general"&&bi!=null){ok="not_met";why="This sample route accepts Academic IELTS, not General Training."}
  else if(bi!=null){if(s.strict?bi<=s.min:bi<s.min){ok="not_met";why=s.strict?"An overall "+bi.toFixed(1)+" is not above "+s.min.toFixed(1)+". The sample rule uses a strict threshold.":"The reported overall band is below the sample minimum.";}
   else if(s.bands&&subs.some(b=>b!==""&&Number(b)<s.bands!)){ok="not_met";why="At least one component is below the sample per-band minimum."}
   else if(s.bands&&subs.some(b=>b==="")){why="The overall band reaches the threshold, but not all component scores were provided."}
   else {ok="met";why="The declared score meets this sample route's language check."}}
  const checks:Check[]=[{kind:"ielts",title:"English test",status:ok,reason:why,evidence_ids:[l],value:null,next_question:ok==="unknown"?"What are the four Academic IELTS component scores?":""},
  {kind:"tuition",title:"Annual tuition",status:"documented",reason:"This is tuition for one academic year, not the total cost of attendance.",evidence_ids:[t],value:{amount:s.fee,currency:"CNY",period:"academic_year"}},
  {kind:"budget",title:"Tuition versus your budget",status:f.currency!=="CNY"||!f.budget?"unknown":Number(f.budget)>=s.fee?"met":"not_met",reason:f.currency!=="CNY"?"The currencies differ. No conversion rate has been supplied.":!f.budget?"No annual tuition budget was entered.":"Compares annual tuition only. Accommodation, deposits and other costs are excluded.",evidence_ids:[t],value:null},
  {kind:"diploma",title:"Diploma equivalence",status:"unknown",reason:"This illustration does not establish whether the declared qualification is accepted.",evidence_ids:[],value:null,next_question:"Does my specific leaving certificate qualify for this intake?"}];
  if(s.funds){const b=source("proof","Financial capacity","A balance of USD 5,000 is recommended as proof of funds. It is not tuition or a payment to the school.");checks.splice(2,0,{kind:"proof_of_funds",title:"Recommended proof of funds",status:"documented",reason:"An amount to show, not an amount to pay. It is not added to tuition.",value:{amount:s.funds,currency:"USD",period:"proof only"},evidence_ids:[b]})}
  if(s.disputed){const a=source("subsidy-a","Award table","The housing allowance is CNY 1,100 per month."),b=source("subsidy-b","Award notes","The housing allowance is CNY 1,000 per month.");checks.push({kind:"scholarship",title:"Housing allowance",status:"conflict",reason:"The fixture contains two different figures for the same award period. Neither is chosen.",evidence_ids:[a,b],value:null,next_question:"Which monthly allowance applies to this award and intake?"})}
  return {program,checks};
 });
 return {catalog_version:"interface-example",scope:"Illustrative programs · not admissions information",mode:"illustrative",trace:{id:"local-preview",steps:[{action:"Read synthetic fixtures",outcome:"5 examples"},{action:"Apply typed checks",outcome:"No network or model calls"}]},results,evidence,warnings:[]};
}
