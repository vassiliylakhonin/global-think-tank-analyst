"""Prepare and verify the checked-capacity illustrative memo."""

import argparse
import json
from pathlib import Path

from gtta.applicability import assess_source_applicability
from gtta.quantity import check_quantity
from gtta.resources import get_skill_prompt


HERE = Path(__file__).resolve().parent


def prepare_reports(case):
    applicability = assess_source_applicability(case["applicability"])
    candidates = applicability["applicable_source_ids"]
    if applicability["review_required"] or len(candidates) != 1:
        raise ValueError("This example needs one clear applicable capacity notice")
    source_id = candidates[0]
    packet = {
        "observed": {**case["capacities"][source_id], "source_id": source_id},
        "minimum": case["minimum"],
    }
    return applicability, packet, check_quantity(packet)


def prepare_request(case, applicability, quantity):
    context = case["applicability"]
    facts = {
        "action_on": context["action_on"],
        "jurisdiction": context["jurisdiction"],
        "applicable_source_ids": applicability["applicable_source_ids"],
        "review_required": applicability["review_required"],
        "quantity_check": quantity,
    }
    return {
        "id": case["id"],
        "shape": "closed",
        "system": get_skill_prompt(),
        "user": (
            "This is a fictional terminal-capacity exercise. Evidence mode: illustrative source packet. "
            "The operating rule is to proceed if the applicable capacity reaches the supplied daily minimum. "
            "Use the supplied quantity-check result. Return the decision code, the list of applicable source IDs "
            "that support the decision, and a short memo with the comparison in kilograms per day. "
            "Use only this exercise packet.\n\n"
            + json.dumps(facts, ensure_ascii=False)
        ),
    }


def draft_memo(case, quantity):
    source_id = quantity["observed"]["source_id"]
    comparison = quantity["comparison"]
    if comparison is None:
        memo = "Illustrative capacity decision requires review: " + ", ".join(quantity["review_reasons"]) + "."
    else:
        outcome = "meets" if quantity["decision"] == "PROCEED" else "falls below"
        memo = (
            f"In this illustrative case, capacity from {source_id} is {comparison['observed_kg']} kg "
            f"per {comparison['period']} and {outcome} the minimum of {comparison['minimum_kg']} kg "
            f"per {comparison['period']}."
        )
    return {"id": case["id"], "response": {
        "decision": quantity["decision"], "basis_source_ids": [source_id], "memo": memo
    }}


def verify_memo(case, applicability, packet, response_path):
    response = json.loads(response_path.read_text(encoding="utf-8"))
    if response["id"] != case["id"]:
        raise ValueError("Response ID does not match the example case")
    body = response["response"]
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            return {"passed": False, "error": "response_is_not_a_decision_object"}
    if not isinstance(body, dict) or not isinstance(body.get("memo"), str) or not body["memo"].strip():
        raise ValueError("Expected a decision object with a nonempty memo")
    source_result = assess_source_applicability(case["applicability"], decision=body)["decision_check"]
    quantity_result = check_quantity(packet, decision=body)["decision_check"]
    source_result["uses_capacity_source"] = packet["observed"]["source_id"] in body["basis_source_ids"]
    return {
        "passed": source_result["passed"] and source_result["uses_capacity_source"] and quantity_result["passed"],
        "applicable_source_ids": applicability["applicable_source_ids"],
        "source_check": source_result,
        "quantity_check": quantity_result,
        "memo": body["memo"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    commands.add_parser("draft")
    verification = commands.add_parser("verify")
    verification.add_argument("response", type=Path)
    args = parser.parse_args()
    case = json.loads((HERE / "case.json").read_text(encoding="utf-8"))
    applicability, packet, quantity = prepare_reports(case)
    if args.command == "prepare":
        print(json.dumps(prepare_request(case, applicability, quantity), ensure_ascii=False))
        return 0
    if args.command == "draft":
        print(json.dumps(draft_memo(case, quantity), ensure_ascii=False))
        return 0
    result = verify_memo(case, applicability, packet, args.response)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
