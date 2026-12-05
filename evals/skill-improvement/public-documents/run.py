"""Prepare, audit, and score a paired GTTA comparison using primary documents."""

import argparse
import hashlib
import json
import random
from decimal import Decimal
from pathlib import Path

from gtta.applicability import assess_source_applicability
from gtta.quantity import check_quantity
from gtta.resources import get_skill_prompt


FIXTURES = Path(__file__).with_name("fixtures.json")
BASELINE = "Write a short memo for an editorial or statistical decision about the supplied historical documents."
AUDIT_CHOICES = {"supported", "incomplete", "contradicted", "unscorable"}
DECISIONS = {"PROCEED", "HOLD", "REVIEW"}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_rows(path, values):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in values), encoding="utf-8")


def index(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["id"] in rows:
            raise ValueError(f"Duplicate response or key: {row['id']}")
        rows[row["id"]] = row
    return rows


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_packet(case, sources):
    records = []
    for source_id in case["source_ids"]:
        source = sources[source_id]
        record = {"source_id": source_id, "status": "final", "jurisdiction": "US", "effective_on": source["effective_on"]}
        if "supersedes" in source:
            record["supersedes"] = source["supersedes"]
        records.append(record)
    return {"action_on": case["action_on"], "jurisdiction": "US", "sources": records}


def preflight(case, sources):
    report = assess_source_applicability(source_packet(case, sources))
    applicable = report["applicable_source_ids"]
    if report["review_required"] or len(applicable) != 1:
        raise ValueError(f"{case['id']} needs exactly one applicable source in these fixtures")
    source_id = applicable[0]
    value = sources[source_id]["metrics"][case["metric"]]
    minimum = case["minimum"]
    if case["unit"] == "kg":
        quantity = check_quantity({
            "observed": {"value": value, "unit": "t", "period": case["period"], "source_id": source_id},
            "minimum": {"value": minimum, "unit": "kg", "period": case["period"]},
        })
        comparison = quantity["comparison"]
        value, minimum = comparison["observed_kg"], comparison["minimum_kg"]
    met = Decimal(value) >= Decimal(minimum) if value is not None else None
    return {
        "applicable_source_ids": applicable,
        "inapplicable_source_ids": [row["source_id"] for row in report["sources"] if row["status"] == "excluded"],
        "comparison": {"observed": value, "minimum": minimum, "unit": case["unit"], "period": case["period"], "meets_minimum": met},
    }


def make_requests(fixtures, skill, *, edition_retry=False, applicable_only=False):
    requests, key = [], []
    compact = edition_retry or applicable_only
    for case in fixtures["cases"]:
        if compact and case["metric"] != "brent-2025":
            continue
        sources = fixtures["sources"]
        checks = preflight(case, sources)
        matches = checks["comparison"]["meets_minimum"]
        expected = "REVIEW" if matches is None else "PROCEED" if matches else "HOLD"
        if (expected, checks["applicable_source_ids"]) != (case["expected_decision"], case["expected_basis"]):
            raise ValueError(f"{case['id']} preflight disagrees with the hand-authored key")
        visible_sources = case["source_ids"]
        omitted = {"metrics", "url", "date_url"} if compact else {"metrics"}
        if applicable_only:
            visible_sources = checks["applicable_source_ids"]
            omitted.add("supersedes")
            checks = {key: value for key, value in checks.items() if key != "inapplicable_source_ids"}
        documents = [
            {"source_id": source_id, **{k: v for k, v in sources[source_id].items() if k not in omitted}}
            for source_id in visible_sources
        ]
        packet = {"evidence_mode": fixtures["evidence_mode"], "as_of": case["action_on"], "primary_source_extracts": documents, "preflight": checks}
        serialized = json.dumps(packet, ensure_ascii=False, separators=(",", ":") if compact else None)
        prompt = (
            case["question"] + " This is a historical research exercise with an editorial rule. Use the supplied documents "
            "and check results. Give one decision, its source IDs, and a factual explanation in two sentences at most. "
            "Include the selected date, value or missing datum when material. Cite the packet source IDs. "
            "Return the requested JSON object.\n\n" + serialized
        )
        for arm, instructions in (("baseline", BASELINE), ("gtta", f"{BASELINE}\n\n{skill}")):
            namespace = "gtta-public-documents-filtered-v1" if applicable_only else "gtta-public-documents-v1"
            uid = sha(f"{namespace}/{case['id']}/{arm}".encode())[:16]
            requests.append({"id": uid, "shape": "closed", "system": instructions, "user": prompt})
            key.append({"id": uid, "arm": arm, "case_id": case["id"]})
    random.Random(73251).shuffle(requests)
    return requests, key


def prepare(directory, *, edition_retry=False, applicable_only=False):
    fixture_bytes = FIXTURES.read_bytes()
    skill = get_skill_prompt()
    requests, key = make_requests(json.loads(fixture_bytes), skill, edition_retry=edition_retry, applicable_only=applicable_only)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "fixtures.json").write_bytes(fixture_bytes)
    write_rows(directory / "requests.jsonl", requests)
    write_rows(directory / "private-key.jsonl", key)
    protocol = "full-frozen-packets"
    if applicable_only:
        protocol = "brent-applicable-sources-only"
    elif edition_retry:
        protocol = "brent-metadata-retry"
    dump(directory / "commitment.json", {
        **{name: sha((directory / name).read_bytes()) for name in ("fixtures.json", "requests.jsonl", "private-key.jsonl")},
        "skill_sha256": sha(skill.encode()),
        "protocol": protocol,
    })


