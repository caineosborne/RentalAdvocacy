"""Question inputs and factual defaults for the single-question workflow."""

from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

ACCOMMODATION = {
    "general_residential": "general residential tenancy",
    "rooming": "rooming accommodation",
    "moveable_dwelling": "moveable dwelling tenancy",
}
AGREEMENTS = {"fixed_term": "fixed-term agreement", "periodic": "periodic agreement"}
QUEENSLAND = ZoneInfo("Australia/Brisbane")


def queensland_today():
    return datetime.now(QUEENSLAND).date()


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    accommodation_type: Literal["general_residential", "rooming", "moveable_dwelling", "not_sure"] | None = None
    # The two old accommodation values are accepted for earlier clients.
    agreement_type: Literal["fixed_term", "periodic", "not_sure", "residential", "rooming"] | None = None
    agreement_signed: date | None = None
    agreement_start: date | None = None
    agreement_end: date | None = None
    event_date: date | None = None

    def case_details(self):
        accommodation = self.accommodation_type
        agreement = self.agreement_type
        conflicts = []
        if agreement in {"residential", "rooming"}:
            old_accommodation = "general_residential" if agreement == "residential" else "rooming"
            if accommodation and accommodation not in {old_accommodation, "not_sure"}:
                conflicts.append(
                    f"The form indicates {ACCOMMODATION[accommodation]} and {ACCOMMODATION[old_accommodation]}."
                )
                accommodation = "not_sure"
            elif not accommodation:
                accommodation = old_accommodation
            agreement = None

        supplied = {}
        defaults = {"rental_arrangement": "private rental arrangement"}
        unknown = {}
        for field, value, choices, default in (
            ("accommodation_type", accommodation, ACCOMMODATION, "general residential tenancy"),
            ("agreement_type", agreement, AGREEMENTS, None),
        ):
            if value == "not_sure":
                unknown[field] = "user selected Not sure"
            elif value in choices:
                supplied[field] = choices[value]
            elif default is not None:
                defaults[field] = default
            else:
                unknown[field] = "not supplied on the form"

        for field in ("agreement_signed", "agreement_start", "agreement_end", "event_date"):
            value = getattr(self, field)
            if value is not None:
                supplied[field] = value.isoformat()
            elif field == "event_date":
                defaults[field] = "current or prospective circumstances, unless the question indicates another time"
            else:
                unknown[field] = "not supplied on the form"
        if self.agreement_start and self.agreement_end and self.agreement_end < self.agreement_start:
            conflicts.append("The agreement end date is before the commencement date.")
        return {
            "user_supplied": supplied, "defaults": defaults,
            "unknown_on_form": unknown, "form_conflicts": conflicts,
        }

    def search_query(self, case_details, *, question=None):
        supplied = case_details["user_supplied"]
        tags = [
            f"{label}: {supplied[key]}" for key, label in (
                ("accommodation_type", "Accommodation type"), ("agreement_type", "Agreement type"),
            ) if key in supplied
        ]
        return "\n".join([(self.question if question is None else question).strip(), *tags])
