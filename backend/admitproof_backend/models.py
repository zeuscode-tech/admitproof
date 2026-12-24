from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCOPE = "China · undergraduate · English-taught CS/related programs · Fall 2027"

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)

class Money(Strict):
    amount: Decimal = Field(ge=0, le=Decimal("100000000"), decimal_places=2)
    currency: str = Field(pattern="^[A-Z]{3}$")

class FinancialEvidence(Strict):
    document: str = Field(max_length=75,pattern=r"^[a-z_]+$")
    balance: Money | None = None
    months_covered: int | None = Field(default=None,ge=0,le=120)
    guarantor_letter: bool | None = None

class Profile(Strict):
    as_of: date | None = None
    financial_evidence: FinancialEvidence | None = None
    alternate_language_route: Literal["all_high_school_courses_english"] | None = None
    institution_approval: Literal["pending","approved","declined"] | None = None
    application_stage: Literal["preliminary_screening","final_selection_after_preselection"] | None = None
    official_alternative_exams: list[str] = Field(default_factory=list,max_length=8)
    csca_official_report: bool | None = None
    csca_exam_language: Literal["en","zh","other"] | None = None
    @field_validator("official_alternative_exams")
    @classmethod
    def validate_names(cls,vals):
        if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{0,29}",v) for v in vals):raise ValueError("Expected short exam names")
        return vals
    ielts_overall: Decimal | None = Field(default=None, ge=0, le=9)
    ielts_components: dict[str, Decimal] = Field(default_factory=dict)
    ielts_type: Literal["academic","general","unspecified"] | None = None
    csca_subjects: list[str] | None = Field(default=None, max_length=10)
    csca_scores: dict[str, Decimal] = Field(default_factory=dict)
    diploma_type: str | None = Field(default=None,max_length=60)
    budget: Money | None = None
    @field_validator("ielts_overall")
    @classmethod
    def valid_overall(cls,v):
        if v is not None and v*2 != (v*2).to_integral_value():
            raise ValueError("IELTS overall must be in 0.5-band increments")
        return v
    @model_validator(mode="after")
    def consistent_complete_ielts(self):
        # https://ielts.org/take-a-test/your-results/ielts-scoring-in-detail
        # Overall band is nearest 0.5, with quarter-band ties rounded up, not bankers' rounding.
        if self.ielts_overall is not None and len(self.ielts_components)==4:
            expected=(sum(self.ielts_components.values())/4*2).quantize(Decimal("1"),rounding=ROUND_HALF_UP)/2
            if self.ielts_overall!=expected:
                raise ValueError("IELTS overall does not match the four section bands. Check your score report.")
        return self

    @field_validator("ielts_components")
    @classmethod
    def valid_components(cls,val):
        if any(k not in ("reading","writing","listening","speaking") for k in val):
            raise ValueError("Unknown IELTS component")
        if any(v<0 or v>9 or v*2 != (v*2).to_integral_value() for v in val.values()):
            raise ValueError("IELTS components must be valid half bands")
        return val
    @field_validator("csca_subjects")
    @classmethod
    def valid_subjects(cls, val):
        if val is not None and any(not re.fullmatch(r"[A-Za-z][A-Za-z _-]{0,39}", x) for x in val):
            raise ValueError("Expected subject names, e.g. mathematics")
        return val
    @field_validator("csca_scores")
    @classmethod
    def valid_scores(cls, val):
        if len(val)>10 or any(not re.fullmatch(r"[A-Za-z][A-Za-z _-]{0,39}", k) or not v.is_finite() or v<0 or v>100 for k,v in val.items()):
            raise ValueError("Expected up to ten subject scores (0–100)")
        return val

class Compare(Strict):
    profile: Profile = Field(default_factory=Profile)
    program_ids: list[str] = Field(default_factory=list,max_length=5)
    cycle: int = Field(default=2027,ge=2027,le=2027)
    @field_validator("program_ids")
    @classmethod
    def valid_ids(cls,val):
        if len(set(val))!=len(val) or any(not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,95}", x) for x in val):
            raise ValueError("Expected unique program identifiers from the catalog")
        return val

class Ask(Compare):
    question: str = Field(min_length=3, max_length=480)