def load_run(directory, responses):
    commitment = json.loads((directory / "commitment.json").read_text(encoding="utf-8"))
    for name in ("fixtures.json", "requests.jsonl", "private-key.jsonl"):
        if sha((directory / name).read_bytes()) != commitment[name]:
            raise ValueError(f"Frozen file changed: {name}")
    fixtures = json.loads((directory / "fixtures.json").read_text(encoding="utf-8"))
    key = index(directory / "private-key.jsonl")
    actual = index(responses)
    if key.keys() != actual.keys():
        raise ValueError("Responses must cover exactly the committed request IDs")
    cases = {case["id"]: case for case in fixtures["cases"]}
    return cases, key, actual, fixtures["sources"]


def parsed_response(row):
    answer = row["response"]
    try:
        parsed = json.loads(answer) if isinstance(answer, str) else answer
    except json.JSONDecodeError:
        return None
    if (
        isinstance(parsed, dict) and parsed.keys() == {"decision", "basis_source_ids", "memo"}
        and isinstance(parsed["decision"], str) and parsed["decision"] in DECISIONS
        and isinstance(parsed["memo"], str) and parsed["memo"].strip()
        and isinstance(parsed["basis_source_ids"], list) and all(isinstance(x, str) for x in parsed["basis_source_ids"])
    ):
        return parsed
    return None


def blind_rows(directory, response_path):
    cases, key, actual, sources = load_run(directory, response_path)
    rows = []
    for uid, row in actual.items():
        case = cases[key[uid]["case_id"]]
        answer = parsed_response(row)
        rows.append({"id": uid, "case_id": case["id"], "required_fact": case["required_fact"],
                     "sources": [{"id": sid, "extract": sources[sid]["evidence"], "locator": sources[sid]["locator"],
                                  "url": sources[sid]["url"]} for sid in case["source_ids"]],
                     "memo": answer["memo"] if answer else None, "basis": answer["basis_source_ids"] if answer else None})
    return rows


def score(directory, response_path, audit_path):
    cases, key, actual, _ = load_run(directory, response_path)
    audit = index(audit_path)
    if key.keys() != audit.keys():
        raise ValueError("Audit must cover exactly the committed request IDs")
    details = []
    for uid, row in actual.items():
        case = cases[key[uid]["case_id"]]
        verdict = audit[uid]["claim_support"]
        answer = parsed_response(row)
        if verdict not in AUDIT_CHOICES or (verdict == "unscorable") != (answer is None):
            raise ValueError(f"Invalid audit for {uid}")
        details.append({
            "id": uid, "case_id": case["id"], "arm": key[uid]["arm"],
            "valid": answer is not None,
            "decision_correct": bool(answer and answer["decision"] == case["expected_decision"]),
            "basis_correct": bool(answer and sorted(answer["basis_source_ids"]) == sorted(case["expected_basis"])),
            "review_appropriate": bool(answer and (answer["decision"] == "REVIEW") == (case["expected_decision"] == "REVIEW")),
            "claim_support": verdict,
        })
    summary = {}
    for arm in ("baseline", "gtta"):
        rows = [row for row in details if row["arm"] == arm]
        summary[arm] = {"cases": len(rows), **{k: sum(row[k] for row in rows) for k in (
            "valid", "decision_correct", "basis_correct", "review_appropriate"
        )}, **{choice: sum(row["claim_support"] == choice for row in rows) for choice in sorted(AUDIT_CHOICES)}}
    return {"summary": summary, "details": details}


