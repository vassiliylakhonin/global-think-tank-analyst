"""Score the publisher-table decision replay against its pre-run key."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


def exact_cell(table, row, column, value):
    fields = (table, row, column)
    if any(not isinstance(x, str) or not x for x in fields):
        raise ValueError("invalid cell key")
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("invalid cell value")
    try:
        number = Decimal(str(value).replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError("cell value must be numeric") from exc
    if not number.is_finite():
        raise ValueError("non-finite cell value")
    return (*fields, number)


def score(key, arm_outputs):
    if not isinstance(key, dict) or not key or set(arm_outputs) != {"plain", "gtta"}:
        raise ValueError("a nonempty frozen key and two arms are required")
    reports = {}
    for arm, rows in arm_outputs.items():
        if not isinstance(rows, list) or len(rows) != len(key) or any(not isinstance(row, dict) for row in rows):
            raise ValueError(f"one response per case required: {arm}")
        case_ids = [row.get("case") for row in rows]
        if any(not isinstance(c, str) for c in case_ids) or set(case_ids) != key.keys():
            raise ValueError(f"duplicate, missing, or unexpected case IDs: {arm}")
        metrics, cases = Counter(cases_total=len(key)), {}
        for answer in rows:
            case_id = answer["case"]
            expected = key[case_id]
            target_cells = Counter(exact_cell(*row) for row in expected["basis"])
            malformed = False
            try:
                observed_cells = Counter(exact_cell(row["table"], row["row"], row["column"], row["value"])
                                         for row in answer["basis"])
            except (KeyError, TypeError, ValueError):
                observed_cells, malformed = Counter(), True
            actual = answer.get("decision")
            decision_ok = actual == expected["decision"]
            basis_ok = not malformed and observed_cells == target_cells
            metrics["decision_correct"] += int(decision_ok)
            metrics["basis_exact_complete"] += int(basis_ok)
            metrics["decision_and_basis_correct"] += int(decision_ok and basis_ok)
            metrics["false_proceed"] += int(actual == "PROCEED" and not decision_ok)
            metrics["false_block"] += int(actual in ("HOLD", "REVIEW") and expected["decision"] == "PROCEED")
            metrics["invalid_case_answers"] += int(malformed or actual not in ("PROCEED", "HOLD", "REVIEW"))
            cases[case_id] = {"decision_correct": decision_ok, "basis_exact_complete": basis_ok}
        reports[arm] = {"counts": dict(metrics), "cases": cases}
    return reports


def self_test():
    key = {"a": {"decision": "REVIEW", "basis": [["A", "R", "C", "10"], ["B", "R", "C", "11"]]}}
    cells = [{"table": "A", "row": "R", "column": "C", "value": 10}, {"table": "B", "row": "R", "column": "C", "value": "11.0"}]
    bad = [{"case": "a", "decision": "PROCEED", "basis": cells[:1]}]
    good = [{"case": "a", "decision": "REVIEW", "basis": list(reversed(cells))}]
    out = score(key, {"plain": bad, "gtta": good})
    assert out["plain"]["counts"]["false_proceed"] == 1
    assert out["plain"]["counts"]["basis_exact_complete"] == 0
    assert out["gtta"]["counts"]["decision_and_basis_correct"] == 1
    for duplicate_or_wrong in (cells + cells[:1], [{**cells[0], "column": "X"}, cells[1]], [None]):
        bad = [{"case": "a", "decision": "REVIEW", "basis": duplicate_or_wrong}]
        mismatch = score(key, {"plain": bad, "gtta": good})
        assert mismatch["plain"]["counts"]["basis_exact_complete"] == 0
    print("Scorer controls passed; exact cells, missing/duplicate cells, wrong coordinates and false proceed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_subparsers(dest="cmd", required=True)
    group.add_parser("self-test")
    replay = group.add_parser("replay")
    replay.add_argument("key", type=Path)
    replay.add_argument("outputs", type=Path)
    args = parser.parse_args()
    if args.cmd == "self-test":
        self_test()
        return
    key = json.loads(args.key.read_text(encoding="utf-8"), parse_float=Decimal)
    outputs = json.loads(args.outputs.read_text(encoding="utf-8"), parse_float=Decimal)
    print(json.dumps(score(key, outputs["arms"]), indent=2))


if __name__ == "__main__":
    main()
