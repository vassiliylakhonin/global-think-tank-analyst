"""Frozen illustrative decision controls, separate from the Mointy runs."""
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from gtta.cli import app
from gtta.decision import check_decision


def trial():
    return json.loads((Path(__file__).parents[1] / "examples/decisions/warehouse-trial.json").read_text())


def run(p, *args):
    return CliRunner().invoke(app, ["decision-check", "-", *args], input=json.dumps(p))


@pytest.mark.parametrize("value,code,operator", [(1, "HOLD", ">="), (2, "PROCEED", "<"), (3, "PROCEED", "<")])
def test_follow_up_is_derived_from_the_receipt(value, code, operator):
    p = trial()
    p["observations"][0]["value"] = value
    result = run(p)
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["decision"] == code
    assert report["basis_source_ids"] == ["PAIR-AB"]
    step = report["decision_memo"]["follow_up"]
    assert step["action"] == p["follow_up"][code.lower()]
    assert step["owner"] == "Procurement lead"
    assert step["change_if"] == f"observed {operator} 2 comparable quotes (equipment-trial)"


@pytest.mark.parametrize("change,reason", [({"value": None}, "observed_missing_value"), ({"period": "other"}, "period_mismatch")])
def test_review_cannot_be_a_go(change, reason):
    p = trial()
    p["observations"][0].update(change)
    result = run(p)
    assert result.exit_code == 0
    memo = json.loads(result.stdout)["decision_memo"]
    assert memo["decision"] == "REVIEW"
    assert memo["follow_up"]["action"] == p["follow_up"]["review"]
    assert reason in memo["follow_up"]["change_if"]


@pytest.mark.parametrize("extra,exit_code", [
    ({}, 0), ({"action": "PROCEED", "owner": "", "change_if": "never"}, 2),
    ({"basis_source_ids": ["B"]}, 1), ({"decision": "PROCEED"}, 1),
])
def test_legacy_decision_fields_are_checked_or_rejected(tmp_path, extra, exit_code):
    p = trial()
    p.pop("follow_up")
    path = tmp_path / "answer.json"
    path.write_text(json.dumps({"decision": "HOLD", "basis_source_ids": ["PAIR-AB"], **extra}))
    assert run(p, "--decision", str(path)).exit_code == exit_code


def test_owner_cannot_be_blank():
    p = trial()
    p["follow_up"]["owner"] = " "
    assert run(p).exit_code == 2


@pytest.mark.parametrize("value,code", [(1, "HOLD"), (2, "PROCEED"), (3, "PROCEED"), (None, "REVIEW")])
def test_actions_never_change_the_existing_calculation(value, code):
    p = trial()
    p["observations"][0]["value"] = value
    current = json.loads(run(p).stdout)
    p.pop("follow_up")
    legacy = json.loads(run(p).stdout)
    assert legacy["decision"] == code
    current["decision_memo"].pop("follow_up")
    assert current == legacy


def test_mass_trigger_uses_the_normalized_threshold_and_draft_is_separate(tmp_path):
    p = trial()
    p["measure"] = "mass"
    p["observations"][0].update(unit="kg", value="1999.99")
    p["minimum"].update(unit="t", value=2)
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps({"memo": "PROCEED immediately"}))
    report = json.loads(run(p, "--memo", str(draft)).stdout)
    assert report["model_explanation"]["review_required"]
    assert report["decision_memo"]["follow_up"]["change_if"] == "observed >= 2000 kg (equipment-trial)"
    assert report["decision"] == "HOLD"


def test_legacy_receipt_round_trip_and_unverified_text(tmp_path):
    p = trial()
    p.pop("follow_up")
    original = check_decision(p)["decision_memo"]
    assert set(original) == {"decision", "basis_source_ids", "memo"}
    for text in (original["memo"], "PROCEED immediately"):
        submitted = {**original, "memo": text}
        result = check_decision(p, decision=submitted)
        path = tmp_path / "receipt.json"
        path.write_text(json.dumps(submitted))
        cli = run(p, "--decision", str(path))
        assert cli.exit_code == 0
        assert json.loads(cli.stdout) == result
        assert result["decision_check"]["passed"]
        assert result["decision_memo"] == original
        assert result["decision"] == "HOLD"
        assert result["model_explanation"] == {"text": text, "review_required": True}


@pytest.mark.parametrize("field,value", [
    ("action", "PROCEED"), ("owner", "Someone"), ("follow_up", {"action": "PROCEED"}),
    ("memo", {"action": "PROCEED"}), ("memo", None), ("memo", " "), ("confidence", "high"),
])
def test_memo_does_not_allow_unchecked_structured_fields(tmp_path, field, value):
    p = trial()
    p.pop("follow_up")
    submitted = {**check_decision(p)["decision_memo"], field: value}
    with pytest.raises(ValueError):
        check_decision(p, decision=submitted)
    path = tmp_path / "answer.json"
    path.write_text(json.dumps(submitted))
    assert run(p, "--decision", str(path)).exit_code == 2


@pytest.mark.parametrize("field,value,reason", [
    ("decision", "PROCEED", "decision_mismatch"),
    ("basis_source_ids", ["B"], "basis_mismatch"),
])
def test_memo_cannot_mask_incorrect_checked_fields(tmp_path, field, value, reason):
    p = trial()
    submitted = {"decision": "HOLD", "basis_source_ids": ["PAIR-AB"], "memo": "HOLD", field: value}
    path = tmp_path / "answer.json"
    path.write_text(json.dumps(submitted))
    result = run(p, "--decision", str(path))
    assert result.exit_code == 1
    receipt = json.loads(result.stdout)
    assert receipt["decision_check"]["reasons"] == [reason]
    assert receipt["decision_memo"]["follow_up"]["action"] == p["follow_up"]["hold"]
