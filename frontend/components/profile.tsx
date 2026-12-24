import type { FormEvent } from "react";
import type { FieldState,Program } from "../lib/types";
import { Icon } from "./icons";

type Props={form:FieldState;change:(v:FieldState)=>void;sample:()=>void;clear:()=>void;submit:()=>void;busy:boolean;disabled:boolean;dirty:boolean;open:boolean;toggle:()=>void;programs:Program[]};
const subjects=["mathematics","physics","chemistry"];
function OptionSelect({label,options,value,change}:{label:string;options:[string,string][];value:string;change:(v:string)=>void}) {
 return <label className="input-label">{label}<select aria-label={label} value={value} onChange={e=>change(e.target.value)}><option value="">Not specified</option>{options.map(([id,txt])=><option key={id} value={id}>{txt}</option>)}</select></label>
}
const currencies=<><option>CNY</option><option>USD</option><option>KGS</option></>;
const documentKinds:[string,string][]=[
 ["applicant_bank_statements","Applicant bank statements"],["sponsor_bank_statements","Sponsor bank statements"],["guarantor_bank_deposit_certificate","Guarantor bank deposit certificate"],["financial_guarantee_deposit_certificate","Financial guarantee deposit certificate"],["bank_deposit_certificate","Other bank deposit certificate"],["family_deposit_certificate","Family deposit certificate"],["property_certificate","Property certificate"],["parent_guardian_income_certificate","Parent/guardian income certificate"],["financial_guarantee","Other financial guarantee"],["bank_balance_certificate","Other bank balance certificate"],["other","Other / not listed"]
];
export function Profile({form,change,sample,clear,submit,busy,disabled,dirty,open,toggle,programs}:Props){
 const field=(k:keyof FieldState,v:string)=>change({...form,[k]:v});
 const selected=form.programIds??programs.map(p=>p.id);
 const toggleProgram=(id:string)=>change({...form,programIds:selected.includes(id)?selected.filter(x=>x!==id):[...selected,id]});
 const bools:[string,string][]=[["yes","Yes"],["no","No"]];
 return <aside className="profile card">
 <button className="profile-head" type="button" aria-expanded={open} aria-controls="profile-fields" onClick={toggle}><span className="mini-icon"><Icon name="panel"/></span><span><span className="overline">01 / INPUT</span><strong>Applicant profile</strong></span><Icon name="chev" style={{transform:open?"rotate(180deg)":""}}/></button>
 {open&&<form id="profile-fields" onSubmit={(e:FormEvent)=>{e.preventDefault();submit()}}>
 <div className="profile-actions"><button type="button" onClick={sample}>Use sample applicant</button><button type="button" onClick={clear}>Clear</button></div>
 <details className="profile-option" id="program-select"><summary>Universities <small>{selected.length} of {programs.length}</small></summary>
 <div className="profile-actions"><button type="button" onClick={()=>change({...form,programIds:null})}>Select all</button><button type="button" onClick={()=>change({...form,programIds:[]})}>Deselect all</button></div>
 <div className="program-select">{programs.map(p=><label key={p.id}><input type="checkbox" checked={selected.includes(p.id)} onChange={()=>toggleProgram(p.id)}/><span>{p.university||p.name||p.id}</span></label>)}</div>
 {selected.length===0&&<p className="micro muted">Choose at least one university.</p>}
 </details>
 <div className="field-group"><label htmlFor="ielts">IELTS overall <small>optional</small></label><div className="pair"><input id="ielts" type="number" step=".5" min="0" max="9" inputMode="decimal" value={form.ielts} onChange={e=>field("ielts",e.target.value)} placeholder="Unknown"/><select aria-label="IELTS test type" value={form.ieltsType} onChange={e=>field("ieltsType",e.target.value)}><option value="academic">Academic</option><option value="general">General Training</option><option value="unspecified">Not specified</option></select></div>
 <details className="sub"><summary>Component scores</summary><div className="subscores">{(["listening","reading","writing","speaking"] as const).map(k=><label key={k}>{k}<input aria-label={"IELTS "+k} type="number" min="0" max="9" inputMode="decimal" step=".5" placeholder="N/A" value={form[k]} onChange={e=>field(k,e.target.value)}/></label>)}</div></details></div>
 <div className="field-group"><label htmlFor="diploma">School qualification</label><select id="diploma" value={form.diploma} onChange={e=>field("diploma",e.target.value)}><option value="">Not specified</option><option value="secondary_school">Secondary school certificate</option><option value="vocational_college">Vocational college diploma</option><option value="international_baccalaureate">International Baccalaureate</option><option value="a_levels">A levels</option><option value="other">Other qualification</option></select></div>
 <fieldset className="field-group subject-group"><legend>CSCA subjects taken</legend><p className="micro muted">Leave blank if not yet known.</p><div className="subject-options">{subjects.map(s=><label key={s}><input type="checkbox" checked={form.subjects.includes(s)} onChange={e=>change({...form,subjects:e.target.checked?[...form.subjects,s]:form.subjects.filter(x=>x!==s)})}/><span>{s}</span></label>)}</div>
 <details className="sub profile-option"><summary>CSCA scores, exam language &amp; official report</summary><div className="subscores">{subjects.map(s=><label key={s}>{s}<input aria-label={"CSCA "+s+" score"} type="number" min="0" max="100" step=".01" value={form.cscaScores?.[s]??""} placeholder="Unknown" onChange={e=>change({...form,cscaScores:{...form.cscaScores,[s]:e.target.value}})}/></label>)}</div>
 <OptionSelect label="CSCA exam language" value={form.cscaLanguage??""} change={v=>field("cscaLanguage",v)} options={[["en","English"],["zh","Chinese"],["other","Other"]]}/>
 <OptionSelect label="Official CSCA score report available" value={form.cscaReport??""} change={v=>field("cscaReport",v)} options={bools}/>
 </details></fieldset>
 <div className="field-group"><label htmlFor="budget">Annual tuition budget</label><div className="pair budgetpair"><input id="budget" type="number" min="0" max="100000000" step=".01" inputMode="decimal" placeholder="Unknown" value={form.budget} onChange={e=>field("budget",e.target.value)}/><select aria-label="Budget currency" value={form.currency} onChange={e=>field("currency",e.target.value)}>{currencies}</select></div><p className="micro muted">Tuition only. Not savings or living costs.</p></div>
 <details className="profile-option"><summary>Bank evidence <small>optional</small></summary><p className="micro muted">Funds demonstrated to an institution, not an amount to pay.</p>
 <OptionSelect label="Financial evidence document" value={form.fundDocument??""} change={v=>field("fundDocument",v)} options={documentKinds}/>
 <label className="input-label">Balance shown on evidence<div className="pair budgetpair"><input type="number" aria-label="Financial evidence balance" min="0" max="100000000" step=".01" value={form.fundBalance??""} onChange={e=>field("fundBalance",e.target.value)} placeholder="Unknown"/><select aria-label="Evidence currency" value={form.fundCurrency??"USD"} onChange={e=>field("fundCurrency",e.target.value)}>{currencies}</select></div></label>
 <label className="input-label">Months of statement coverage<input type="number" min="0" max="120" step="1" value={form.fundMonths??""} onChange={e=>field("fundMonths",e.target.value)} placeholder="Unknown"/></label>
 <OptionSelect label="Guarantor letter available" value={form.guarantor??""} change={v=>field("guarantor",v)} options={bools}/>
 </details>
 <details className="profile-option"><summary>Alternative routes &amp; timing</summary>
 <OptionSelect label="Alternative language evidence" value={form.alternateLanguage??""} change={v=>field("alternateLanguage",v)} options={[["all_high_school_courses_english","All high school courses in English"]]}/>
 <OptionSelect label="University approval, as reported" value={form.approval??""} change={v=>field("approval",v)} options={[["pending","Pending"],["approved","Approved"],["declined","Declined"]]}/>
 <OptionSelect label="Application stage" value={form.applicationStage??""} change={v=>field("applicationStage",v)} options={[["preliminary_screening","Preliminary screening"],["final_selection_after_preselection","Final selection after preselection"]]}/>
 <p className="micro muted">Other official exams already held; they are not automatically substitutes for CSCA.</p><div className="subject-options">{["SAT","ACT","A-level","IB","UEC","UNT"].map(s=><label key={s}><input type="checkbox" checked={(form.alternativeExams??[]).includes(s)} onChange={e=>change({...form,alternativeExams:e.target.checked?[...(form.alternativeExams??[]),s]:(form.alternativeExams??[]).filter(x=>x!==s)})}/><span>{s}</span></label>)}</div>
 <label className="input-label">Evaluate published dates as of<input type="date" value={form.asOf??""} onChange={e=>field("asOf",e.target.value)}/></label>
 </details>
 <button className="primary" type="submit" disabled={busy||disabled||selected.length===0}>{busy?"Comparing…":dirty?"Update comparison":"Compare programs"}<Icon name="arrow" size={16}/></button>
 <p className="profile-note">No names, documents or contact details needed.</p></form>}</aside>
}
