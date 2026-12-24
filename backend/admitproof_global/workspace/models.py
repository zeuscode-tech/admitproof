"""Bounded, explicit user-editable state; server-derived facts are never writable."""
from __future__ import annotations

import re
from typing import Annotated, Literal
from pydantic import Field, field_validator, model_validator
from ..profile import ApplicantProfile, Strict

Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]
SnapshotID = Annotated[str, Field(pattern=r"^s_[a-f0-9]{32}$")]
TrackingStatus = Literal["researching", "preparing", "submitted", "decision_received", "withdrawn"]


class Application(Strict):
    university_id: Identifier
    program_id: Identifier | None = None
    status: TrackingStatus = "researching"
    completed: list[Identifier] = Field(default_factory=list, max_length=64)

    @field_validator("completed")
    @classmethod
    def unique_completed(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Duplicate checklist item")
        return value


# Notes are plain text, never sent to external services. Reject obvious contact/ID-like
# content; this heuristic is not an assurance that free text cannot be identifying.
_CONTACT = re.compile(
    r"[\w.+-]+@[\w.-]+\.[\w-]{2,}|(?:\d[\s().+-]*){7,}|https?://|www\."
    r"|(?:sk[-_]|gh[pousr]_|github_pat_|xox[abprs]-|hf_|fai_|rk_(?:test|live)_)[a-z0-9_-]{12,}"
    r"|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:password|api[_ -]?key|bearer|access[_ -]?token)\s*[:=]\s*\S+",
    re.I,
)


class Note(Strict):
    university_id: Identifier
    text: str = Field(min_length=1, max_length=800)

    @field_validator("text")
    @classmethod
    def plain_private(cls, text):
        if _CONTACT.search(text) or any((ord(c) < 32 and c != "\n") or c in "<>\x7f" for c in text):
            raise ValueError("Use a short non-identifying plain-text note")
        return text


class ResearchReference(Strict):
    university_id: Identifier
    snapshot_id: SnapshotID


class WorkspaceInput(Strict):
    revision: int = Field(strict=True, ge=1, le=2_147_483_647)
    profile: ApplicantProfile
    saved: list[Identifier] = Field(max_length=30)
    applications: list[Application] = Field(max_length=30)
    notes: list[Note] = Field(max_length=30)
    research: list[ResearchReference] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def unique_items(self):
        free_labels = [g.label for g in self.profile.grades]
        for exam in self.profile.exam_results:
            free_labels.extend(exam.subjects or [])
            free_labels.extend(exam.subject_scores)
        if any(_CONTACT.search(label) for label in free_labels):
            raise ValueError("Use non-identifying labels")
        groups = [
            self.saved,
            [(a.university_id, a.program_id) for a in self.applications],
            [n.university_id for n in self.notes],
            [r.snapshot_id for r in self.research],
        ]
        if any(len(g) != len(set(g)) for g in groups):
            raise ValueError("Duplicate workspace entry")
        return self


class FinanceRequest(Strict):
    profile: ApplicantProfile = Field(default_factory=ApplicantProfile)
    university_ids: list[Identifier] | None = Field(default=None, max_length=30)
    program_ids: list[Identifier] | None = Field(default=None, max_length=30)
    budget_filter: Literal["all", "within_budget", "above_budget", "unknown"] = "all"

    @model_validator(mode="after")
    def unique_ids(self):
        if any(g is not None and len(set(g)) != len(g) for g in (self.university_ids, self.program_ids)):
            raise ValueError("Duplicate selection")
        return self
