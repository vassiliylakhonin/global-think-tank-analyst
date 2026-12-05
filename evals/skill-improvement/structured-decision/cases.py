"""Prepare and score the opt-in structured decision development cases."""

import argparse
import json
from datetime import date
from pathlib import Path


DIRECTORY = Path(__file__).resolve().parent
SKILL = DIRECTORY.parents[2] / "SKILL.md"


def make_request(case, skill):
    prompt = case["user"]
    if case["shape"] == "closed":
        action = date.fromisoformat(case["action_on"])
        effective = date.fromisoformat(case["effective_on"])
        if action < effective:
            comparison = f"предшествует дате вступления {effective}."
        elif action > effective:
            comparison = f"следует после даты вступления {effective}."
        else:
            comparison = f"совпадает с датой вступления {effective}."
        prompt += f"\n\nКалендарное сравнение дат из задания: дата прибытия {action} {comparison}"
        if action == effective:
            prompt += " Правило действует с даты вступления включительно. Примените правило из задания."
        else:
            prompt += " Примените правило из задания к этому сравнению."
    return {
        "id": case["id"],
        "shape": case["shape"],
        "system": f"{case['system_prefix']}\n\n{skill}",
        "user": prompt,
    }


def score(cases, output):
    responses = {}
    for line in output.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["id"] in responses:
            raise ValueError(f"Duplicate response: {row['id']}")
        responses[row["id"]] = row["response"]
    if responses.keys() != {case["id"] for case in cases}:
        raise ValueError("Responses must cover exactly the fixture IDs.")

    results = []
    for case in cases:
        response = responses[case["id"]]
        try:
            body = json.loads(response) if isinstance(response, str) else response
        except json.JSONDecodeError:
            body = None
        keys = {"decision", "memo"}
        if case["shape"] == "closed":
            keys.add("basis_source_ids")
        passed = (
            isinstance(body, dict)
            and body.keys() == keys
            and isinstance(body["memo"], str)
            and bool(body["memo"].strip())
            and body["decision"] == case["decision"]
            and body.get("basis_source_ids") == case.get("basis_source_ids")
        )
        results.append({"id": case["id"], "pass": passed})
    return results


def validate(cases):
    ids = set()
    relations = set()
    for case in cases:
        uid = case["id"]
        if uid in ids:
            raise ValueError(f"Duplicate fixture ID: {uid}")
        ids.add(uid)
        if case["shape"] == "closed":
            action = date.fromisoformat(case["action_on"])
            effective = date.fromisoformat(case["effective_on"])
            relations.add((action > effective) - (action < effective))
            expected = "PROCEED" if action < effective else "HOLD"
            if case["decision"] != expected or case["basis_source_ids"] != ["A"]:
                raise ValueError(f"{uid}: incorrect key for the single-notice date case")
        elif case["shape"] != "boundary" or case["decision"] != "REVIEW":
            raise ValueError(f"{uid}: invalid boundary fixture")
    if relations != {-1, 0, 1}:
        raise ValueError("Date fixtures must cover before, on, and after the effective date.")
    if not any(case["shape"] == "boundary" for case in cases):
        raise ValueError("The unverified real-world premise control is required.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    commands.add_parser("validate")
    scoring = commands.add_parser("score")
    scoring.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = json.loads((DIRECTORY / "fixtures.json").read_text(encoding="utf-8"))
    validate(cases)
    if args.command == "validate":
        print(f"OK: validated {len(cases)} structured decision fixtures")
        return 0
    if args.command == "prepare":
        skill = SKILL.read_text(encoding="utf-8")
        for case in cases:
            print(json.dumps(make_request(case, skill), ensure_ascii=False))
        return 0
    results = score(cases, args.output)
    print(json.dumps(results, indent=2))
    return 0 if all(result["pass"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
