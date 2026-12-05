# Checked terminal capacity

This illustrative source packet uses fictional capacity notices and a minimum of 12.35 metric tonnes per day. On March 15, 2038, `CAP-ACTIVE` is the effective notice in the selected jurisdiction. Its 12,351 kg per day clears the inclusive minimum of 12,350 kg per day. The expected decision is `PROCEED` with `CAP-ACTIVE` as its claimed basis.

The Python driver selects the single applicable notice and normalizes the supplied measurement. It can render a short memo from the computed values or prepare a request for a model. It checks the source IDs and decision code for either response. The prose remains available for review.

## Reproduce from the repository root

Install GTTA first. Run the deterministic version with Python:

```sh
case_dir=examples/cookbooks/checked-capacity
scratch_dir="$(mktemp -d)"
python3 "$case_dir/run.py" draft > "$scratch_dir/response.jsonl"
python3 "$case_dir/run.py" verify "$scratch_dir/response.jsonl"
```

To generate the memo with a model, use the Apple Foundation Models Swift SDK and an available on-device model:

```sh
case_dir=examples/cookbooks/checked-capacity
scratch_dir="$(mktemp -d)"
python3 "$case_dir/run.py" prepare > "$scratch_dir/request.jsonl"
swift -module-cache-path "$scratch_dir/modules" \
  evals/skill-improvement/structured-decision/run-typed.swift \
  "$scratch_dir/request.jsonl" > "$scratch_dir/response.jsonl"
python3 "$case_dir/run.py" verify "$scratch_dir/response.jsonl"
```

The driver exposes the same Python functions used by the [source-applicability CLI](../../../docs/source-applicability.md) and the [quantity-check CLI](../../../docs/quantity-check.md). The case includes a superseded notice, a future replacement, a draft, and a notice from another jurisdiction. The model receives the selected notice's measurement and the computed comparison. The exercise supplies all metadata and quantities explicitly.

If the provider returns an error instead of a decision object, the verifier records a failed run. The deterministic route provides a locally reproducible check of source selection, arithmetic, and the decision contract.
