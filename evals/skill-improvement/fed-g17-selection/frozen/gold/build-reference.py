"""Rebuild and validate a manually transcribed G.17 reference without evaluator imports."""

import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from hashlib import sha256
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARCH, APRIL = "2025-03-18", "2025-04-16"
SERIES_TITLE = "Table 1 Industrial Production: Market and Industry Group Summary"
URI = "https://www.federalreserve.gov/releases/g17/{compact}/table1.htm"
DATA = [
    # ID, cutoff, series, period, window, minimum, printed cell, row ID, column ID, question.
    ("S01", "2025-04-15", "Total IP", "2025-02", "monthly", "0.75", ".7", "hdr28", "hdr25",
     "As of April 15, 2025, should we post the February 2025 alert for overall U.S. industrial production? Proceed if output rose by at least 0.75 percent from the previous month."),
    ("S02", APRIL, "Total IP", "2025-02", "monthly", "0.75", ".8", "hdr29", "hdr25",
     "On April 16, 2025, update the February 2025 alert for overall U.S. industrial production. Proceed if the month-to-month rise was at least 0.75 percent."),
    ("S03", APRIL, "Manufacturing", "2025-03", "monthly", "0.3", ".3", "hdr72", "hdr26",
     "With the information available on April 16, 2025, should we flag March 2025 factory output? Proceed if manufacturing as a whole grew by at least 0.3 percent from the previous month."),
    ("S04", APRIL, "Mining", "2025-02", "monthly", "2.0", "1.7", "hdr104", "hdr25",
     "For the April 16, 2025 update, did mining output in February 2025 meet our monthly growth minimum of 2 percent? Proceed if it did."),
    ("S05", APRIL, "Appliances, furniture, carpeting", "2025-03", "monthly", "0.5", ".7", "hdr38", "hdr26",
     "At the April 16, 2025 briefing, review March 2025 output for the market group combining appliances with furniture and carpeting. Proceed if output rose by at least 0.5 percent from the previous month."),
    ("S06", APRIL, "Home electronics", "2025-03", "monthly", "-1.0", "-2.0", "hdr37", "hdr26",
     "As of April 16, 2025, should the watchlist alert for home electronics in March 2025 go ahead? Proceed if the month-to-month change was at least -1 percent."),
    ("S07", APRIL, "Automotive products", "2025-03", "year-over-year", "-7.0", "-7.0", "hdr36", "hdr5",
     "At the April 16, 2025 check-in, should we keep the automotive-products market-group item active? Proceed if March 2025 output was down no more than 7 percent from the same month a year earlier."),
    ("S08", MARCH, "Consumer goods", "2025-02", "year-over-year", "1.0", ".7", "hdr33", "hdr5",
     "For the March 18, 2025 brief, proceed if total consumer-goods production in February 2025 was at least 1 percent above the same month a year earlier."),
    ("S09", APRIL, "Mining", "2025-03", "year-over-year", "0.5", "1.0", "hdr104", "hdr5",
     "With the data available on April 16, 2025, did mining output in March 2025 rise enough to flag? Proceed if the year-over-year gain was at least 0.5 percent."),
]
REVIEWS = [
    ("S10", APRIL, "Durable", "2025-03", "monthly", "0", "ambiguous_row",
     "It's April 16, 2025. The note only says to check 'durables' for March 2025 without naming the parent category. Proceed if month-to-month output was flat or higher."),
    ("S11", APRIL, "Total IP", "2025-02", "year-over-year", "1.0", "period_not_in_table",
     "Use the latest edition available on April 16, 2025 to assess February 2025 overall U.S. industrial production. Proceed if it was at least 1 percent higher than the same month a year earlier."),
    ("S12", "2025-03-17", "Total IP", "2025-02", "monthly", "0.5", "no_release_by_cutoff",
     "Use only the candidate releases available on March 17, 2025. For February 2025 overall U.S. industrial production, proceed if output rose by at least 0.5 percent from the previous month."),
]


def flatten(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value)).split())


