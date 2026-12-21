# Public-source evidence pilot

**Status: predefined instrument with a [recorded small batched pilot](runs/2026-12-21-batched-agent-pilot/README.md).**
This does not replace the structural eval or make a GTTA usefulness claim.

**Claim under test:** under a fixed source packet and identical generation setup,
GTTA reduces acceptance of erroneous or unestablished transport claims without
increasing rejection of supported claims, and can change the resulting
approve/hold screening decision. The scenarios and decision rule are illustrative;
the three source extracts are brief numeric summaries of identified primary sources.
The source packets are closed: current live sources are not consulted at generation
or scoring time.

The frozen set covers Port of Los Angeles container scope/direction, U.S. BTS
freight modal and route scope, and a clean Eurostat rail control. Three cases,
12 claims, eight supported and four not supported; two expected HOLDs and one
expected APPROVE. Inspect the exact locators from the case file after generation.
The still-small, public-source case selection was authored by the maintainer-side
evaluation team. It is not model-training contamination-proof or a practitioner
holdout. Do not extrapolate beyond the tested tasks, models and settings.

```bash
python3 evals/evidence-pilot/run.py self-test
python3 evals/evidence-pilot/run.py prepare /tmp/gtta-evidence-run
# Run each request in a fresh context through the same model, same settings
# and no retrieval, without showing it mapping.json or answer-key.json.
python3 evals/evidence-pilot/run.py score /tmp/gtta-evidence-run outputs.jsonl
```

The first command only tests the fixture and scorer. Prepare produces
`requests.jsonl` (six shuffled requests with opaque IDs), `mapping.json` and
`manifest.json`. The analytical prompt, evidence and JSON contract are
identical across arms; only the full repository `SKILL.md` is added in the
skill arm. Freeze and record model name and version, settings, tool availability,
timestamp and executor before generation. Run all requests in independent
sessions; do not repair, regenerate, or omit failed outputs after inspecting the
key. Record a raw response as one JSONL line `{"id":"<opaque ID>","answer":"<raw response text>"}`.
Publish raw and scored outputs separately when available. Do not expose the key
or other responses to the models. No network or model client is included.

Primary count is missed errors (accepting contradicted or not-established claims);
report false alarms (rejecting supported claims), missing/invalid answers,
three-way labels, exact source IDs, and case decisions next to it. Missing
or malformed output is **not** a success: use the full denominators and report
it independently, not as a false alarm or a missed acceptance. Treat the
reason field and exact source support as something a human should still review;
this script does not grade free-text explanations. Review scored per-claim
rows without arm labels first if possible. Distinguish the task decision
from draft confidence; a correctly cautious HOLD can still miss individual issues.
Report the paired case results and null outcomes as-is; no significance or
generalization from a three-case pilot. No release, schema, or production runtime changes.

To replay the batched pilot labels and decisions without calling a model:

```bash
python3 evals/evidence-pilot/run.py score-batched \
  evals/evidence-pilot/runs/2026-12-21-batched-agent-pilot/results.json
```
