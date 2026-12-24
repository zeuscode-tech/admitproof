import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title:"AdmitProof | Admissions evidence desk", description:"Compare published admissions criteria for five international undergraduate programs in China. Check the evidence, costs and unanswered questions." };
export default function Layout({children}:{children:React.ReactNode}){
 return <html lang="en"><body><a className="skip" href="#main">Skip to main content</a>{children}</body></html>
}
