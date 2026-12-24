"""Minimized applicant profile. All fields optional; no identity or document uploads."""
from __future__ import annotations
from decimal import Decimal
import re
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from admitproof_backend.models import Profile as LegacyProfile

Degree=Literal["bachelor","master","phd"]
Discipline=Literal["computer_science","engineering","business","medicine_health","education","law","arts_humanities","social_sciences","natural_sciences","agriculture","mathematics","interdisciplinary","other"]
DISCIPLINES=("computer_science","engineering","business","medicine_health","education","law","arts_humanities","social_sciences","natural_sciences","agriculture","mathematics","interdisciplinary","other")
DEGREES=("bachelor","master","phd")
DISCIPLINE_LABEL={x:x.replace("_"," ").title() for x in DISCIPLINES}
DISCIPLINE_LABEL.update(computer_science="Computer Science",medicine_health="Medicine & Health",arts_humanities="Arts & Humanities")

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False,str_strip_whitespace=True)

class Budget(Strict):
    amount:Decimal=Field(ge=0,le=Decimal("1000000000"),decimal_places=2)
    currency:str=Field(pattern=r"^[A-Z]{3}$")
    period:Literal["annual_tuition"]="annual_tuition"

class Grade(Strict):
    label:str=Field(min_length=1,max_length=60,pattern=r"^[\w .(),/+%-]+$")
    score:Decimal=Field(ge=0,le=100000,decimal_places=4)
    scale:Decimal=Field(gt=0,le=100000,decimal_places=4)
    @model_validator(mode="after")
    def within_scale(self):
        if self.score>self.scale:raise ValueError("Grade exceeds its declared scale")
        return self

class Exam(Strict):
    exam:Literal["IELTS","TOEFL","SAT","CSCA","GRE","GMAT","OTHER"]
    score:Decimal|None=Field(default=None,ge=0,le=100000,decimal_places=3)
    scale:Decimal|None=Field(default=None,gt=0,le=100000,decimal_places=3)
    components:dict[str,Decimal]=Field(default_factory=dict,max_length=4)
    test_type:Literal["academic","general","unspecified"]|None=None
    subjects:list[str]|None=Field(default=None,max_length=12)
    subject_scores:dict[str,Decimal]=Field(default_factory=dict,max_length=12)
    official_report:bool|None=None
    exam_language:Literal["en","zh","other"]|None=None

    @field_validator("components","subject_scores")
    @classmethod
    def bounded_scores(cls,v):
        if any(not re.fullmatch(r"[A-Za-z][A-Za-z _-]{0,38}",k) or not n.is_finite() or n<0 or n>100000 for k,n in v.items()):
            raise ValueError("Invalid exam scores")
        return v
    @field_validator("subjects")
    @classmethod
    def subject_names(cls,v):
        if v is not None and (any(not re.fullmatch(r"[A-Za-z][A-Za-z _-]{0,38}",s) for s in v) or len(set(s.lower() for s in v))!=len(v)):
            raise ValueError("Expected unique subject names")
        return v
    @model_validator(mode="after")
    def valid_scores(self):
        if self.scale is not None and self.score is not None and self.score>self.scale:raise ValueError("Exam score exceeds its declared scale")
        if self.exam=="IELTS":
            if self.scale not in (None,Decimal(9)):raise ValueError("IELTS is scored on the nine-band scale")
            # Reuse audited half-band and aggregate checks rather than invent a new rule.
            LegacyProfile(ielts_overall=self.score,ielts_components=self.components,ielts_type=self.test_type)
        if self.exam=="CSCA":
            if len(self.subject_scores)>10 or len(self.subjects or [])>10:raise ValueError("At most ten CSCA subjects or scores")
            if self.subject_scores and any(n>100 for n in self.subject_scores.values()):raise ValueError("CSCA subject scores must be 0–100")
            if self.subjects is not None and self.subject_scores and not set(s.lower() for s in self.subject_scores)<=set(s.lower() for s in self.subjects):
                raise ValueError("CSCA scores refer to subjects missing from the supplied paper list")
        return self

class ApplicantProfile(Strict):
    residence_country:str|None=Field(default=None,pattern=r"^[A-Z]{2}$")
    educational_background:Literal["high_school","vocational_college","bachelor","master","other","unspecified"]|None=None
    education_country:str|None=Field(default=None,pattern=r"^[A-Z]{2}$")
    degree:Degree|None=None
    discipline:Discipline|None=None
    intake:str|None=Field(default=None,pattern=r"^20[2-9][0-9]-(autumn|spring|summer|winter)$")
    grades:list[Grade]=Field(default_factory=list,max_length=16)
    exam_results:list[Exam]=Field(default_factory=list,max_length=8)
    budget:Budget|None=None
    target_countries:list[str]=Field(default_factory=list,max_length=40)
    scholarship_preference:Literal["required","preferred","not_necessary","unspecified"]|None=None
    @field_validator("target_countries")
    @classmethod
    def country_codes(cls,val):
        if len(val)!=len(set(val)) or any(not re.fullmatch(r"[A-Z]{2}",s) for s in val):raise ValueError("Expected unique two-letter country codes")
        return val
    @field_validator("exam_results")
    @classmethod
    def one_exam_per_kind(cls,v):
        if len(set(e.exam for e in v))!=len(v):raise ValueError("Provide one current result per exam type")
        return v

def legacy_profile(p:ApplicantProfile)->LegacyProfile:
    """Only specifically supplied fields enter legacy engine; no currency/grade/test conversion."""
    result={}
    for e in p.exam_results:
        if e.exam=="IELTS":result.update(ielts_overall=e.score,ielts_components=e.components,ielts_type=e.test_type)
        elif e.exam=="CSCA":
            normalize=lambda s: "mathematics" if s.casefold()=="math" else s.casefold()
            result.update(csca_subjects=[normalize(s) for s in e.subjects] if e.subjects is not None else None,
                          csca_scores={normalize(k):v for k,v in e.subject_scores.items()},csca_exam_language=e.exam_language,csca_official_report=e.official_report)
        elif e.exam in ("SAT","TOEFL","GRE","GMAT") and e.official_report:
            result.setdefault("official_alternative_exams",[]).append(e.exam)
    if p.educational_background and p.educational_background!="unspecified":
        result["diploma_type"]=p.educational_background
    if p.budget:result["budget"]={"amount":p.budget.amount,"currency":p.budget.currency}
    return LegacyProfile.model_validate(result)
