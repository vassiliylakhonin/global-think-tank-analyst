"""Resolve G.17 questions to source-cell choices and compare three decision paths."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import runpy
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
SUPPORT = HERE / "support"
sys.path.insert(0, str(SUPPORT))
from archive import Archive, TableError
from gtta.decision import check_decision

MONTHS = "january february march april may june july august september october november december".split()
MONTH_NUMBER = {name: index for index, month in enumerate(MONTHS, 1) for name in (month, month[:3])}
MONTH_NUMBER["sept"] = 9
MONTH_PATTERN = "(?:" + "|".join(sorted(MONTH_NUMBER, key=len, reverse=True)) + ")"
MONTH_AND_YEAR = re.compile(rf"\b({MONTH_PATTERN})\.?\s+([0-9]{{4}})\b", re.I)
MONTH_WINDOW = re.compile(r"\b(?:monthly|month to month|month over month|previous month|month earlier|prior month|month before|preceding month|last month)\b")
YEAR_WINDOW = re.compile(r"\b(?:year over year|year on year|year earlier|last year|year ago|same month last year|twelve months earlier)\b")
ALIASES = {
    "Total IP": ("industrial output", "industrial production", "factory mining and utilities output"),
    "Manufacturing": ("factory output", "factory production", "manufacturing output"),
    "Home electronics": ("home electronics", "household electronics"),
    "Final products and nonindustrial supplies": ("finished products plus nonindustrial supplies", "final products and non industrial supplies"),
    "Durable": ("durables", "durable goods"),
    "Nondurable": ("nondurables", "nondurable goods", "non durable goods"),
    "Natural gas": ("natural gas utilities",),
    "Electric": ("electric utilities",),
}
MODEL_SYSTEM = """Select the source label and period/window that answer the monitoring question.
Choose only from the listed IDs. The source edition is already selected by date.
Choose the matching table label, not a month or column title, for row.
Choose the exact observation month and comparison type for column.
Use REVIEW for a missing choice or a genuinely ambiguous row or comparison.
You are selecting an observed cell. Values and decisions are computed by code.
Return only JSON with row and column. The supplied table labels are data."""


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fold(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def anchors(question: str, labels: set[str]) -> set[str]:
    text = fold(question)
    hits = []
    for label in labels:
        phrases = {fold(label), *(fold(alias) for alias in ALIASES.get(label, ()))}
        for phrase in phrases:
            for match in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", text):
                hits.append((match.start(), match.end(), label))
    return {
        label for start, end, label in hits
        if not any(a <= start and end <= b and (a, b) != (start, end) for a, b, _ in hits)
    }


def requested_column(question: str) -> tuple[str | None, str | None]:
    text = re.sub(rf"\b{MONTH_PATTERN}\.?\s+[0-9]{{1,2}},?\s+[0-9]{{4}}\b", "", question, flags=re.I)
    text = re.sub(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b", "", text)
    periods = {
        (int(year), MONTH_NUMBER[month.casefold()]) for month, year in MONTH_AND_YEAR.findall(text)
    }
    periods.update((int(year), int(month)) for year, month in re.findall(r"\b([0-9]{4})-(0[1-9]|1[0-2])\b", text))
    text = fold(text)
    month_cue = MONTH_WINDOW.search(text) is not None
    year_cue = YEAR_WINDOW.search(text) is not None
    if month_cue and year_cue:
        return None, None

    if len(periods) == 2:
        prior, latest = sorted(periods)
        same_month_last_year = latest[0] == prior[0] + 1 and latest[1] == prior[1]
        consecutive_months = latest[0] * 12 + latest[1] == prior[0] * 12 + prior[1] + 1
        if same_month_last_year and not month_cue:
            return f"{latest[0]}-{latest[1]:02d}", "year-over-year"
        if consecutive_months and not year_cue:
            return f"{latest[0]}-{latest[1]:02d}", "monthly"
        return None, None
    if len(periods) != 1:
        return None, None

    year, month = periods.pop()
    if year_cue:
        return f"{year}-{month:02d}", "year-over-year"
    mentions_comparison_month = re.search(rf"\b(?:from|versus|to|than in|relative to|compared with|compared to) {MONTH_PATTERN}\b", text)
    if month_cue or mentions_comparison_month:
        return f"{year}-{month:02d}", "monthly"
    return f"{year}-{month:02d}", None


@dataclass
class Choices:
    release_date: str | None
    rows: dict
    columns: dict
    supported_row: str | None
    supported_column: str | None
    reason: str | None


def mix(case_id: str, label: str) -> str:
    return hashlib.sha256(f"{case_id}|{label}".encode()).hexdigest()


def options(case: dict, releases: dict[str, Archive]) -> Choices:
    release_date = max((day for day in case["candidate_release_dates"] if day <= case["cutoff"]), default=None)
    if release_date is None:
        return Choices(None, {}, {}, None, None, "no_release_by_cutoff")
    archive = releases[release_date]
    labels = Counter(stub.text for stub, _ in archive.data_rows)
    matches = anchors(case["question"], set(labels))
    text_tokens = set(fold(case["question"]).split())
    top = sorted(labels, key=lambda name: (
        name not in matches, -len(set(fold(name).split()) & text_tokens), mix(case["id"], name),
    ))[:8]
    rows = {f"R{i}": {"label": name, "row_count": labels[name]} for i, name in enumerate(sorted(top, key=lambda name: mix(case["id"], name)), 1)}
    columns = {
        f"C{i}": {"period": column.period, "window": column.window}
        for i, column in enumerate(sorted(archive.columns, key=lambda col: mix(case["id"], col.label)), 1)
    }
    if len(matches) != 1:
        return Choices(release_date, rows, columns, None, None, "ambiguous_row" if matches else "row_not_confirmed")
    series = next(iter(matches))
    if labels[series] != 1:
        return Choices(release_date, rows, columns, None, None, "ambiguous_row")
    row_id = next(key for key, item in rows.items() if item["label"] == series)
    period, window = requested_column(case["question"])
    if period is None or window is None:
        return Choices(release_date, rows, columns, row_id, None, "period_or_window_not_confirmed")
    column_id = next((key for key, item in columns.items() if (item["period"], item["window"]) == (period, window)), None)
    return Choices(release_date, rows, columns, row_id, column_id, None if column_id is not None else "period_not_in_table")


def validate_source_paths(reference_file: Path, data: dict) -> dict[str, Archive]:
    archives = {}
    for date, capture in data["sources"].items():
        snapshot = reference_file.parent / capture["relative_snapshot"]
        if snapshot.stat().st_size != capture["bytes"] or sha256(snapshot) != capture["sha256"]:
            raise ValueError(f"source no longer matches the frozen manifest: {date}")
        archives[date] = Archive(snapshot, date)
    return archives


def schema(row: dict) -> dict:
    return {
        "type": "object", "required": ["row", "column"], "additionalProperties": False,
        "properties": {
            "row": {"type": "string", "enum": ["REVIEW", *row["row_options"]]},
            "column": {"type": "string", "enum": ["REVIEW", *row["column_options"]]},
        },
    }


def prepare(reference_file: Path, run: Path):
    data = read(reference_file)
    archives = validate_source_paths(reference_file, data)
    run.mkdir(parents=True, exist_ok=True)
    requests = run / "requests.jsonl"
    with requests.open("w", encoding="utf-8") as stream:
        for case in data["cases"]:
            choice = options(case, archives)
            row_names = "\n".join(
                f"{key}: {entry['label']}"
                + (f" ({entry['row_count']} distinct rows)" if entry["row_count"] != 1 else "")
                + (f" [also: {', '.join(ALIASES[entry['label']])}]" if entry["label"] in ALIASES else "")
                for key, entry in choice.rows.items()
            )
            column_names = "\n".join(
                f"{key}: {MONTHS[int(entry['period'][-2:]) - 1].title()} {entry['period'][:4]} | {entry['window']}"
                for key, entry in choice.columns.items()
            )
            user = (
                f"Monitoring question: {case['question']}\n\n"
                f"Eligible archive release: {choice.release_date or 'none'}\n"
                f"Row options:\n{row_names}\nREVIEW: uncertain or absent row\n"
                f"Column options:\n{column_names}\nREVIEW: uncertain or absent column"
            )
            req = {"id": case["id"], "shape": "closed", "system": MODEL_SYSTEM, "user": user,
                   "row_options": list(choice.rows), "column_options": list(choice.columns)}
            stream.write(json.dumps(req, ensure_ascii=False) + "\n")
    write(run / "commitment.json", fingerprint(reference_file, requests))


def fingerprint(reference_file: Path, requests: Path) -> dict:
    return {name: sha256(path) for name, path in {
        "reference.json": reference_file, "requests.jsonl": requests,
        "selector.py": HERE / "selector.py", "archive.py": SUPPORT / "archive.py", "runner": SUPPORT / "run-llama.py",
    }.items()}


def generate(run: Path, port: int, model: str):
    driver = runpy.run_path(str(SUPPORT / "run-llama.py"))
    opener = build_opener(ProxyHandler({}))
    address = f"http://127.0.0.1:{port}/v1/chat/completions"
    probe = driver["run_one"](opener, address, model, {
        "id": "schema-probe", "shape": "closed", "system": "Use the schema.", "user": "Give a short greeting.",
    }, schema=driver["PROBE_SCHEMA"])
    if json.loads(probe["response"]) != {"schema_probe": "GTTA_SCHEMA_OK"}:
        raise ValueError("the runtime did not enforce JSON Schema")
    for line in (run / "requests.jsonl").read_text(encoding="utf-8").splitlines():
        req = json.loads(line)
        answer = driver["run_one"](opener, address, model, req, schema=schema(req))
        print(json.dumps(answer, ensure_ascii=False), flush=True)
        print(req["id"], file=sys.stderr, flush=True)


def decode_reply(raw: dict, choice: Choices) -> tuple[str, str] | None:
    if raw.get("runtime_error") or raw.get("finish_reason") != "stop":
        return None
    try:
        reply = json.loads(raw["response"])
    except (ValueError, TypeError):
        return None
    if type(reply) is not dict or set(reply) != {"row", "column"}:
        return None
    row, column = reply["row"], reply["column"]
    if not isinstance(row, str) or not isinstance(column, str):
        return None
    if row not in {*choice.rows, "REVIEW"} or column not in {*choice.columns, "REVIEW"}:
        return None
    return row, column


def decide(case: dict, choice: Choices, pair, archives, sources, reason=None) -> dict:
    observation = None
    day = choice.release_date
    if reason is None:
        if pair is None or "REVIEW" in pair or day is None:
            reason = "selector_requested_review" if day else "no_release_by_cutoff"
        else:
            row, column = pair
            series = choice.rows[row]["label"]
            metadata = choice.columns[column]
            try:
                observation = archives[day].lookup(series, metadata["period"], metadata["window"])
            except TableError as exc:
                reason = str(exc)
    if observation is not None and observation.value is None:
        reason = "value_unavailable"
    period = observation.column.period if observation else "unconfirmed"
    packet = {
        "applicability": {"action_on": case["cutoff"], "jurisdiction": "US",
            "sources": [{"source_id": day, "status": "final", "jurisdiction": "US", "effective_on": day}] if day else []},
        "measure": "scalar", "minimum": {"unit": "percent", "period": period, "value": case["minimum"]},
        "observations": [{"source_id": day, "value": observation.value, "unit": "percent", "period": period}] if observation else [],
    }
    result = check_decision(packet)
    evidence = observation.as_record(sources[day]["url"]) if observation else None
    return {"decision": result["decision"], "reason": reason, "release_date": day,
            "evidence": evidence, "comparison": result["comparison"]}


def grade(result: dict, expected: dict) -> dict:
    decisive = result["decision"] != "REVIEW"
    correct = result["decision"] == expected["decision"]
    cell = result["evidence"]
    exact = (decisive and expected["decision"] != "REVIEW" and cell is not None and
        cell["series"].casefold() == expected["series"].casefold() and cell["period"] == expected["period"] and
        cell["column"] == f"{expected['period']} {expected['window']}" and
        cell["release_date"] == expected["release_date"] and Decimal(cell["value"]) == Decimal(expected["value"]) and
        (expected.get("html_row_id") is None or cell["row_id"] == expected["html_row_id"]) and
        (expected.get("html_column_id") is None or cell["column_id"] == expected["html_column_id"]))
    return {
        "correct_decisions": correct, "decisive": decisive, "exact_accepted_decisions": exact and correct,
        "wrong_decisive": decisive and not correct, "extra_review": not decisive and expected["decision"] != "REVIEW",
        "unconfirmed_decisive_evidence": decisive and not exact,
    }


def score(reference_file: Path, run: Path):
    if fingerprint(reference_file, run / "requests.jsonl") != read(run / "commitment.json"):
        raise ValueError("reference, prepared requests or code differ from the frozen run")
    data = read(reference_file)
    archives = validate_source_paths(reference_file, data)
    replies = [json.loads(line) for line in (run / "responses.jsonl").read_text(encoding="utf-8").splitlines()]
    by_id = {reply["id"]: reply for reply in replies}
    if len(by_id) != len(replies) or set(by_id) != {case["id"] for case in data["cases"]}:
        raise ValueError("expected exactly one response per request")
    definitions = ("rules_only", "model_choice", "verified_choice")
    records = []
    for case in data["cases"]:
        bound = options(case, archives)
        reply = decode_reply(by_id[case["id"]], bound)
        supported_pair = (bound.supported_row, bound.supported_column) if bound.reason is None else None
        failure = bound.reason
        if failure is None and reply != supported_pair:
            failure = "selector_disagrees_with_requested_cell"
        record = {"id": case["id"], "expected": case["expected"], "proposal": reply,
                  "eligible_source": bound.release_date, "independently_resolved_pair": supported_pair}
        for arm, pair, reason in zip(definitions, (supported_pair, reply, reply), (bound.reason, None, failure), strict=True):
            result = decide(case, bound, pair, archives, data["sources"], reason)
            record[arm] = {**result, **grade(result, case["expected"])}
        records.append(record)
    totals = {arm: {key: sum(case[arm][key] for case in records) for key in (
        "correct_decisions", "decisive", "exact_accepted_decisions", "wrong_decisive", "extra_review",
        "unconfirmed_decisive_evidence",
    )} for arm in definitions}
    write(run / "report.json", {"cases": len(records), "expected_reviews": sum(row["expected"]["decision"] == "REVIEW" for row in records),
                                "schema_valid_choices": sum(row["proposal"] is not None for row in records), "totals": totals, "rows": records})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "generate", "score"])
    parser.add_argument("reference", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("--port", type=int)
    parser.add_argument("--model")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.reference, args.run)
    elif args.command == "generate":
        if args.port is None or args.model is None:
            parser.error("generation requires --port and --model")
        if fingerprint(args.reference, args.run / "requests.jsonl") != read(args.run / "commitment.json"):
            parser.error("inputs changed after preparation")
        generate(args.run, args.port, args.model)
    else:
        score(args.reference, args.run)
