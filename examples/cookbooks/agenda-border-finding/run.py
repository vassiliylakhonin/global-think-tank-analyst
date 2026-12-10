#!/usr/bin/env python3
"""Agenda -> GTTA, one verified comparison from a published table.

Use the official ADB PDF and Agenda checkout at commit
c3da4942572387c001cc78488e47ea42cd974ead (or the identical replay file):
python run.py --agenda /path/to/agenda-intelligence-md --pdf /path/to/adb.pdf

This cookbook runs the local Agenda table replay, then renders only a fixed
sentence from the two confirmed cells. A prose proposal is never approved.
It checks the stated PDF, not the validity of the underlying traffic counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ADB_URL = (
    "https://www.adb.org/sites/default/files/publication/"
    "1138211/seamless-borders-shared-growth-abec.pdf"
)
PDF_SHA256 = "2c0af74d5ef9cf247dc16a3eb8f062fcf2f3787806e432afa0e2203a53f5a173"
AGENDA_SHA256 = "84d0398ff4ccac02eab23397427b51749f95e1caab8881cb801453ef9f8da04e"
POINT = "Ak-Tilek"
YEAR = "2023"
MODE = "truck"


def proposal_conflicts(proposal: dict, canonical: dict) -> bool:
    """Reject type coercion (e.g. boolean masquerading as an integer)."""
    return any(type(proposal.get(k)) is not type(v) or proposal[k] != v for k, v in canonical.items())


def checked_finding(left: dict, right: dict, proposal: dict) -> dict:
    review = {"status": "review_required", "checked_sentence": None}
    for record, direction in ((left, "outbound"), (right, "inbound")):
        keys = {"status": "supported", "mode": MODE, "crossing": POINT, "year": YEAR, "direction": direction}
        if any(record.get(key) != value for key, value in keys.items()):
            return {**review, "reason": "missing_or_mismatched_cell_evidence"}
        if type(record.get("published_cell")) is not int or record["published_cell"] < 0:
            return {**review, "reason": "cell_is_not_a_nonnegative_count"}
    page, table = left.get("pdf_page"), left.get("table")
    if type(page) is not int or page < 1 or page != right.get("pdf_page") or table != "A1.9":
        return {**review, "reason": "source_locator_mismatch"}
    if right.get("table") != table:
        return {**review, "reason": "source_locator_mismatch"}

    outbound, inbound = left["published_cell"], right["published_cell"]
    relation = "lower" if outbound < inbound else "higher" if outbound > inbound else "equal"
    canonical = {
        "mode": MODE,
        "crossing": POINT,
        "year": YEAR,
        "outbound": outbound,
        "inbound": inbound,
        "outbound_vs_inbound": relation,
    }
    if proposal_conflicts(proposal, canonical):
        return {**review, "reason": "proposal_conflicts_with_checked_fields"}
    comparison = {"lower": "fewer than", "higher": "more than", "equal": "equal to"}[relation]
    sentence = (
        f"ADB Table {table} reports {outbound:,} outbound truck crossings at {POINT} in {YEAR}, "
        f"{comparison} the {inbound:,} inbound crossings."
    )
    return {
        "status": "source_bound",
        "checked_sentence": sentence,
        "citation": f"{ADB_URL}#page={page}",
        "checked_fields": canonical,
        "author_prose_status": "not_checked_and_excluded" if "memo" in proposal else "not_supplied",
    }


def run(agenda: Path, pdf: Path) -> dict:
    replay = agenda / "evals/claim_checks/pdf_border_traffic_replay.py"
    if hashlib.sha256(replay.read_bytes()).hexdigest() != AGENDA_SHA256:
        raise ValueError("Agenda replay does not match the pinned file")
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("ADB PDF does not match the pinned edition")
    api = runpy.run_path(str(replay))
    raw = subprocess.run(
        ["pdftotext", "-layout", str(pdf.resolve()), "-"],
        capture_output=True,
        check=True,
        encoding="utf-8",
        timeout=60,
    ).stdout
    tables, rejected = api["discover"](raw.split("\f"))
    verify = api["verdict"]

    # Same inputs as a typed candidate being tested, not numbers copied into output.
    proposal = {
        "mode": "truck",
        "crossing": POINT,
        "year": "2023",
        "outbound": 131006,
        "inbound": 174262,
        "outbound_vs_inbound": "lower",
    }
    outbound = verify(tables, rejected, MODE, POINT, "outbound", YEAR, proposal["outbound"])
    inbound = verify(tables, rejected, MODE, POINT, "inbound", YEAR, proposal["inbound"])
    duplicate = verify(tables, rejected, "passenger car", "Ak-Jol", "outbound", YEAR, 2404520)
    missing = verify(tables, rejected, MODE, POINT, "outbound", "2024", 131006)
    flipped_prose = "Outbound was higher than inbound: 131,006 vs 174,262."
    cases = {
        "clean": checked_finding(outbound, inbound, proposal),
        "swap_directions_same_numbers": checked_finding(
            outbound, inbound, {**proposal, "outbound": 174262, "inbound": 131006}
        ),
        "change_year_same_numbers": checked_finding(outbound, inbound, {**proposal, "year": "2022"}),
        "reverse_conclusion_same_numbers": checked_finding(
            outbound, inbound, {**proposal, "outbound_vs_inbound": "higher"}
        ),
        "change_mode_same_numbers": checked_finding(outbound, inbound, {**proposal, "mode": "bus"}),
        "contradictory_free_prose": checked_finding(outbound, inbound, {**proposal, "memo": flipped_prose}),
        "ambiguous_source": checked_finding(duplicate, inbound, proposal),
        "no_cell_for_year": checked_finding(missing, inbound, proposal),
    }
    expected = {
        "clean": ("source_bound", None),
        "swap_directions_same_numbers": ("review_required", "proposal_conflicts_with_checked_fields"),
        "change_year_same_numbers": ("review_required", "proposal_conflicts_with_checked_fields"),
        "reverse_conclusion_same_numbers": ("review_required", "proposal_conflicts_with_checked_fields"),
        "change_mode_same_numbers": ("review_required", "proposal_conflicts_with_checked_fields"),
        "contradictory_free_prose": ("source_bound", None),
        "ambiguous_source": ("review_required", "missing_or_mismatched_cell_evidence"),
        "no_cell_for_year": ("review_required", "missing_or_mismatched_cell_evidence"),
    }
    for name, result in cases.items():
        if (result["status"], result.get("reason")) != expected[name]:
            raise AssertionError((name, result))
        if result["status"] == "review_required" and result["checked_sentence"] is not None:
            raise AssertionError((name, "unchecked sentence leaked"))
    prose = cases["contradictory_free_prose"]
    if (
        prose["checked_sentence"] != cases["clean"]["checked_sentence"]
        or prose["author_prose_status"] != "not_checked_and_excluded"
        or flipped_prose in json.dumps(prose)
    ):
        raise AssertionError("free prose entered the checked output")
    if duplicate.get("reason") != "cross_mode_duplicate" or missing.get("reason") != "missing_cell":
        raise AssertionError("ambiguous or missing controls did not exercise Agenda")
    return {"checks": cases, "scope": "one diagnostic, not general memo verification"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agenda", type=Path, required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.agenda, args.pdf), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
