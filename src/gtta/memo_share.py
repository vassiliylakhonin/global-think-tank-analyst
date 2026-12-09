"""Validate a declared subset share of counted events without interpreting prose."""

import re
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Percent = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,3}(?:\.[0-9]{1,4})?$")]


class ShareOperand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int = Field(strict=True, ge=0)
    unit: Label
    population: Label
    period_start: date
    period_end: date

    @field_validator("period_start", "period_end", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if type(value) is date or (
            isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
        ):
            return value
        raise ValueError("share period dates must use YYYY-MM-DD")

    @model_validator(mode="after")
    def ordered_period(self):
        if self.period_start > self.period_end:
            raise ValueError("share period_start must not be after period_end")
        return self


class MemoShare(BaseModel):
    """A subset count divided by the total for the same population, unit and dates."""

    model_config = ConfigDict(extra="forbid")

    subset: Label
    numerator: ShareOperand
    denominator: ShareOperand
    percent: Percent

    @model_validator(mode="after")
    def reconcile(self):
        n, d = self.numerator, self.denominator
        if n.unit != d.unit:
            raise ValueError("share unit mismatch between numerator and denominator")
        if n.population != d.population:
            raise ValueError("share population mismatch between numerator and denominator")
        if (n.period_start, n.period_end) != (d.period_start, d.period_end):
            raise ValueError("share period mismatch between numerator and denominator")
        if d.count == 0:
            raise ValueError("share denominator must be greater than zero")
        if n.count > d.count:
            raise ValueError("share numerator cannot exceed denominator")

        whole, _, fractional = self.percent.partition(".")
        scale = 10 ** len(fractional)
        submitted = int(whole + fractional)
        rounded, remainder = divmod(n.count * 100 * scale, d.count)
        expected = rounded + (2 * remainder >= d.count)
        if submitted != expected:
            raise ValueError(
                "share percent does not match the counts at its stated precision (round half up)"
            )
        return self
