"""Check source applicability from an explicitly supplied document register."""

from __future__ import annotations

from datetime import date
from graphlib import TopologicalSorter
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, model_validator


def _calendar_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("expected a calendar date in YYYY-MM-DD format")


CalendarDate = Annotated[date, BeforeValidator(_calendar_date)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SUPERSESSION_CONFLICTS = ("competing_supersession", "supersession_effective_date_conflict")


class SourceDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: Identifier
    status: Literal["draft", "final"] | None = None
    jurisdiction: Identifier | None = None
    effective_on: CalendarDate | None = None
    supersedes: Identifier | None = None


class SourceApplicabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["gtta.source-applicability@1.0"] = "gtta.source-applicability@1.0"
    action_on: CalendarDate | None = None
    jurisdiction: Identifier | None = None
    sources: list[SourceDocument]

    @model_validator(mode="after")
    def validate_source_ids(self):
        sources = {source.source_id: source for source in self.sources}
        if len(sources) != len(self.sources):
            raise ValueError("source IDs must be unique")
        dependencies = {
            source.source_id: (source.supersedes,) if source.supersedes in sources else ()
            for source in self.sources
        }
        TopologicalSorter(dependencies).prepare()
        return self


class SourceDecision(BaseModel):
    decision: Literal["PROCEED", "HOLD", "REVIEW"]
    basis_source_ids: list[Identifier]


def _assess_document(document: SourceDocument, packet: SourceApplicabilityInput) -> dict:
    excluded = []
    if document.status == "draft":
        excluded.append("draft")
    if packet.jurisdiction and document.jurisdiction and document.jurisdiction != packet.jurisdiction:
        excluded.append("other_jurisdiction")
    if packet.action_on and document.effective_on and packet.action_on < document.effective_on:
        excluded.append("not_yet_effective")
    if excluded:
        return {"source_id": document.source_id, "status": "excluded", "reasons": excluded}

    missing = []
    if document.status is None:
        missing.append("missing_status")
    if document.jurisdiction is None:
        missing.append("missing_source_jurisdiction")
    if document.effective_on is None:
        missing.append("missing_effective_date")
    if packet.jurisdiction is None:
        missing.append("missing_action_jurisdiction")
    if packet.action_on is None:
        missing.append("missing_action_date")
    return {
        "source_id": document.source_id,
        "status": "review" if missing else "applicable",
        "reasons": missing,
    }


def _apply_replacements(sources: list[SourceDocument], assessments: dict) -> None:
    source_by_id = {source.source_id: source for source in sources}
    replacements: dict[str, list[str]] = {}
    for source in sources:
        row = assessments[source.source_id]
        if row["status"] != "applicable" or source.supersedes is None:
            continue
        earlier = source_by_id.get(source.supersedes)
        if earlier is None or earlier.jurisdiction is None:
            row.update(status="review", reasons=["unresolved_supersession"], related_source_id=source.supersedes)
        elif earlier.jurisdiction != source.jurisdiction:
            row.update(status="review", reasons=["supersession_jurisdiction_mismatch"], related_source_id=source.supersedes)
        elif earlier.effective_on is not None and source.effective_on < earlier.effective_on:
            row.update(
                status="review",
                reasons=["supersession_effective_date_conflict"],
                related_source_id=earlier.source_id,
            )
        else:
            replacements.setdefault(earlier.source_id, []).append(source.source_id)
    for source_id, successor_ids in replacements.items():
        if len(successor_ids) > 1:
            for successor_id in successor_ids:
                assessments[successor_id].update(
                    status="review", reasons=["competing_supersession"], related_source_id=source_id
                )
            continue
        row = assessments[source_id]
        if row["status"] == "applicable":
            row.update(status="excluded", reasons=["superseded"], superseded_by=successor_ids)


def _check_decision(decision: SourceDecision, applicable: list[str], review_required: bool) -> dict:
    permitted = set(applicable)
    unavailable = [source_id for source_id in decision.basis_source_ids if source_id not in permitted]
    reasons = []
    if unavailable:
        reasons.append("inapplicable_basis_sources")
    if len(set(decision.basis_source_ids)) != len(decision.basis_source_ids):
        reasons.append("duplicate_basis_sources")
    if decision.decision != "REVIEW":
        if review_required:
            reasons.append("review_required")
        if not decision.basis_source_ids:
            reasons.append("missing_basis_sources")
    return {"passed": not reasons, "reasons": reasons, "inapplicable_source_ids": unavailable}


def assess_source_applicability(payload: str | dict, *, decision: str | dict | None = None) -> dict:
    """Return the permitted evidence pool and optionally check a decision's declared basis."""
    packet = (
        SourceApplicabilityInput.model_validate_json(payload)
        if isinstance(payload, str)
        else SourceApplicabilityInput.model_validate(payload)
    )
    assessments = {source.source_id: _assess_document(source, packet) for source in packet.sources}
    _apply_replacements(packet.sources, assessments)
    for source in packet.sources:
        assessments[source.source_id]["effective_on"] = source.effective_on.isoformat() if source.effective_on else None
    applicable = [source_id for source_id, row in assessments.items() if row["status"] == "applicable"]
    unresolved = [source_id for source_id, row in assessments.items() if row["status"] == "review"]
    reasons = []
    if packet.action_on is None:
        reasons.append("missing_action_date")
    if packet.jurisdiction is None:
        reasons.append("missing_action_jurisdiction")
    unresolved_codes = {code for source_id in unresolved for code in assessments[source_id]["reasons"]}
    if unresolved_codes.difference(SUPERSESSION_CONFLICTS):
        reasons.append("unresolved_source_metadata")
    reasons.extend(code for code in SUPERSESSION_CONFLICTS if code in unresolved_codes)
    if not applicable:
        reasons.append("no_applicable_sources")

    report = {
        "schema_version": "gtta.source-applicability-result@1.0",
        "action_on": packet.action_on.isoformat() if packet.action_on else None,
        "jurisdiction": packet.jurisdiction,
        "applicable_source_ids": applicable,
        "review_required": bool(reasons),
        "review_reasons": reasons,
        "unresolved_source_ids": unresolved,
        "sources": list(assessments.values()),
        "human_review_required": True,
        "limitations": "Uses caller-declared metadata and explicit full replacements within one jurisdiction. No interpretation, source verification, or legal clearance was performed.",
    }
    if decision is not None:
        answer = (
            SourceDecision.model_validate_json(decision)
            if isinstance(decision, str)
            else SourceDecision.model_validate(decision)
        )
        report["decision_check"] = _check_decision(answer, applicable, bool(reasons))
    return report