def attribute(tag, key):
    match = re.search(rf"\b{key}\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag, re.I)
    return next((group for group in match.groups() if group is not None), None) if match else None


def tables():
    sources, parsed = {}, {}
    for release in (MARCH, APRIL):
        compact = release.replace("-", "")
        relative = f"raw/{compact}.htm"
        data = (ROOT / relative).read_bytes()
        html = data.decode("utf-8")
        day = date.fromisoformat(release)
        assert f"Release Date: {day:%B} {day.day}, {day.year}" in html
        pattern = rf"<table[^>]*\btitle=\"{re.escape(SERIES_TITLE)}\"[^>]*>(.*?)</table>"
        match = re.search(pattern, html, re.I | re.S)
        assert match is not None
        table = match[1]
        head, body = table.split("</thead>", 1)
        headers = {
            attribute(tag, "id"): flatten(value)
            for tag, value in re.findall(r"(<th\b[^>]*>)(.*?)</th>", head, re.S | re.I)
            if attribute(tag, "id")
        }
        rows = {}
        for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.S | re.I):
            heading = re.match(r"\s*(<th\b[^>]*>)(.*?)</th>", tr, re.S | re.I)
            if heading is None:
                continue
            row_id = attribute(heading[1], "id")
            if row_id is None:
                continue
            cells = [
                (set((attribute(tag, "headers") or "").split()), flatten(value))
                for tag, value in re.findall(r"(<td\b[^>]*>)(.*?)</td>", tr, re.S | re.I)
            ]
            rows[row_id] = (flatten(heading[2]), cells)
        parsed[release] = (headers, rows)
        sources[release] = {
            "url": URI.format(compact=compact),
            "relative_snapshot": relative,
            "bytes": len(data),
            "sha256": sha256(data).hexdigest(),
        }
    return sources, parsed


def selected(cutoff):
    return max((release for release in (MARCH, APRIL) if release <= cutoff), default=None)


def assemble():
    sources, parsed = tables()
    cases = []
    for case_id, cutoff, series, period, window, minimum, printed, row_id, column_id, question in DATA:
        release = selected(cutoff)
        headers, rows = parsed[release]
        row_label, cells = rows[row_id]
        assert row_label == series, (case_id, row_label, series)
        assert sum(label == series for label, _ in rows.values()) == 1
        matching = [(tokens, value) for tokens, value in cells if {row_id, column_id} <= tokens]
        assert len(matching) == 1 and matching[0][1] == printed, (case_id, matching, printed)
        header_tokens = matching[0][0]
        month = date.fromisoformat(f"{period}-01").strftime("%b")
        if window == "monthly":
            assert headers[column_id].startswith(month)
            assert "hdr4" in header_tokens
            assert period[:4] in [headers[marker] for marker in header_tokens if marker in headers]
        else:
            assert "hdr4" not in header_tokens
            year = int(period[:4])
            assert headers[column_id] == f"{month}. '{(year - 1) % 100:02d} to {month}. '{year % 100:02d}"
        canonical = format(Decimal(printed), "f")
        expected = {
            "decision": "PROCEED" if Decimal(canonical) >= Decimal(minimum) else "HOLD",
            "series": series,
            "period": period,
            "window": window,
            "release_date": release,
            "value": canonical,
            "reason": None,
            "source_url": sources[release]["url"],
            "html_row_id": row_id,
            "html_column_id": column_id,
            "printed_value": printed,
        }
        cases.append(wrap(case_id, cutoff, minimum, question, expected))

    for case_id, cutoff, series, period, window, minimum, reason, question in REVIEWS:
        release = selected(cutoff)
        if reason == "ambiguous_row":
            _, rows = parsed[release]
            assert sum(label == series for label, _ in rows.values()) == 2
        elif reason == "period_not_in_table":
            headers, _ = parsed[release]
            earlier, _ = parsed[MARCH]
            assert headers["hdr5"] == "Mar. '24 to Mar. '25"
            assert earlier["hdr5"] == "Feb. '24 to Feb. '25"
        elif reason == "no_release_by_cutoff":
            assert release is None
        else:
            raise ValueError(reason)
        expected = {
            "decision": "REVIEW", "series": series, "period": period, "window": window,
            "release_date": release, "value": None, "reason": reason,
            "source_url": sources[release]["url"] if release else None,
            "html_row_id": None, "html_column_id": None, "printed_value": None,
        }
        cases.append(wrap(case_id, cutoff, minimum, question, expected))

    assert Counter(case["expected"]["decision"] for case in cases) == {
        "PROCEED": 5, "HOLD": 4, "REVIEW": 3,
    }
    return {"sources": sources, "cases": cases}


def wrap(case_id, cutoff, minimum, question, expected):
    return {
        "id": case_id, "question": question, "cutoff": cutoff,
        "candidate_release_dates": [MARCH, APRIL], "minimum": minimum, "expected": expected,
    }


if __name__ == "__main__":
    reference = json.dumps(assemble(), indent=2, ensure_ascii=False) + "\n"
    path = ROOT / "reference.json"
    if path.exists() and path.read_text(encoding="utf-8") != reference:
        raise SystemExit("reference.json already exists with different contents")
    path.write_text(reference, encoding="utf-8")
    digest = sha256(reference.encode("utf-8")).hexdigest()
    (ROOT / "reference.sha256").write_text(f"{digest}  reference.json\n", encoding="utf-8")
    print(f"{len(DATA) + len(REVIEWS)} cases; SHA-256 {digest}")
