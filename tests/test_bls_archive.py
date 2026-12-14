"""Keep archive decisions tied to the requested cell and publication date."""

import json

import pytest
from typer.testing import CliRunner

from gtta import bls_archive
from gtta.cli import app

CPI = "https://www.bls.gov/news.release/archives/cpi_09112024.htm"
OLDER = "https://www.bls.gov/news.release/archives/cpi_08142024.htm"
HTML = """<div id="bodytext"><pre>Transmission of material in this release is embargoed until
8:30 a.m. (ET) Wednesday, September 11, 2024
</pre>
<table id="cpi_pressa">
<caption>Table A. Percent changes in CPI for All Urban Consumers (CPI-U): U.S. city average</caption>
<thead><tr><th rowspan="2" id="stub"></th>
<th colspan="2" id="monthly">Seasonally adjusted changes from preceding month</th>
<th rowspan="2" id="annual">Un-<br />adjusted<br />12-mos. ended<br />Aug. 2024</th></tr>
<tr><th headers="monthly" id="july">Jul.<br />2024</th>
<th headers="monthly" id="august">Aug.<br />2024</th></tr></thead>
<tbody>
<tr><th id="all">All items</th><td headers="all monthly july">0.1</td>
<td headers="all monthly august">0.2</td><td headers="all annual">2.5</td></tr>
<tr><th id="food">Food away from home(<a href="#cpi_pressa.f.1">1</a>)</th>
<td headers="food monthly july">0.2</td><td headers="food monthly august">0.3</td>
<td headers="food annual">4.0</td></tr></tbody>
<tfoot><tr><td colspan="4"><a id="cpi_pressa.f.1">(1)</a> Not seasonally adjusted.</td></tr></tfoot>
</table></div>"""


def packet(**updates):
    return {
        "schema_version": bls_archive.SCHEMA, "as_of": "2024-09-11", "releases": [CPI],
        "period": "2024-08", "series": "All items", "comparison": "monthly-sa", "minimum": "0.2",
        **updates,
    }


def test_saved_html_cli_links_exact_row_and_header(tmp_path):
    (tmp_path / "cpi_09112024.htm").write_text(HTML)
    result = CliRunner().invoke(app, ["decision-check", "-", "--bls-html-dir", str(tmp_path)], input=json.dumps(packet()))
    assert result.exit_code == 0, result.output
    receipt = json.loads(result.output)
    assert receipt["decision"] == "PROCEED"
    assert receipt["basis_source_ids"] == ["cpi_09112024"]
    assert receipt["bls_archive"]["cell"] == {
        "table": "Table A", "row": "All items", "column": "2024-08 monthly SA",
        "link": CPI + "#all", "column_id": "august", "printed": "0.2",
    }


@pytest.mark.parametrize(
    ("overrides", "old", "new", "reason"),
    [
        ({"series": "Food away from home"}, "", "", "bls_seasonal_adjustment_mismatch"),
        ({}, ">0.2</td><td headers", ">-</td><td headers", "bls_value_unavailable"),
        ({}, 'headers="all monthly august"', 'headers="all monthly july"', "bls_cell_missing_or_ambiguous"),
        ({}, "<th id=\"all\">All items</th>", "<th id=\"all\">Energy</th>", "bls_row_missing_or_ambiguous"),
        ({"period": "2024-06"}, "", "", "bls_period_not_in_table"),
        ({}, "September 11, 2024", "September 12, 2024", "bls_release_date_mismatch"),
    ],
)
def test_cpi_checks_fail_closed(monkeypatch, overrides, old, new, reason):
    def fetch(url, *, follow_redirects):
        assert url == CPI
        assert not follow_redirects
        return HTML.replace(old, new).encode(), "text/html", CPI

    monkeypatch.setattr(bls_archive, "fetch_https", fetch)
    result = bls_archive.check_bls_decision(packet(**overrides))
    assert result["decision"] == "REVIEW"
    assert result["review_reasons"] == [reason]


def test_unavailable_latest_does_not_use_an_older_release(monkeypatch):
    attempts = []

    def unavailable(url, *, follow_redirects):
        attempts.append(url)
        raise ValueError("source returned HTTP 403")

    monkeypatch.setattr(bls_archive, "fetch_https", unavailable)
    result = bls_archive.check_bls_decision(packet(releases=[OLDER, CPI]))
    assert result["decision"] == "REVIEW"
    assert result["review_reasons"] == ["bls_retrieval_failed"]
    assert attempts == [CPI]


def test_release_after_cutoff_is_not_fetched(monkeypatch):
    def fetch(url, *, follow_redirects):
        assert url == OLDER
        return HTML.replace("September 11, 2024", "August 14, 2024").encode(), "text/html", OLDER

    monkeypatch.setattr(bls_archive, "fetch_https", fetch)
    result = bls_archive.check_bls_decision(packet(releases=[CPI, OLDER], as_of="2024-09-10"))
    assert result["basis_source_ids"] == ["cpi_08142024"]


def test_official_archive_url_required():
    with pytest.raises(ValueError, match="canonical BLS"):
        bls_archive.check_bls_decision(packet(releases=["https://example.org/news.release/archives/cpi_09112024.htm"]))


def test_saved_bls_receipt_round_trip(tmp_path):
    (tmp_path / "cpi_09112024.htm").write_text(HTML)
    original = bls_archive.check_bls_decision(packet(), archive_dir=tmp_path)["decision_memo"]
    assert original["decision"] == "PROCEED"
    result = bls_archive.check_bls_decision(packet(), archive_dir=tmp_path, decision=original)
    submitted = tmp_path / "receipt.json"
    submitted.write_text(json.dumps(original))
    args = ["decision-check", "-", "--bls-html-dir", str(tmp_path), "--decision", str(submitted)]
    cli = CliRunner().invoke(app, args, input=json.dumps(packet()))
    assert cli.exit_code == 0
    assert json.loads(cli.stdout) == result
    assert result["decision_check"]["passed"]
    assert result["decision_memo"] == original
    assert result["model_explanation"] == {"text": original["memo"], "review_required": True}
