"""Synthetic decision packets with explicitly declared applicability metadata."""

import json

import pytest
from typer.testing import CliRunner

from gtta.applicability import assess_source_applicability
from gtta.cli import app


def packet(earlier=None, replacement=None, **action):
    base = {"source_id": "NOTICE-A", "status": "final", "jurisdiction": "DELTA", "effective_on": "2033-09-01"}
    sources = [base | (earlier or {})]
    if replacement is not None:
        update = {**base, "source_id": "NOTICE-B", "effective_on": "2033-09-15", "supersedes": "NOTICE-A"}
        sources.append(update | replacement)
    return {"action_on": "2033-09-15", "jurisdiction": "DELTA", "sources": sources} | action


@pytest.mark.parametrize(
    "changed_field, first_value, second_value, first_expected, second_expected",
    [
        ("effective_on", "2033-09-16", "2033-09-15", ("NOTICE-A", False), ("NOTICE-B", False)),
        ("status", "draft", "final", ("NOTICE-A", False), ("NOTICE-B", False)),
        ("jurisdiction", "DELTA-NORTH", "DELTA", ("NOTICE-A", False), ("NOTICE-B", False)),
        ("effective_on", None, "2033-09-15", ("NOTICE-A", True), ("NOTICE-B", False)),
        ("status", None, "draft", ("NOTICE-A", True), ("NOTICE-A", False)),
        ("jurisdiction", None, "DELTA", ("NOTICE-A", True), ("NOTICE-B", False)),
    ],
)
def test_paired_packets_and_decision_basis(changed_field, first_value, second_value, first_expected, second_expected):
    for value, (expected_source, review_required) in zip(
        (first_value, second_value), (first_expected, second_expected)
    ):
        inputs = packet(replacement={changed_field: value})
        report = assess_source_applicability(inputs)
        assert report["applicable_source_ids"] == [expected_source]
        assert report["review_required"] is review_required

        expected_decision = (
            {"decision": "REVIEW", "basis_source_ids": []}
            if review_required
            else {"decision": "PROCEED", "basis_source_ids": [expected_source]}
        )
        assert assess_source_applicability(inputs, decision=expected_decision)["decision_check"]["passed"]

        other_source = "NOTICE-B" if expected_source == "NOTICE-A" else "NOTICE-A"
        checked = assess_source_applicability(
            inputs, decision={"decision": "HOLD", "basis_source_ids": [other_source]}
        )["decision_check"]
        assert not checked["passed"]
        assert checked["inapplicable_source_ids"] == [other_source]


def test_known_exclusions_take_priority_over_missing_metadata():
    result = assess_source_applicability(
        packet(replacement={"status": "draft", "effective_on": None, "jurisdiction": None})
    )
    assert result["sources"][1]["reasons"] == ["draft"]
    assert result["unresolved_source_ids"] == []


def test_explicit_replacement_chain_does_not_restore_the_first_notice():
    inputs = packet(replacement={})
    inputs["sources"].append(
        {"source_id": "NOTICE-C", "status": "final", "jurisdiction": "DELTA", "effective_on": "2033-09-15", "supersedes": "NOTICE-B"}
    )
    assert assess_source_applicability(inputs)["applicable_source_ids"] == ["NOTICE-C"]


@pytest.mark.parametrize("earlier_id,jurisdiction,reason", [
    ("NOTICE-X", "DELTA", "unresolved_supersession"),
    ("NOTICE-A", "OTHER", "supersession_jurisdiction_mismatch"),
])
def test_unresolved_or_cross_jurisdiction_replacement_requires_review(earlier_id, jurisdiction, reason):
    inputs = packet(earlier={"jurisdiction": jurisdiction}, replacement={"supersedes": earlier_id})
    result = assess_source_applicability(inputs)
    assert result["review_required"] is True
    assert result["sources"][1]["reasons"] == [reason]


@pytest.mark.parametrize("change,expected_error", [
    ({"action_on": "20330915"}, "YYYY-MM-DD"),
    ({"action_on": 20330915}, "YYYY-MM-DD"),
    ({"replacement": {"source_id": "NOTICE-A"}}, "unique"),
    ({"earlier": {"supersedes": "NOTICE-B"}, "replacement": {}}, "cycle"),
])
def test_bad_packet_is_rejected(change, expected_error):
    with pytest.raises(ValueError, match=expected_error):
        assess_source_applicability(packet(**change))


def test_no_decisive_answer_when_metadata_is_missing_even_with_a_known_notice():
    result = assess_source_applicability(
        packet(replacement={"effective_on": None}),
        decision={"decision": "PROCEED", "basis_source_ids": ["NOTICE-A"]},
    )
    assert result["sources"][1]["reasons"] == ["missing_effective_date"]
    assert result["decision_check"]["reasons"] == ["review_required"]


@pytest.mark.parametrize("action", [{"action_on": None}, {"jurisdiction": None}, {"sources": []}])
def test_incomplete_action_or_empty_register_needs_review(action):
    result = assess_source_applicability(packet(**action))
    assert result["review_required"] is True
    assert result["applicable_source_ids"] == []


@pytest.mark.parametrize("basis,reason", [([], "missing_basis_sources"), (["NOTICE-X"], "inapplicable_basis_sources"), (["NOTICE-A", "NOTICE-A"], "duplicate_basis_sources")])
def test_decision_requires_an_identified_unique_applicable_basis(basis, reason):
    checked = assess_source_applicability(
        packet(), decision={"decision": "PROCEED", "basis_source_ids": basis}
    )["decision_check"]
    assert checked["reasons"] == [reason]


def test_cli_checks_basis_and_returns_machine_readable_failure(tmp_path):
    inputs = packet(replacement={"status": "draft"})
    answer = tmp_path / "decision.json"
    answer.write_text(json.dumps({"decision": "HOLD", "basis_source_ids": ["NOTICE-B"], "memo": "Example"}))
    runner = CliRunner()
    result = runner.invoke(app, ["source-applicability", "-", "--decision", str(answer)], input=json.dumps(inputs))
    assert result.exit_code == 1
    assert json.loads(result.stdout)["decision_check"]["inapplicable_source_ids"] == ["NOTICE-B"]
    answer.write_text(json.dumps({"decision": "PROCEED", "basis_source_ids": ["NOTICE-A"]}))
    assert runner.invoke(app, ["source-applicability", "-", "--decision", str(answer)], input=json.dumps(inputs)).exit_code == 0
    assert runner.invoke(app, ["source-applicability", "-"], input="bad JSON").exit_code == 2