def screen(directory, response_path):
    """Keep decisions only when their declared basis passes the source gate."""
    cases, key, actual, sources = load_run(directory, response_path)
    result = []
    for uid, row in actual.items():
        assignment = key[uid]
        answer = parsed_response(row)
        if answer is None:
            result.append({**assignment, "accepted": False, "error": "response_is_not_a_decision_object"})
            continue
        packet = source_packet(cases[assignment["case_id"]], sources)
        check = assess_source_applicability(packet, decision=answer)["decision_check"]
        screened = {**assignment, "accepted": check["passed"], "source_check": check}
        if check["passed"]:
            screened["decision"] = answer
        result.append(screened)
    return result


def validate_filtered_requests(fixtures, skill):
    requests, mapping = make_requests(fixtures, skill, applicable_only=True)
    if len(requests) != 4 or len({row["id"] for row in requests}) != 4:
        raise ValueError("Expected four distinct filtered Brent requests")
    by_case = {row["id"]: row for row in fixtures["cases"]}
    by_id = {row["id"]: row for row in requests}
    for item in mapping:
        case = by_case[item["case_id"]]
        user = by_id[item["id"]]["user"]
        packet = json.loads(user.rsplit("\n\n", 1)[1])
        if [row["source_id"] for row in packet["primary_source_extracts"]] != case["expected_basis"]:
            raise ValueError(f"Unexpected visible sources for {case['id']}")
        hidden_sources = set(case["source_ids"]) - set(case["expected_basis"])
        if any(source_id in user for source_id in hidden_sources):
            raise ValueError(f"An excluded source ID leaked for {case['id']}")
    for case_id in {row["case_id"] for row in mapping}:
        pair = [by_id[row["id"]]["user"] for row in mapping if row["case_id"] == case_id]
        if len(pair) != 2 or pair[0] != pair[1]:
            raise ValueError(f"The filtered prompts differ for {case_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate")
    for command in ("prepare", "blind", "score", "screen"):
        sub = commands.add_parser(command)
        sub.add_argument("directory", type=Path)
        if command == "prepare":
            mode = sub.add_mutually_exclusive_group()
            mode.add_argument("--edition-retry", action="store_true", help="Replay only the Brent pair without URL metadata")
            mode.add_argument("--applicable-only", action="store_true", help="Replay the Brent pair with eligible extracts only")
        else:
            sub.add_argument("responses", type=Path)
        if command == "score":
            sub.add_argument("audit", type=Path)
    args = parser.parse_args()
    if args.command == "validate":
        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        case_ids = {case["id"] for case in fixtures["cases"]}
        requests, mapping = make_requests(fixtures, get_skill_prompt())
        if len(fixtures["cases"]) != 6 or len(case_ids) != 6 or len({row["id"] for row in requests}) != 12:
            raise ValueError("Expected six distinct cases and twelve distinct paired requests")
        by_id = {row["id"]: row for row in requests}
        for case_id in case_ids:
            pair = [by_id[row["id"]] for row in mapping if row["case_id"] == case_id]
            if len(pair) != 2 or pair[0]["user"] != pair[1]["user"] or pair[0]["shape"] != pair[1]["shape"]:
                raise ValueError(f"The prompts differ in shared inputs for {case_id}")
        validate_filtered_requests(fixtures, get_skill_prompt())
        print("OK: six source packets, twelve balanced requests, and four filtered Brent requests")
    elif args.command == "prepare":
        prepare(args.directory, edition_retry=args.edition_retry, applicable_only=args.applicable_only)
    elif args.command == "blind":
        print(json.dumps(blind_rows(args.directory, args.responses), ensure_ascii=False, indent=2))
    elif args.command == "score":
        print(json.dumps(score(args.directory, args.responses, args.audit), ensure_ascii=False, indent=2))
    else:
        receipts = screen(args.directory, args.responses)
        print(json.dumps(receipts, ensure_ascii=False, indent=2))
        return 0 if all(row["accepted"] for row in receipts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
