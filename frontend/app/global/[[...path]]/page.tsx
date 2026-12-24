import {GlobalPlatform} from "../../../components/global/platform";
export const metadata={title:"AdmitProof Global — International admissions",description:"Discover universities, inspect official evidence and create an anonymous application plan."};
export default async function Page({params,searchParams}:{params:Promise<{path?:string[]}>;searchParams:Promise<Record<string,string|string[]|undefined>>}){
 const p=await params;const q=await searchParams;const query=Object.fromEntries(Object.entries(q).filter(([,v])=>typeof v==="string")) as Record<string,string>;
 // Next dynamic segments may retain percent-encoding. Decode once at the
 // route boundary; API clients encode the validated identifier once.
 const path=(p.path??[]).map(segment=>{try{return decodeURIComponent(segment)}catch{return segment}});
 return <GlobalPlatform path={path} search={query}/>;
}
