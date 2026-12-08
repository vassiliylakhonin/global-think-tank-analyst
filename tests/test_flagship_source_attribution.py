"""Regression for manually audited claims, not a live fact verifier."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
PROJECTIONS = EXAMPLES / "agenda-projections"
ACTION = "https://home.treasury.gov/news/press-releases/sb0477"
HISTORICAL = "https://home.treasury.gov/news/press-releases/sb0159"


def test_flagship_claims_do_not_conflate_two_treasury_releases():
    packet = json.loads((PROJECTIONS / "live-source-backed-memo.evidence.json").read_text())
    rows = packet["claims"]
    action = next(row for row in rows if "designated 35" in row["claim"])
    older = next(row for row in rows if "Zarringhalam-linked front companies" in row["claim"])
    assert "April 28, 2026" in action["claim"]
    assert {src["url"] for src in action["sources"]} == {
        ACTION, "https://ofac.treasury.gov/recent-actions/20260428"
    }
    assert "June 6, 2025" in older["claim"]
    assert {src["url"] for src in older["sources"]} == {HISTORICAL}


def test_flagship_public_copies_keep_events_separate():
    memo = (EXAMPLES / "live-source-backed-memo.md").read_text()
    brief = json.loads((PROJECTIONS / "live-source-backed-memo.brief.json").read_text())["what_changed"]
    signal = (ROOT / "signals/2026/2026-05-08.md").read_text()
    feed = json.loads((ROOT / "signals/feed.json").read_text())["items"]
    item = next(row for row in feed if "2026-05-08" in row["id"])
    assert "April 28, 2026" in memo and "June 6, 2025" in memo
    assert ACTION in memo and HISTORICAL in memo
    assert "2026-04-28" in brief and "2025-06-06" in brief
    for text in (signal, item["content_text"]):
        assert ACTION in text and HISTORICAL in text
        assert "2026-05-01" not in text and "May 1, 2026" not in text
