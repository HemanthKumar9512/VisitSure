"""The JSON formats the model must return."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Slot = Literal["09-11", "11-13", "14-16", "16-18"]
DETAIL_FIELDS = ("appliance", "problem", "landmark", "preferred_slot")


class Extraction(BaseModel):
    """What one customer reply says. Anything not said is null."""
    model_config = ConfigDict(extra="forbid")

    language: Literal["hi", "en", "hinglish"] = Field(
        description="hi = Devanagari script, hinglish = Hindi in Latin letters (may mix English), en = English")
    intent: Literal["provide_details", "cancel", "reschedule", "not_home", "question", "opt_out", "unclear"]
    appliance: str | None = None
    problem: str | None = None
    landmark: str | None = None
    preferred_slot: Slot | None = None
    slot_is_vague: bool = False
    is_urgent: bool = Field(False, description="True only for a safety danger, not for a customer in a hurry")
    urgency_reason: str | None = None
    question: str | None = None
    missing_fields: list[str] = Field(default_factory=list, description="Leave empty; the code fills this in")

    @model_validator(mode="after")
    def compute_missing_fields(self) -> "Extraction":
        self.missing_fields = [name for name in DETAIL_FIELDS if getattr(self, name) is None]
        return self


class FaqAnswer(BaseModel):
    """An answer that must come only from the given sources."""
    answerable: bool
    answer: str
    source_ids: list[str]
