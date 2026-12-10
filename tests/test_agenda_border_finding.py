"""The memo boundary can be tested offline without a PDF or Agenda checkout."""

import runpy
from pathlib import Path

REPLAY = Path(__file__).resolve().parents[1] / "examples" / "cookbooks" / "agenda-border-finding" / "run.py"
CHECK = runpy.run_path(str(REPLAY))["checked_finding"]
CELL = {"status": "supported", "mode": "truck", "crossing": "Ak-Tilek", "year": "2023", "table": "A1.9", "pdf_page": 50}
LEFT = {**CELL, "direction": "outbound", "published_cell": 71}
RIGHT = {**CELL, "direction": "inbound", "published_cell": 97}
PROPOSAL = {
    "mode": "truck", "crossing": "Ak-Tilek", "year": "2023",
    "outbound": 71, "inbound": 97, "outbound_vs_inbound": "lower",
}


def test_source_bound_text_is_rendered_not_copied():
    assert CHECK(LEFT, RIGHT, PROPOSAL)["checked_sentence"].endswith("fewer than the 97 inbound crossings.")
    result = CHECK(LEFT, RIGHT, {**PROPOSAL, "memo": "Outbound exceeded inbound; 71 vs 97."})
    assert result["author_prose_status"] == "not_checked_and_excluded"
    assert result["checked_sentence"] == CHECK(LEFT, RIGHT, PROPOSAL)["checked_sentence"]
    assert "exceeded" not in str(result)


def test_same_numbers_and_wrong_relation_or_direction_do_not_pass():
    for mutation in ({"outbound_vs_inbound": "higher"}, {"outbound": 97, "inbound": 71}, {"year": "2022"}):
        result = CHECK(LEFT, RIGHT, {**PROPOSAL, **mutation})
        assert result["status"] == "review_required"
        assert result["checked_sentence"] is None


def test_missing_or_wrong_scope_evidence_never_produces_checked_text():
    for mutation in ({"status": "insufficient"}, {"published_cell": True}, {"pdf_page": 49}, {"mode": "bus"}):
        result = CHECK(LEFT, {**RIGHT, **mutation}, PROPOSAL)
        assert result["status"] == "review_required"
        assert result["checked_sentence"] is None
