"""Offline evidence replay; clean/mutated variants, NOT historical versions."""
import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
for name in ("gtta", "central", "gulf"):
    parser.add_argument(name, type=Path, help="path to a trusted repo checkout")
args = parser.parse_args()
for root in (args.gtta, args.central, args.gulf):
    sys.path.insert(0, str(root.resolve() / "src"))

from gtta.applicability import assess_source_applicability
from central_asia_caspian_compliance_server.departure_delay import audit_departure_delay
from gulf_middle_east_compliance_server.chokepoint import estimate_bypass_json

def run():
    # Same proposed action in both cases; only the cited record changes.
    sources = {"action_on": "2036-10-07", "jurisdiction": "BOREAL", "sources": [
        {"source_id": "CAP-1", "status": "final", "jurisdiction": "BOREAL", "effective_on": "2036-10-01"},
        {"source_id": "CAP-2", "status": "final", "jurisdiction": "BOREAL", "effective_on": "2036-10-08",
         "supersedes": "CAP-1"},
    ]}
    g = [assess_source_applicability(sources, decision={"decision": "PROCEED", "basis_source_ids": [source]})
         for source in ("CAP-1", "CAP-2")]

    cases = json.loads((args.central / "examples/kuryk-alat-departure-delay/cases.json").read_text())["cases"]
    packet = copy.deepcopy(next(case["packet"] for case in cases if case["id"] == "operator-attribution"))
    c = [audit_departure_delay(packet)]
    packet["actual"]["source_ref"] = ""
    c.append(audit_departure_delay(packet))

    def figure(low, high, ref):
        return {"low": low, "high": high, "source": ref}
    scenario = {"currency": "USD", "routes": [{
        "name": "fictional lane",
        "distance_nm": figure(1000, 1200, "A1 / synthetic distance"),
        "speed_knots": figure(10, 12, "A2 / synthetic speed"),
        "fuel_tonnes_per_sea_day": figure(30, 40, "A3 / synthetic fuel"),
        "fuel_price_per_tonne": figure(500, 600, "A4 / synthetic price"),
    }]}
    f = [json.loads(estimate_bypass_json(scenario))]
    del scenario["routes"][0]["distance_nm"]["source"]
    f.append(json.loads(estimate_bypass_json(scenario)))

    checks = {
        "GTTA": {
            "clean_acceptance": g[0]["decision_check"]["passed"],
            "mutation_detected": not g[1]["decision_check"]["passed"],
            "evidence_anchor": all(x["applicable_source_ids"] == ["CAP-1"] for x in g),
        },
        "Central Asia": {
            "clean_acceptance": c[0]["status"] == "delayed" and c[0]["offset_seconds"] == 64800,
            "mutation_detected": c[1]["status"] == "needs_human_review" and c[1]["offset_seconds"] is None
                and c[1]["cause_status"] == "not_assessed",
            "evidence_anchor": c[0]["evidence"]["actual"]["source_ref"] == "D01 / Actual departure",
        },
        "Gulf": {
            "clean_acceptance": f[0]["status"] == "estimate"
                and f[0]["routes"][0]["cost"]["fuel"] == {"low": 52083.3, "high": 120000.0},
            "mutation_detected": f[1]["status"] == "invalid_input" and "routes" not in f[1],
            "evidence_anchor": f[0]["routes"][0]["inputs"]["distance_nm"]["source"] == "A1 / synthetic distance",
            "human_review_required": all(x["human_review_required"] and x["result_is_not_a_finding"] for x in f),
        },
    }
    print(json.dumps({
        "method": "clean_vs_single_evidence_mutation; not a historical or human-outcome baseline",
        "revisions": {name: subprocess.check_output(
            ["git", "-C", str(getattr(args, name)), "rev-parse", "HEAD"], text=True).strip()
            for name in ("gtta", "central", "gulf")},
        "checks": checks,
        "observed": {"gtta": [x["decision_check"]["passed"] for x in g],
                     "central": [{"status": x["status"], "offset_seconds": x["offset_seconds"]} for x in c],
                     "gulf": [x["status"] for x in f]},
    }, indent=2))
    return all(all(result.values()) for result in checks.values())

if __name__ == "__main__":
    sys.exit(0 if run() else 1)
