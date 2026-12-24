export type FieldState={ielts:string;ieltsType:string;listening:string;reading:string;writing:string;speaking:string;diploma:string;subjects:string[];budget:string;currency:string};
export type Program={id:string;university?:string;name?:string;level?:string;cycle?:number|string;language?:string;status?:string;url?:string};
export type Evidence={id:string;program_id?:string;source_url?:string;locator?:string;excerpt?:string;checked_at?:string;kind?:string;scope_note?:string;cycle?:string|number;unit?:string;currency?:string;period?:string;value?:unknown;excerpt_type?:string;formula?:string;strength?:string;is_provisional?:boolean;value_is_derived?:boolean};
export type Status="met"|"not_met"|"documented"|"unknown"|"conflict";
export type Check={kind:string;title:string;status:Status;reason:string;next_question?:string;evidence_ids:string[];value?:unknown};
export type Result={program:Program;checks:Check[]};
export type Comparison={catalog_version?:string;follow_up?:string;scope?:string;mode?:string;trace?:{id?:string;steps?:Record<string,unknown>[]};results:Result[];evidence:Record<string,Evidence>;warnings?:string[]};
