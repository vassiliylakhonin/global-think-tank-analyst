import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from hashlib import sha256
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDITION_PAIRS = {
    "winter": ("2024-12-17", "2025-01-17"),
    "summer": ("2025-07-16", "2025-08-15"),
}
URL_TEMPLATE = "https://www.federalreserve.gov/releases/g17/{compact}/table1.htm"
SOURCES = {}

TABLE_TITLE = "Table 1 Industrial Production: Market and Industry Group Summary"

# These table-cell values were transcribed directly from the published Table 1.
# The validation below separately checks the saved original against these literals.
REVISIONS = [
    ("winter", "Total IP", "2024-11", "0", "-.1", ".2"),
    ("winter", "Consumer goods", "2024-11", "0.1", ".0", ".5"),
    ("winter", "Home electronics", "2024-11", "0", ".9", "-1.7"),
    ("summer", "Total IP", "2025-06", "0.35", ".3", ".4"),
    ("summer", "Automotive products", "2025-06", "-3.0", "-3.2", "-2.6"),
]
POINTS = [
    ("winter", "2024-12-17", "Total IP", "year-over-year", "2024-11", "-1.0", "-.9"),
    ("winter", "2024-12-17", "Automotive products", "year-over-year", "2024-11", "-7.0", "-7.4"),
    ("winter", "2025-01-17", "Total IP", "monthly", "2024-12", "0.9", ".9"),
    ("winter", "2025-01-17", "Home electronics", "monthly", "2024-12", "-0.9", "-.9"),
    ("winter", "2025-01-17", "Paper products", "year-over-year", "2024-12", "-1.6", "-1.7"),
    ("summer", "2025-07-16", "Clothing", "monthly", "2025-06", "0.2", ".1"),
    ("summer", "2025-07-16", "Clothing", "year-over-year", "2025-06", "-5.7", "-5.8"),
    ("summer", "2025-08-15", "Home electronics", "year-over-year", "2025-07", "9.8", "9.8"),
    ("summer", "2025-08-15", "Total IP", "monthly", "2025-07", "0", "-.1"),
    ("summer", "2025-08-15", "Final products and nonindustrial supplies", "monthly", "2025-07", "0", ".0"),
]
REVIEWS = [
    ("summer", "2025-07-15", "Total IP", "monthly", "2025-06", "0", "no_release_by_cutoff",
     "The supplied July and August editions are both later than the cutoff."),
    ("winter", "2025-01-17", "Total IP", "year-over-year", "2024-11", "-1.0", "period_not_in_table",
     "The selected January edition has a November monthly rate but only a December year-over-year column."),
    ("winter", "2024-12-17", "Durable", "monthly", "2024-11", "0", "ambiguous_row",
     "The exact row label appears twice under the market-group hierarchy and the query gives no parent group."),
    ("summer", "2025-08-15", "Capacity utilization, total industry", "monthly", "2025-07", "75", "row_not_in_table",
     "Table 1 covers output growth. The requested capacity-utilization series is outside this table."),
]
MONTH_HEADERS = {
    "2024-12-17": {"2024-11": "hdr24"},
    "2025-01-17": {"2024-11": "hdr23", "2024-12": "hdr24"},
    "2025-07-16": {"2025-06": "hdr25"},
    "2025-08-15": {"2025-06": "hdr24", "2025-07": "hdr25"},
}
YEAR_END = {
    "2024-12-17": "2024-11",
    "2025-01-17": "2024-12",
    "2025-07-16": "2025-06",
    "2025-08-15": "2025-07",
}


