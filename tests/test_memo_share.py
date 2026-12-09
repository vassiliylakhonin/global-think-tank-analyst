"""Public China–Laos rail control; wrong variants are intentionally synthetic."""

import json

import pytest
from typer.testing import CliRunner

from gtta.artifact import check_memo_artifact, get_memo_artifact_schema
from gtta.cli import app
from test_artifact import valid_mode_b
from test_freshness import payload


def rail_share():
    measure = {
        "unit": "freight trains",
        "population": "China–Laos Railway",
        "period_start": "2021-12-03",
        "period_end": "2022-04-03",
    }
    return {
        "subset": "cross-border freight trains",
        "numerator": dict(measure, count=427),
        "denominator": dict(measure, count=2023),
        "percent": "21.1",
    }


def rail_memo():
    memo = payload()
    # A frozen structural test, not a live source-verification or retrieval run.
    memo["evidence_mode"] = "illustrative source packet"
    claim = memo["claims"][0]
    del claim["evidence_as_of"]
    del claim["valid_for_days"]
    # SRC-01: https://en.ndrc.gov.cn/netcoo/goingout/202204/t20220421_1323569.html
    # SRC-02: https://en.ndrc.gov.cn/netcoo/goingout/202112/t20211224_1309173.html
    claim.update(
        text="Cross-border share of freight trains reported by NDRC on April 21, 2022.",
        provenance="primary",
        source_refs=["SRC-01", "SRC-02"],
    )
    claim["share"] = rail_share()
    return memo


def test_real_share_cli_check_and_render(tmp_path):
    path = tmp_path / "memo.json"
    path.write_text(json.dumps(rail_memo()))
    runner = CliRunner()
    checked = runner.invoke(app, ["check-artifact", str(path), "--json"])
    assert checked.exit_code == 0, checked.output
    assert json.loads(checked.output)["artifact"]["claims"][0]["share"] == rail_share()
    rendered = runner.invoke(app, ["render-artifact", str(path)])
    assert rendered.exit_code == 0, rendered.output
    assert "21.1% (427 cross-border freight trains / 2,023 total freight trains)" in rendered.output
    assert "China–Laos Railway; period: 2021-12-03 to 2022-04-03" in rendered.output


@pytest.mark.parametrize(
    "operand,field,bad_value,reason",
    [
        ("denominator", "population", "Lao domestic section", "population mismatch"),
        ("denominator", "period_end", "2022-04-21", "period mismatch"),
        ("denominator", "unit", "tonnes", "unit mismatch"),
        ("denominator", "count", 0, "greater than zero"),
        ("denominator", "count", 400, "cannot exceed"),
        ("numerator", "count", True, "valid integer"),
        ("numerator", "count", 427.0, "valid integer"),
        ("numerator", "period_start", 0, "YYYY-MM-DD"),
        ("numerator", "period_end", "2020-04-03", "must not be after"),
        (None, "percent", "22.1", "does not match"),
    ],
)
def test_wrong_or_incomplete_shares_fail(operand, field, bad_value, reason):
    memo = rail_memo()
    share = memo["claims"][0]["share"]
    (share if operand is None else share[operand])[field] = bad_value
    result = check_memo_artifact(json.dumps(memo))
    assert not result.passed
    assert any("share" in issue.path and reason in issue.message for issue in result.findings)


def test_absent_denominator_cannot_pass_cli(tmp_path):
    memo = rail_memo()
    del memo["claims"][0]["share"]["denominator"]
    path = tmp_path / "missing-denominator.json"
    path.write_text(json.dumps(memo))
    result = CliRunner().invoke(app, ["check-artifact", str(path), "--json"])
    assert result.exit_code == 1, result.output
    assert "denominator" in result.output


@pytest.mark.parametrize("count,total,percent", [(0, 8, "0.00"), (1, 8, "13"), (8, 8, "100.0000")])
def test_zero_tie_and_whole_shares(count, total, percent):
    memo = rail_memo()
    share = memo["claims"][0]["share"]
    share["numerator"]["count"] = count
    share["denominator"]["count"] = total
    share["percent"] = percent
    assert check_memo_artifact(memo).passed


@pytest.mark.parametrize("factory", [valid_mode_b, payload])
def test_unstructured_absolute_counts_remain_valid(factory):
    memo = factory()
    memo["claims"][0]["text"] = "The release reports 427 cross-border trains."
    report = check_memo_artifact(memo)
    assert report.passed
    assert "share" not in report.to_dict()["artifact"]["claims"][0]


def test_share_remains_v2_only():
    assert "MemoShare" not in get_memo_artifact_schema().get("$defs", {})
    assert "MemoShare" in get_memo_artifact_schema(strict=True)["$defs"]
    memo = valid_mode_b()
    memo["claims"][0]["share"] = rail_share()
    assert not check_memo_artifact(memo).passed
