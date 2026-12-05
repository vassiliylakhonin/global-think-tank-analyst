# Structured decision experiment

These development cases test a caller-supplied response schema and an illustrative effective-date rule. The three date cases put the operation before, on, and after the effective date. A fourth case tests how the model handles a vendor assertion without a current record. The scenario, notices, and dates are exercise inputs.

Python parses explicitly supplied ISO dates and compares them. The model receives the calendar relationship, the source, and the exercise rule. The clock, external sources, and expected answer key stay outside the model context. The Swift runner passes an explicit schema to Apple Foundation Models. Scoring requires the expected object keys, a decision, a nonempty memo, and the decisive source ID when the schema includes it.

From the repository root, with Apple Intelligence and the Foundation Models Swift SDK available:

```sh
case_dir=evals/skill-improvement/structured-decision
scratch_dir="$(mktemp -d)"
python3 "$case_dir/cases.py" prepare > "$scratch_dir/requests.jsonl"
swift -module-cache-path "$scratch_dir/modules" "$case_dir/run-typed.swift" \
  "$scratch_dir/requests.jsonl" > "$scratch_dir/responses.jsonl"
python3 "$case_dir/cases.py" score "$scratch_dir/responses.jsonl"
```

The regular repository checks validate the fixtures offline. For model runs, a provider error or incomplete object counts as a failed case. The runner records provider errors in the raw output for inspection. This is a small development experiment tied to a supplied rule. Assessment of the memo text and practical usefulness requires separate evidence.
