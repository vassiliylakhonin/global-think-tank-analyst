"""Synthetic minimum-mass fixtures."""

import json
import subprocess
import sys
from decimal import localcontext
from pathlib import Path

import pytest
from typer.testing import CliRunner

from gtta.applicability import assess_source_applicability
from gtta.cli import app
from gtta.quantity import check_quantity


def packet(value=8200, unit="kg", **changes):
    return {
        "observed": {"value": value, "unit": unit, "period": "day", "source_id": "CAP-1"} | changes,
        "minimum": {"value": "8", "unit": "t", "period": "day"},
    }


@pytest.mark.parametrize("kg,expected", [(7999, "HOLD"), (8000, "PROCEED"), (8001, "PROCEED")])
def test_inclusive_minimum_below_at_and_above(kg, expected):
    result = check_quantity(packet(kg))
    assert result["decision"] == expected
    assert result["comparison"] == {
        "operator": ">=", "period": "day", "observed_kg": str(kg), "minimum_kg": "8000"
    }
    assert result["observed"]["source_id"] == "CAP-1"


def test_kg_and_tonnes_produce_the_same_decision():
    kg = check_quantity(packet(8200))
    tonnes = check_quantity(packet("8.200", "t"))
    assert kg["decision"] == tonnes["decision"] == "PROCEED"
    assert kg["comparison"] == tonnes["comparison"]


def test_conversion_does_not_round_under_a_low_decimal_precision():
    with localcontext() as context:
        context.prec = 2
        result = check_quantity(packet("7.99999999999999999999", "t"))
    assert result["decision"] == "HOLD"
    assert result["comparison"]["observed_kg"] == "7999.99999999999999999"


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"unit": None}, "observed_missing_unit"),
        ({"unit": "ton"}, "observed_unsupported_unit"),
        ({"period": None}, "observed_missing_period"),
        ({"period": "month"}, "period_mismatch"),
        ({"value": None}, "observed_missing_value"),
    ],
)
def test_missing_or_incompatible_quantity_metadata_requires_review(changes, reason):
    value, unit = changes.get("value", 8200), changes.get("unit", "kg")
    remaining = {key: field for key, field in changes.items() if key not in {"value", "unit"}}
    result = check_quantity(packet(value, unit, **remaining))
    assert result["decision"] == "REVIEW"
    assert result["review_reasons"] == [reason]
    assert result["comparison"] is None


@pytest.mark.parametrize("value", [8.2, "8,2", "8e3", "NaN", True, -1, "-1"])
def test_malformed_or_negative_values_are_rejected(value):
    with pytest.raises(ValueError, match="plain decimal string"):
        check_quantity(packet(value))


def test_full_route_posts_independent_source_and_quantity_checks():
    sources = {
        "action_on": "2036-10-07", "jurisdiction": "BOREAL",
        "sources": [
            {"source_id": "CAP-1", "status": "final", "jurisdiction": "BOREAL", "effective_on": "2036-10-01"},
            {"source_id": "CAP-2", "status": "final", "jurisdiction": "BOREAL", "effective_on": "2036-10-08", "supersedes": "CAP-1"},
        ],
    }
    assert assess_source_applicability(sources)["applicable_source_ids"] == ["CAP-1"]
    quantities = packet()
    accepted = {"decision": "PROCEED", "basis_source_ids": ["CAP-1"]}
    assert assess_source_applicability(sources, decision=accepted)["decision_check"]["passed"]
    assert check_quantity(quantities, decision=accepted)["decision_check"]["passed"]

    wrong_value = {**accepted, "decision": "HOLD"}
    assert assess_source_applicability(sources, decision=wrong_value)["decision_check"]["passed"]
    assert not check_quantity(quantities, decision=wrong_value)["decision_check"]["passed"]
    wrong_source = {**accepted, "basis_source_ids": ["CAP-2"]}
    assert check_quantity(quantities, decision=wrong_source)["decision_check"]["passed"]
    assert not assess_source_applicability(sources, decision=wrong_source)["decision_check"]["passed"]


def test_cli_returns_json_and_rejects_a_different_decision(tmp_path):
    decision = tmp_path / "decision.json"
    decision.write_text(json.dumps({"decision": "HOLD", "memo": "Illustrative outcome"}))
    result = CliRunner().invoke(
        app, ["quantity-check", "-", "--decision", str(decision)], input=json.dumps(packet())
    )
    assert result.exit_code == 1
    assert json.loads(result.stdout)["decision_check"] == {
        "passed": False, "submitted": "HOLD", "expected": "PROCEED"
    }
    value = json.dumps(packet(unit="ton"))
    decision.write_text('{"decision":"REVIEW"}')
    review = CliRunner().invoke(app, ["quantity-check", "-", "--decision", str(decision)], input=value)
    assert review.exit_code == 0
    assert json.loads(review.stdout)["review_reasons"] == ["observed_unsupported_unit"]
    err = CliRunner().invoke(app, ["quantity-check", "-"], input=json.dumps(packet(8.2)))
    assert err.exit_code == 2


def test_cookbook_runs_the_checked_route_and_records_an_invalid_model_reply(tmp_path):
    driver = Path(__file__).resolve().parents[1] / "examples" / "cookbooks" / "checked-capacity" / "run.py"
    response = tmp_path / "response.jsonl"
    draft = subprocess.run([sys.executable, str(driver), "draft"], check=True, capture_output=True, text=True)
    response.write_text(draft.stdout, encoding="utf-8")
    verify = [sys.executable, str(driver), "verify", str(response)]
    result = subprocess.run(verify, check=True, capture_output=True, text=True)
    receipt = json.loads(result.stdout)
    assert receipt["passed"]
    assert receipt["applicable_source_ids"] == ["CAP-ACTIVE"]
    assert receipt["quantity_check"]["expected"] == "PROCEED"
    assert "12351 kg per day" in receipt["memo"] and "12350 kg per day" in receipt["memo"]

    response.write_text(json.dumps({"id": "checked-capacity-boreal", "response": "Provider error"}), encoding="utf-8")
    failed = subprocess.run(verify, capture_output=True, text=True)
    assert failed.returncode == 1
    assert json.loads(failed.stdout) == {"passed": False, "error": "response_is_not_a_decision_object"}
