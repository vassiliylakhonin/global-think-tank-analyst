"""Computed decisions retain their source basis independently of generated prose."""

import json

import pytest
from typer.testing import CliRunner

from gtta.cli import app
from gtta.decision import check_decision


def packet():
    original = {"source_id": "A", "status": "final", "jurisdiction": "ALPHA", "effective_on": "2037-04-01"}
    revision = {**original, "source_id": "B", "effective_on": "2037-04-03", "supersedes": "A"}
    return {
        "applicability": {"action_on": "2037-04-02", "jurisdiction": "ALPHA", "sources": [original, revision]},
        "measure": "scalar",
        "observations": [
            {"source_id": "A", "unit": "points", "period": "month", "value": 4},
            {"source_id": "B", "unit": "points", "period": "month", "value": 6},
        ],
        "minimum": {"unit": "points", "period": "month", "value": 5},
    }


@pytest.mark.parametrize("date,expected,basis", [("2037-04-02", "HOLD", "A"), ("2037-04-03", "PROCEED", "B")])
def test_decision_and_basis_change_on_the_effective_date(date, expected, basis):
    payload = packet()
    payload["applicability"]["action_on"] = date
    result = check_decision(payload)
    assert result["decision"] == expected
    assert result["basis_source_ids"] == [basis]
    assert result["comparison"]["minimum"] == "5"


@pytest.mark.parametrize("decision,basis,reason", [
    ("PROCEED", ["A"], "decision_mismatch"),
    ("HOLD", ["B"], "basis_mismatch"),
    ("HOLD", ["A", "A"], "basis_mismatch"),
])
def test_correct_source_is_insufficient_when_the_code_is_wrong(decision, basis, reason):
    check = check_decision(packet(), decision={"decision": decision, "basis_source_ids": basis})["decision_check"]
    assert not check["passed"]
    assert check["reasons"] == [reason]


def test_missing_observation_retains_its_source_and_accepts_review():
    payload = packet()
    payload["observations"][0]["value"] = None
    result = check_decision(payload, decision={"decision": "REVIEW", "basis_source_ids": ["A"]})
    assert result["decision"] == "REVIEW"
    assert result["review_reasons"] == ["observed_missing_value"]
    assert result["basis_source_ids"] == ["A"]
    assert result["decision_check"]["passed"]


@pytest.mark.parametrize("case", ["dated", "undated", "missing", "competing", "partial"])
def test_cli_preserves_observation_scope_and_review_context(case):
    payload = packet()
    register = payload["applicability"]
    first, revision = register["sources"]
    register["sources"].append({**first, "source_id": "LIMIT"})
    payload["minimum"]["source_id"] = "LIMIT"
    if case == "undated":
        del first["effective_on"]
    elif case == "missing":
        payload["observations"][0]["value"] = None
    elif case in ("competing", "partial"):
        revision.pop("supersedes")
        revision["effective_on"] = "2037-04-02"
        if case == "partial":
            payload["observations"][0]["value"] = None

    run = CliRunner().invoke(app, ["decision-check", "-"], input=json.dumps(payload))
    assert run.exit_code == 0, run.output
    report = json.loads(run.stdout)
    memo = report["decision_memo"]["memo"]
    assert "ALPHA" in memo and "2037-04-02" in memo
    assert report["source_applicability"]["action_on"] == "2037-04-02"
    if case == "dated":
        assert report["decision"] == "HOLD"
        assert report["basis_source_ids"] == ["A", "LIMIT"]
        assert "A (effective 2037-04-01)" in memo and "LIMIT (effective 2037-04-01)" in memo
        assert "4 points" in memo and "month" in memo and "2037-04-03" not in memo
        return

    assert report["decision"] == "REVIEW"
    assert report["comparison"] is None
    assert "meets the minimum" not in memo and "falls below" not in memo
    if case in ("competing", "partial"):
        assert report["basis_source_ids"] == []
        assert "A (effective 2037-04-01)" in memo and "B (effective 2037-04-02)" in memo
        assert "6 points" in memo and "month" in memo
        assert ("4 points" if case == "competing" else "missing value (points)") in memo
        assert [(row["source_id"], row["value"]) for row in report["review_observations"]] == [
            ("A", "4" if case == "competing" else None), ("B", "6"),
        ]
    elif case == "undated":
        assert "A (effective date missing)" in memo
        assert report["source_applicability"]["sources"][0]["effective_on"] is None
    else:
        assert "observed missing value" in memo and "A (effective 2037-04-01)" in memo
        assert "0 points" not in memo and "6 points" not in memo


@pytest.mark.parametrize("change,expected", [
    ("uncertain register", "unresolved_source_metadata"),
    ("no eligible observation", "no_applicable_observation"),
    ("multiple eligible observations", "multiple_applicable_observations"),
    ("future minimum", "inapplicable_minimum_source"),
    ("different units", "unit_mismatch"),
    ("different periods", "period_mismatch"),
])
def test_missing_or_incompatible_inputs_require_review(change, expected):
    payload = packet()
    if change == "uncertain register":
        payload["applicability"]["sources"][0]["status"] = None
    elif change == "no eligible observation":
        payload["observations"].pop(0)
    elif change == "multiple eligible observations":
        revision = payload["applicability"]["sources"][1]
        revision.pop("supersedes")
        revision["effective_on"] = "2037-04-01"
    elif change == "future minimum":
        payload["minimum"]["source_id"] = "B"
    elif change == "different units":
        payload["minimum"]["unit"] = "percent"
    else:
        payload["minimum"]["period"] = "year"
    result = check_decision(payload)
    assert result["decision"] == "REVIEW"
    assert expected in result["review_reasons"]
    assert result["comparison"] is None


