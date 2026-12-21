"""Compute a decision for a declared minimum and verify its memo fields."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from .applicability import (
    SUPERSESSION_CONFLICTS,
    SourceApplicabilityInput,
    SourceDecision,
    assess_source_applicability,
)
from .quantity import Label, ScalarInput, compare_minimum


class FollowUp(BaseModel):
    """Caller-owned responsibilities and actions for each possible outcome."""

    model_config = ConfigDict(extra="forbid")

    owner: Label
    proceed: Label
    hold: Label
    review: Label


class SubmittedDecision(SourceDecision):
    # A successful check must never silently discard an unverified action.
    model_config = ConfigDict(extra="forbid")

    memo: Label | None = None

    @field_validator("memo")
    @classmethod
    def require_text_if_present(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("omit memo or supply nonblank text")
        return value


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["gtta.decision-check@1.0"] = "gtta.decision-check@1.0"
    applicability: SourceApplicabilityInput
    measure: Literal["mass", "scalar"]
    observations: list[ScalarInput]
    minimum: ScalarInput
    follow_up: FollowUp | None = None

    @model_validator(mode="after")
    def validate_measurement_sources(self):
        sources = {source.source_id for source in self.applicability.sources}
        observation_ids = [observation.source_id for observation in self.observations]
        if any(source_id not in sources for source_id in observation_ids):
            raise ValueError("each observation must identify a source in the register")
        if len(set(observation_ids)) != len(observation_ids):
            raise ValueError("each source can supply at most one observation")
        if self.minimum.source_id is not None and self.minimum.source_id not in sources:
            raise ValueError("the minimum must identify a source in the register or be caller-supplied")
        if self.measure == "mass" and any(
            operand.value is not None and operand.value < 0 for operand in [*self.observations, self.minimum]
        ):
            raise ValueError("mass must be non-negative")
        return self


class MemoExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    memo: Label


def _compute(packet: DecisionInput, applicability: dict) -> dict:
    result = {"decision": "REVIEW", "basis_source_ids": [], "comparison": None, "review_reasons": []}
    available_ids = set(applicability["applicable_source_ids"])
    candidates = [observation for observation in packet.observations if observation.source_id in available_ids]
    if len(candidates) > 1:
        return {
            **result,
            "review_reasons": [*applicability["review_reasons"], "multiple_applicable_observations"],
            "review_observations": [item.model_dump(mode="json") for item in candidates],
        }
    if applicability["review_required"]:
        return {**result, "review_reasons": applicability["review_reasons"]}
    if not candidates:
        return {**result, "review_reasons": ["no_applicable_observation"]}

    observed = candidates[0]
    basis = [observed.source_id]
    if packet.minimum.source_id is not None and packet.minimum.source_id not in available_ids:
        return {**result, "basis_source_ids": basis, "review_reasons": ["inapplicable_minimum_source"]}
    if packet.minimum.source_id is not None and packet.minimum.source_id != observed.source_id:
        basis.append(packet.minimum.source_id)

    compared = compare_minimum(observed, packet.minimum, mass=packet.measure == "mass")
    return {**compared, "basis_source_ids": basis}


def _check_submitted(answer: SourceDecision, computed: dict) -> dict:
    basis = computed["basis_source_ids"]
    reasons = []
    if answer.decision != computed["decision"]:
        reasons.append("decision_mismatch")
    if sorted(answer.basis_source_ids) != sorted(basis):
        reasons.append("basis_mismatch")
    return {
        "passed": not reasons,
        "reasons": reasons,
        "submitted_decision": answer.decision,
        "submitted_basis_source_ids": answer.basis_source_ids,
    }


def _source_context(computed: dict) -> str:
    register = computed["source_applicability"]
    dates = {row["source_id"]: row["effective_on"] for row in register["sources"]}

    def reference(source_id: str) -> str:
        effective = dates[source_id]
        return f"{source_id} (effective {effective})" if effective else f"{source_id} (effective date missing)"

    jurisdiction = register["jurisdiction"] or "an unspecified jurisdiction"
    action_on = register["action_on"] or "an unspecified date"
    parts = [f"Action in {jurisdiction} on {action_on}."]
    if register["unresolved_source_ids"]:
        parts.append("Check source metadata for " + ", ".join(map(reference, register["unresolved_source_ids"])) + ".")
    for item in computed.get("review_observations", []):
        unit = item["unit"] or "unit missing"
        period = item["period"] or "period missing"
        value = f"{item['value']} {unit}" if item["value"] is not None else f"missing value ({unit})"
        parts.append(f"Candidate from {reference(item['source_id'])} has {value} ({period}).")
    basis = computed["basis_source_ids"]
    if basis:
        parts.append(f"Observation from {reference(basis[0])}.")
        minimum = computed["minimum_source_id"]
        if minimum in basis:
            parts.append(f"Minimum from {reference(minimum)}.")
    return " ".join(parts)


def _render_decision_memo(computed: dict, plan: FollowUp | None = None) -> dict:
    comparison = computed["comparison"]
    if comparison is None:
        reasons = ", ".join(reason.replace("_", " ") for reason in computed["review_reasons"])
        summary = f"Review required for {reasons}."
        conflicts = [
            f"{source['source_id']} → {source['related_source_id']}"
            for source in computed.get("source_applicability", {}).get("sources", [])
            if any(code in SUPERSESSION_CONFLICTS for code in source["reasons"])
        ]
        if conflicts:
            summary += " Check replacement links (successor → predecessor): " + ", ".join(sorted(conflicts)) + "."
    else:
        if "observed_kg" in comparison:
            observed, minimum, unit = comparison["observed_kg"], comparison["minimum_kg"], "kg"
        else:
            observed, minimum, unit = comparison["observed"], comparison["minimum"], comparison["unit"]
        relationship = "meets" if computed["decision"] == "PROCEED" else "falls below"
        summary = (
            f"The observed value of {observed} {unit} {relationship} the minimum of {minimum} {unit} "
            f"for the declared period ({comparison['period']})."
        )
    summary += " " + _source_context(computed)
    code = computed["decision"]
    receipt = {"decision": code, "basis_source_ids": computed["basis_source_ids"], "memo": summary}
    if plan is not None:
        # The same normalized threshold that determined the result defines
        # its reversal. A missing observation is never a zero measurement.
        if comparison is None:
            change_if = "Resolve and rerun: " + ", ".join(computed["review_reasons"])
        else:
            operator = "<" if code == "PROCEED" else ">="
            change_if = f"observed {operator} {minimum} {unit} ({comparison['period']})"
        receipt["follow_up"] = {
            "owner": plan.owner,
            "action": {"HOLD": plan.hold, "PROCEED": plan.proceed, "REVIEW": plan.review}[code],
            "change_if": change_if,
        }
    return receipt


def check_decision(payload: str | dict, *, decision: str | dict | None = None, memo: str | dict | None = None) -> dict:
    """Compute the decision, check a combined reply or retain a separate draft."""
    if decision is not None and memo is not None:
        raise ValueError("use either a submitted decision or a memo-only response")
    packet = DecisionInput.model_validate_json(payload) if isinstance(payload, str) else DecisionInput.model_validate(payload)
    applicability = assess_source_applicability(packet.applicability.model_dump(mode="json"))
    computed = _compute(packet, applicability)
    report = {
        "schema_version": "gtta.decision-check-result@1.0",
        **computed,
        "minimum_source_id": packet.minimum.source_id,
        "source_applicability": applicability,
    }
    report["decision_memo"] = _render_decision_memo(report, packet.follow_up)
    draft = None
    if decision is not None:
        answer = (
            SubmittedDecision.model_validate_json(decision)
            if isinstance(decision, str)
            else SubmittedDecision.model_validate(decision)
        )
        report["decision_check"] = _check_submitted(answer, computed)
        # Legacy receipts include prose. Keep it outside the computed memo
        # and the code/basis check, just like a separately submitted draft.
        draft = answer.memo
    elif memo is not None:
        explanation = (
            MemoExplanation.model_validate_json(memo) if isinstance(memo, str) else MemoExplanation.model_validate(memo)
        )
        draft = explanation.memo
    if draft is not None:
        report["model_explanation"] = {"text": draft, "review_required": True}
    return report
