"""Check a caller-declared minimum mass on a shared period."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints


def _mass_value(value: object) -> Decimal:
    if type(value) is int and value >= 0:
        return Decimal(value)
    if isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        return Decimal(value)
    raise ValueError("use a non-negative integer or a plain decimal string, such as '8.25'")


def _scalar_value(value: object) -> Decimal:
    if type(value) is int:
        return Decimal(value)
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
        return Decimal(value)
    raise ValueError("use an integer or a plain decimal string, such as '-8.25'")


MassValue = Annotated[Decimal, BeforeValidator(_mass_value)]
ScalarValue = Annotated[Decimal, BeforeValidator(_scalar_value)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
DecisionCode = Literal["PROCEED", "HOLD", "REVIEW"]


class ScalarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: ScalarValue | None = None
    unit: Label | None = None
    period: Label | None = None
    source_id: Label | None = None


class MassInput(ScalarInput):
    value: MassValue | None = None


class QuantityCheckInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["gtta.quantity-check@1.0"] = "gtta.quantity-check@1.0"
    observed: MassInput
    minimum: MassInput


class QuantityDecision(BaseModel):
    decision: DecisionCode


def _operand_issues(name: str, operand: ScalarInput, *, mass: bool) -> list[str]:
    issues = []
    if operand.value is None:
        issues.append(f"{name}_missing_value")
    if operand.unit is None:
        issues.append(f"{name}_missing_unit")
    elif mass and operand.unit not in {"kg", "t"}:
        issues.append(f"{name}_unsupported_unit")
    if operand.period is None:
        issues.append(f"{name}_missing_period")
    return issues


def _kilograms(operand: ScalarInput) -> Decimal:
    assert operand.value is not None
    if operand.unit == "kg":
        return operand.value
    # Shift the exponent exactly without relying on the decimal context's precision.
    parts = operand.value.as_tuple()
    assert isinstance(parts.exponent, int)
    return Decimal((parts.sign, parts.digits, parts.exponent + 3))


def compare_minimum(observed: ScalarInput, minimum: ScalarInput, *, mass: bool) -> dict:
    """Compare matching scalar units or normalize a supported mass to kilograms."""
    reasons = _operand_issues("observed", observed, mass=mass) + _operand_issues("minimum", minimum, mass=mass)
    if observed.period is not None and minimum.period is not None and observed.period != minimum.period:
        reasons.append("period_mismatch")
    if not mass and observed.unit is not None and minimum.unit is not None and observed.unit != minimum.unit:
        reasons.append("unit_mismatch")

    result: DecisionCode = "REVIEW"
    comparison = None
    if not reasons:
        comparison = {"operator": ">=", "period": observed.period}
        if mass:
            actual, limit = _kilograms(observed), _kilograms(minimum)
            comparison.update(observed_kg=format(actual, "f"), minimum_kg=format(limit, "f"))
        else:
            actual, limit = observed.value, minimum.value
            assert actual is not None and limit is not None
            comparison.update(unit=observed.unit, observed=format(actual, "f"), minimum=format(limit, "f"))
        result = "PROCEED" if actual >= limit else "HOLD"
    return {"decision": result, "review_reasons": reasons, "comparison": comparison}


def check_quantity(payload: str | dict, *, decision: str | dict | None = None) -> dict:
    """Compare the supplied observed mass with an inclusive minimum after exact normalization."""
    packet = (
        QuantityCheckInput.model_validate_json(payload)
        if isinstance(payload, str)
        else QuantityCheckInput.model_validate(payload)
    )
    observed, minimum = packet.observed, packet.minimum
    compared = compare_minimum(observed, minimum, mass=True)
    report = {
        "schema_version": "gtta.quantity-check-result@1.0",
        **compared,
        "observed": observed.model_dump(mode="json"),
        "minimum": minimum.model_dump(mode="json"),
    }
    if decision is not None:
        answer = (
            QuantityDecision.model_validate_json(decision)
            if isinstance(decision, str)
            else QuantityDecision.model_validate(decision)
        )
        result = compared["decision"]
        report["decision_check"] = {
            "passed": answer.decision == result,
            "submitted": answer.decision,
            "expected": result,
        }
    return report
