#!/usr/bin/env python3
"""Reproduce the BLS reference decisions or report a separate live HTTPS probe."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


RUN = Path(__file__).resolve().parents[1] / "evals/skill-improvement/public-documents/runs/2026-12-05/bls-archive"


def load(name):
    return json.loads((RUN / name).read_text(encoding="utf-8"))


def report(heading, message):
    print(message)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as file:
            file.write(f"\n### {heading}\n\n{message}\n")


def decision(packet, *, snapshots=None, timeout=15):
    command = [sys.executable, "-m", "gtta.cli", "decision-check", "-"]
    if snapshots is not None:
        command.extend(["--bls-html-dir", str(snapshots)])
    process = subprocess.run(command, input=json.dumps(packet), capture_output=True, text=True, timeout=timeout)
    if process.returncode:
        raise ValueError(process.stderr.strip() or f"decision-check exited with {process.returncode}")
    return json.loads(process.stdout)


def check_snapshot_result(case, expected, result, manifest):
    packet = case["packet"]
    archive = result["bls_archive"]
    cell = archive.get("cell", {})
    source = manifest[f"{expected['source_id']}.htm"]
    reason = [expected["review_reason"]] if expected["review_reason"] else []
    checks = {
        "decision": result["decision"] == expected["decision"],
        "basis": result["basis_source_ids"] == [expected["source_id"]],
        "review reason": result["review_reasons"] == reason,
        "source URL and date": (archive.get("url"), archive.get("released_on")) ==
        (source["official_url"], source["release_date"]),
        "source hash": archive.get("html_sha256") == source["sha256"],
        "printed value": cell.get("printed") == expected["printed"],
    }
    if expected["row_id"]:
        scope = "monthly SA" if packet["comparison"] == "monthly-sa" else "12-month NSA"
        checks["table locator"] = (
            cell.get("table") == "Table A"
            and cell.get("row") == packet["series"]
            and cell.get("column") == f"{packet['period']} {scope}"
            and cell.get("link") == f"{source['official_url']}#{expected['row_id']}"
            and cell.get("column_id") == expected["column_id"]
        )
    else:
        checks["table locator"] = (
            cell.get("table") == "Table A1"
            and cell.get("row") == f"{packet['series']} / previous quarter"
            and cell.get("column") == packet["metric"]
            and cell.get("link", "").startswith(f"{source['official_url']}#:~:text=Table%20A1.")
        )
    failures = [check for check, passed in checks.items() if not passed]
    if failures:
        raise ValueError(f"{case['id']} differs from the reference on {', '.join(failures)}")


def check_offline():
    manifest = load("captures.json")
    cases, key = load("cases.json"), load("key.json")
    if len(cases) != len(key) or {case["id"] for case in cases} != set(key):
        raise ValueError("case IDs differ from the reference key")
    with TemporaryDirectory(prefix="gtta-bls-snapshots-") as directory:
        snapshots = Path(directory)
        for name, source in manifest.items():
            with gzip.open(RUN / "snapshots" / f"{name}.gz", "rb") as file:
                data = file.read(source["size_bytes"] + 1)
            if len(data) != source["size_bytes"] or hashlib.sha256(data).hexdigest() != source["sha256"]:
                raise ValueError(f"{name} differs from the committed capture")
            (snapshots / name).write_bytes(data)
        for case in cases:
            result = decision(case["packet"], snapshots=snapshots)
            check_snapshot_result(case, key[case["id"]], result, manifest)
    report("BLS archived HTML replay", f"PASS — {len(cases)}/{len(cases)} decisions, sources and table locators; {len(manifest)} snapshot hashes verified.")


def probe_live():
    packet = load("live-request.json")
    try:
        result = decision(packet, timeout=55)
    except (ValueError, subprocess.TimeoutExpired) as exc:
        report("BLS live HTTPS probe", f"UNAVAILABLE — {exc}")
        return
    reason = ", ".join(result["review_reasons"])
    if reason:
        report("BLS live HTTPS probe", f"{result['decision']} — {reason}.")
    else:
        expected = load("key.json")["B01"]
        matches = result["decision"] == expected["decision"]
        outcome = "matches the saved reference" if matches else "differs from the saved reference"
        report("BLS live HTTPS probe", f"AVAILABLE — {result['decision']} for the June 2024 CPI request ({outcome}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="probe the official BLS URL instead of replaying snapshots")
    args = parser.parse_args()
    if args.live:
        probe_live()
    else:
        try:
            check_offline()
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            parser.exit(1, f"BLS archive replay failed: {exc}\n")
