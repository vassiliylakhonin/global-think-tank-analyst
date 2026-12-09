"""Recreate summary from a locked blind score sheet and revealed assignment."""
import json
import statistics
from pathlib import Path

here = Path(__file__).resolve().parent
scores = json.loads((here / "scores.json").read_text())
pairs = json.loads((here / "assignment.json").read_text())
required = {"D1","D2","E1","E2","U1","U2","A1","A2","R1","R2"}
by_id = {item["id"]: item for item in scores["scores"]}
assert len(by_id) == len(scores["scores"]) == 6
assert {match[arm] for match in pairs for arm in ("baseline","candidate")} == by_id.keys()
for score in by_id.values():
    assert score["points"].keys() == required
    assert all(type(point) is int and point in {0,1} for point in score["points"].values())
    assert isinstance(score["critical_errors"], list) and isinstance(score["factual_errors"], list)
deltas = []
for match in pairs:
    b, c = (by_id[match[arm]] for arm in ("baseline","candidate"))
    bs, cs = (sum(s["points"].values()) for s in (b,c))
    deltas.append(cs-bs)
    print(f"pair {match['pair']}: baseline {bs}/10, candidate {cs}/10, Δ {cs-bs:+}")
print("Median paired delta:", statistics.median(deltas))
print("Candidate critical errors:", sum(len(by_id[p["candidate"]]["critical_errors"]) for p in pairs))
print("Compare non-critical factual-error lists across each pair manually; wording alone is not an error-identity test.")