def test_valid_distinct_minimum_source_is_part_of_the_exact_basis():
    payload = packet()
    payload["applicability"]["sources"].append({**payload["applicability"]["sources"][0], "source_id": "LIMIT"})
    payload["minimum"]["source_id"] = "LIMIT"
    result = check_decision(payload, decision={"decision": "HOLD", "basis_source_ids": ["LIMIT", "A"]})
    assert result["basis_source_ids"] == ["A", "LIMIT"]
    assert result["decision_check"]["passed"]


def test_cli_keeps_competing_observations_when_another_source_is_undated():
    payload = packet()
    sources = payload["applicability"]["sources"]
    sources[1] = {**sources[0], "source_id": "B"}
    sources.append({**sources[0], "source_id": "C", "effective_on": None})
    payload["observations"].append({**payload["observations"][0], "source_id": "C", "value": 99})
    run = CliRunner().invoke(app, ["decision-check", "-"], input=json.dumps(payload))
    assert run.exit_code == 0, run.output
    report = json.loads(run.stdout)
    assert report["decision"] == "REVIEW" and report["basis_source_ids"] == []
    assert report["comparison"] is None
    assert report["review_reasons"] == ["unresolved_source_metadata", "multiple_applicable_observations"]
    assert [row["source_id"] for row in report["review_observations"]] == ["A", "B"]
    memo = report["decision_memo"]["memo"]
    assert "C (effective date missing)" in memo and "99 points" not in memo


def test_inapplicable_minimum_is_kept_in_audit_only():
    payload = packet()
    payload["minimum"]["source_id"] = "B"
    report = check_decision(payload)
    assert report["minimum_source_id"] == "B"
    assert report["basis_source_ids"] == ["A"]
    assert "2037-04-03" not in report["decision_memo"]["memo"]


def test_unknown_measurement_source_is_malformed():
    payload = packet()
    payload["observations"][0]["source_id"] = "BOGUS"
    with pytest.raises(ValueError, match="source in the register"):
        check_decision(payload)


def test_negative_scalar_comparison_and_negative_mass_rejection():
    payload = packet()
    payload["observations"][0]["value"] = "-4.1"
    payload["minimum"]["value"] = "-4.2"
    assert check_decision(payload)["decision"] == "PROCEED"
    payload["measure"] = "mass"
    with pytest.raises(ValueError, match="mass must be non-negative"):
        check_decision(payload)


def test_memo_only_response_cannot_override_the_result_or_basis():
    payload = packet()
    inaccurate = "The observed 4 points meet the 5-point minimum."
    result = check_decision(payload, memo={"memo": inaccurate})
    assert result["decision_memo"] == {
        "decision": "HOLD", "basis_source_ids": ["A"],
        "memo": "The observed value of 4 points falls below the minimum of 5 points for the declared period (month). "
                "Action in ALPHA on 2037-04-02. Observation from A (effective 2037-04-01).",
    }
    assert result["model_explanation"] == {"text": inaccurate, "review_required": True}
    for field, value in (("decision", "PROCEED"), ("basis_source_ids", ["B"])):
        with pytest.raises(ValueError, match="Extra inputs"):
            check_decision(payload, memo={"memo": "Example", field: value})


def test_cli_exposes_receipt_blocks_wrong_decision_and_attaches_memo(tmp_path):
    runner = CliRunner()
    request = json.dumps(packet())
    response = tmp_path / "response.json"
    response.write_text('{"decision":"PROCEED","basis_source_ids":["A"]}', encoding="utf-8")
    rejected = runner.invoke(app, ["decision-check", "-", "--decision", str(response)], input=request)
    assert rejected.exit_code == 1
    assert json.loads(rejected.stdout)["decision_check"]["reasons"] == ["decision_mismatch"]
    response.write_text('{"memo":"The reported count is below the minimum."}', encoding="utf-8")
    attached = runner.invoke(app, ["decision-check", "-", "--memo", str(response)], input=request)
    assert attached.exit_code == 0
    assert json.loads(attached.stdout)["decision_memo"]["decision"] == "HOLD"
    conflict = runner.invoke(app, ["decision-check", "-", "--memo", str(response), "--decision", str(response)], input=request)
    assert conflict.exit_code == 2


@pytest.mark.parametrize("conflict, expected, reason", [
    ("fork-future", "PROCEED", None),
    ("fork-active", "REVIEW", "competing_supersession"),
    ("equal-effective-date", "PROCEED", None),
    ("reverse-effective-date", "REVIEW", "supersession_effective_date_conflict"),
])
def test_decision_resolves_only_unambiguous_replacement_metadata(conflict, expected, reason):
    payload = packet()
    register = payload["applicability"]
    register["action_on"] = "2037-04-03"
    original, revision = register["sources"]
    if conflict.startswith("fork"):
        register["sources"].append({
            **revision, "source_id": "C",
            "effective_on": "2037-04-04" if conflict == "fork-future" else "2037-04-03",
        })
    elif conflict == "equal-effective-date":
        original["effective_on"] = revision["effective_on"]
    elif conflict == "reverse-effective-date":
        revision["effective_on"] = "2037-03-31"

    # C has no extracted numeric observation. Its existence still matters.
    result = CliRunner().invoke(app, ["decision-check", "-"], input=json.dumps(payload))
    assert result.exit_code == 0
    report = json.loads(result.stdout)
    assert report["decision"] == expected
    if reason is None:
        assert report["basis_source_ids"] == ["B"]
        assert "meets the minimum" in report["decision_memo"]["memo"]
    else:
        assert report["comparison"] is None
        assert report["basis_source_ids"] == []
        assert reason in report["review_reasons"]
        explanation = report["decision_memo"]["memo"]
        assert "Review required" in explanation
        assert "B → A" in explanation
        if conflict == "fork-active":
            assert "C → A" in explanation