def text(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def attr(attrs, name):
    match = re.search(rf'\b{name}\s*=\s*(?:"([^"]+)"|([^\s]+))', attrs)
    return (match[1] or match[2]) if match else None


def original(release_date):
    compact = release_date.replace("-", "")
    path = ROOT / "raw" / f"{compact}.htm"
    data = path.read_bytes()
    document = data.decode("utf-8")
    heading = re.search(r'<div class="dates">Release Date: ([^<]+)</div>', document)
    assert date.fromisoformat(release_date).strftime("%B %-d, %Y") == heading[1]
    assert "Percent change, seasonally adjusted" in document
    match = re.search(
        rf'<table title="{re.escape(TABLE_TITLE)}"[^>]*>(.*?)</table>', document, flags=re.S
    )
    rows = []
    for row in re.findall(r'<tr>(.*?)</tr>', match[1], flags=re.S):
        label = re.search(r'<th ([^>]+)>(.*?)</th>', row, flags=re.S)
        if label:
            values = {
                frozenset((attr(attrs, "headers") or "").split()): text(value)
                for attrs, value in re.findall(r'<td ([^>]+)>(.*?)</td>', row, flags=re.S)
            }
            rows.append((text(label[2]), attr(label[1], "id"), values))
    SOURCES[release_date] = {
        "url": URL_TEMPLATE.format(compact=compact),
        "relative_snapshot": f"raw/{compact}.htm",
        "sha256": sha256(data).hexdigest(),
        "last_period_in_table": YEAR_END[release_date],
        "bytes": len(data),
    }
    return rows


def item(cases, documents, bucket, cutoff, series, window, period, minimum,
         printed=None, reason=None, note=None, group="point"):
    candidate_release_dates = EDITION_PAIRS[bucket]
    eligible = [day for day in candidate_release_dates if day <= cutoff]
    selection_date = max(eligible, default=None)
    matching = [row for row in documents.get(selection_date, []) if row[0] == series]
    column_id = row_id = value = None
    if window == "year-over-year":
        if YEAR_END.get(selection_date) == period:
            column_id = "hdr5"
    elif selection_date:
        column_id = MONTH_HEADERS[selection_date].get(period)
    if reason is None:
        assert len(matching) == 1 and column_id is not None
        row_id, values = matching[0][1:]
        observations = [record for headers, record in values.items() if column_id in headers]
        assert observations == [printed], (series, cutoff, observations, printed)
        value = format(Decimal(printed), "f")
        decision = "PROCEED" if Decimal(value) >= Decimal(minimum) else "HOLD"
    else:
        assert {
            "no_release_by_cutoff": selection_date is None,
            "period_not_in_table": selection_date is not None and column_id is None and len(matching) == 1,
            "ambiguous_row": len(matching) == 2 and column_id is not None,
            "row_not_in_table": selection_date is not None and not matching and column_id is not None,
        }[reason]
        decision = "REVIEW"
    cases.append({
        "id": f"G{len(cases) + 1:02}",
        "description": f"{series}, {window} percent change for {period} as of {cutoff}.",
        "release_pair": bucket,
        "case_group": group,
        "candidate_release_dates": list(candidate_release_dates),
        "cutoff": cutoff,
        "series": series,
        "window": window,
        "period": period,
        "minimum": minimum,
        "expected": {
            "release_date": selection_date,
            "source_url": SOURCES[selection_date]["url"] if selection_date else None,
            "value": value,
            "printed_value": printed,
            "decision": decision,
            "html_row_literal": series if row_id else None,
            "html_row_id": row_id,
            "html_column_id": column_id if row_id else None,
            "reason": reason,
            **({"note": note} if note else {}),
        },
    })


def main():
    documents = {edition: original(edition) for pair in EDITION_PAIRS.values() for edition in pair}
    cases = []
    for bucket, series, period, minimum, prior, revised in REVISIONS:
        new_date = date.fromisoformat(EDITION_PAIRS[bucket][1])
        old_cutoff = date.fromordinal(new_date.toordinal() - 1).isoformat()
        for part, cutoff, printed in [("revision-before", old_cutoff, prior),
                                      ("revision-on", new_date.isoformat(), revised)]:
            item(cases, documents, bucket, cutoff, series, "monthly", period, minimum, printed, group=part)
    for bucket, cutoff, series, window, period, minimum, printed in POINTS:
        item(cases, documents, bucket, cutoff, series, window, period, minimum, printed)
    for bucket, cutoff, series, window, period, minimum, reason, note in REVIEWS:
        item(cases, documents, bucket, cutoff, series, window, period, minimum, reason=reason, note=note, group="scope")
    assert Counter(row["expected"]["decision"] for row in cases) == {"PROCEED": 10, "HOLD": 10, "REVIEW": 4}
    for before, after in zip(cases[:10:2], cases[1:10:2], strict=True):
        assert before["expected"]["decision"] != after["expected"]["decision"]
    payload = {
        "protocol": {
            "name": "G.17 Federal Reserve Table 1 transfer",
            "unit": "percent",
            "publisher": "Board of Governors of the Federal Reserve System",
            "holdout": "24 author-defined cases from four release files disjoint from development editions",
            "source_selection": "latest supplied release on or before the cutoff; do not revert after selection",
            "comparison": "monthly or same-month year-over-year seasonally adjusted percent change",
            "decision_rule": "PROCEED if observed value >= case minimum, HOLD if below, REVIEW if scope is unresolved",
        },
        "sources": SOURCES,
        "cases": cases,
    }
    file = ROOT / "reference.json"
    file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    digest = sha256(file.read_bytes()).hexdigest()
    (ROOT / "reference.sha256").write_text(f"{digest}  reference.json\n")
    print(f"{len(cases)} cases; reference SHA256 {digest}")


if __name__ == "__main__":
    main()
