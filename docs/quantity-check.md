# Quantity check

`gtta quantity-check quantities.json` evaluates `observed ≥ minimum` for mass expressed in kilograms (`kg`) or metric tonnes (`t`). Both values must use the same explicit period label, such as `day` or `shipment`. For fractions, use a decimal string with a dot. Integers may be supplied as JSON numbers.

## Illustrative input

```json
{
  "schema_version": "gtta.quantity-check@1.0",
  "observed": {"value": 12351, "unit": "kg", "period": "day", "source_id": "CAP-ACTIVE"},
  "minimum": {"value": "12.35", "unit": "t", "period": "day"}
}
```

The normalized values are `12351` and `12350` kg per day. The result is `PROCEED` at or above the minimum and `HOLD` below it. An unknown unit, a missing value or period, or differing period labels result in `REVIEW` with reason codes. Unit names and period labels are matched after trimming whitespace. Use the supported unit and period fields separately. Each operand can carry a caller-declared `source_id` for the audit trail.

The report preserves the supplied operands and returns the normalized values as decimal strings when a comparison is possible. The result covers the supplied inclusive minimum only. The caller owns extraction, the provenance of the input values, and any additional operating conditions.

## Before and after generating a memo

```sh
gtta source-applicability packet.json
gtta quantity-check quantities.json
gtta source-applicability packet.json --decision decision.json
gtta quantity-check quantities.json --decision decision.json
```

Choose observed values from applicable sources and include the computed comparison in the memo context. A `REVIEW` result identifies data to confirm before a dependent conclusion. When a decision file is supplied, the command checks its `decision` field against the computed code. Exit code 1 indicates disagreement, 2 indicates malformed input, and 0 indicates a completed comparison or a matching submitted decision. Use `-` as the quantity input path to read standard input.

The [checked-capacity cookbook](../examples/cookbooks/checked-capacity/README.md) combines the source check, arithmetic, and structured memo in one fictional example.

Use [decision check](decision-check.md) when one packet supplies dated source observations and an inclusive minimum. Its receipt binds the calculated decision to the exact source basis.
