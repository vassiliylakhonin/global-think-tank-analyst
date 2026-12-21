# Decision check

`gtta decision-check packet.json` combines a caller-declared source register with a single inclusive-minimum rule. It selects the applicable observation for the operation date, normalizes comparable values, and produces a decision and its exact source basis. The receipt includes the calculation and a short memo rendered from that calculation.

## Illustrative input

This example uses a fictional source. The caller supplies the minimum of 8 samples.

```json
{
  "schema_version": "gtta.decision-check@1.0",
  "applicability": {
    "action_on": "2038-04-11",
    "jurisdiction": "LAKE",
    "sources": [
      {"source_id": "FIELD-A", "status": "final", "jurisdiction": "LAKE", "effective_on": "2038-04-01"}
    ]
  },
  "measure": "scalar",
  "observations": [
    {"source_id": "FIELD-A", "value": 7, "unit": "samples", "period": "day"}
  ],
  "minimum": {"value": 8, "unit": "samples", "period": "day"}
}
```

The example yields `HOLD` with `FIELD-A` as its exact basis. Use `scalar` for quantities with matching unit and period labels, including signed decimal values. Use `mass` for non-negative `kg` and metric `t` on a matching period. Use a JSON integer or a decimal string with a dot. Each source can declare one observation. The minimum may have its own `source_id` when it comes from the same register.

`PROCEED` means the selected observation meets the minimum, including equality. `HOLD` means it falls below it. `REVIEW` means the comparison has an input gap or ambiguity. Examples include unresolved applicability, zero or multiple applicable observations, a missing value, a mismatch of units or periods, or an inapplicable source for the minimum. When an applicable observation records a missing value, its ID remains the basis for `REVIEW`. A replacement conflict requires review even if only one competing notice has an extracted observation. The memo names the successor-to-predecessor links to reconcile instead of selecting one of them.

The receipt keeps the operation date and jurisdiction in `source_applicability`
and each source's effective date in its row. The field `minimum_source_id`
identifies the declared threshold source, or is null for a caller-supplied
minimum. An effective date says nothing about when a document was published.
When several applicable observations remain,
`review_observations` preserves their individual values, units, periods and
source IDs. The memo lists them for reconciliation. None is selected as the
basis of a comparison.

The observation-packet result covers the supplied rule and caller-declared records. Source authenticity, extraction, and any additional conditions belong in the surrounding analysis workflow. [Source applicability](source-applicability.md) · [Exact mass comparison](quantity-check.md).

## Read a BLS release

Use `gtta.bls-decision-check@1.0` to read official, dated BLS archive URLs. This source-backed example applies an illustrative minimum to the national CPI-U all-items figure in the June 2024 release. [BLS Table A](https://www.bls.gov/news.release/archives/cpi_07112024.htm#cpi_pressa).

```json
{
  "schema_version": "gtta.bls-decision-check@1.0",
  "as_of": "2024-07-11",
  "releases": ["https://www.bls.gov/news.release/archives/cpi_07112024.htm"],
  "series": "All items",
  "period": "2024-06",
  "comparison": "monthly-sa",
  "minimum": "0"
}
```

The example returns `HOLD`. The command selects the newest supplied URL dated on or before `as_of`, checks the date in the release, and reads one cell. List the candidate releases that belong to the question. For revised Productivity releases, supply the preliminary and revised URLs when the as-of date may fall on either side of the revision. The command uses calendar dates and does not discover other editions.

| Table | Request fields |
| --- | --- |
| CPI Table A, U.S. city average | `series` is the row label. `period` uses `YYYY-MM`. `comparison` is `monthly-sa` or `12-month-nsa`. |
| Productivity Table A1 | `series` is the sector label. `period` uses `YYYY-Qn`. `comparison` is `previous-quarter-annualized` or `year-over-year`. `metric` is the column label, such as `Labor productivity` or `Unit labor costs`. |

`minimum` is a percent as an integer or plain decimal string. The receipt includes the release URL and date, HTML SHA-256, table, row, column and printed text when identifiable. CPI supplies a row link and column ID. Productivity supplies a link to the Table A1 heading with sector, comparison window and metric in the receipt. Missing cells, scope conflicts, ambiguous layouts and fetch failures return `REVIEW` with the reason. Stale values from an older supplied release cannot fill a gap in the selected release.

```sh
gtta decision-check bls-packet.json
gtta decision-check bls-packet.json --bls-html-dir snapshots
```

The first command retrieves the selected canonical `www.bls.gov` archive URL via HTTPS. The second reads a saved `<archive filename>.htm` from the given directory and records `saved_html` as the input mode. Both routes parse the release bytes in the same way. Use trusted downloaded copies for an offline replay and record their hashes. [Four archived releases and 12-case trial](../evals/skill-improvement/public-documents/runs/2026-12-05/bls-archive/README.md).

## Generate and check a memo

```sh
gtta decision-check packet.json
gtta decision-check packet.json --decision model-decision.json
gtta decision-check packet.json --memo draft-explanation.json
```

Use `--decision` for an existing answer. It requires a decision code and the
exact set of source IDs. It also accepts the nonblank `memo` string from a
legacy `decision_memo` object, including receipts from the BLS archive path.

```json
{"decision": "HOLD", "basis_source_ids": ["PAIR-AB"], "memo": "Request a corrected quote."}
```

The checker compares only `decision` and `basis_source_ids`. Submitted prose
appears separately in `model_explanation` with `review_required: true`,
even if the text contradicts the code. The calculated `decision_memo` and
any follow-up action always come from the input packet and the calculation.
A passing check says nothing about the accuracy of submitted prose.

For a draft alone, pass an object containing just `memo` via `--memo`.
Choose one of the two options per invocation. A code or basis mismatch
returns exit 1 and a JSON receipt. Malformed inputs and additional fields
such as `action`, `owner`, or `follow_up` in the submitted answer return
exit 2. When rechecking a receipt with a follow-up plan, submit only the
code, source IDs and optional memo. Use `-` for the input packet on stdin.

## Hand a decision to a reviewer

Illustrative source packet for a fictional equipment shipment from China.
Run `gtta decision-check examples/decisions/warehouse-trial.json`. The analyst's
record `PAIR-AB` counts one offer covering Almaty warehouse 17 with known
extras. A second offer ends at warehouse 22 and omits the extra charges.
The declared minimum is two comparable quotes. HOLD means withhold selection.
The procurement lead requests a correction. A second qualifying offer changes
the result to PROCEED for human selection only. No booking is authorized.

The optional `follow_up` object on an observation packet requires nonblank
`owner`, `hold`, `proceed` and `review` strings. The owner supplies these
actions and must check their suitability. The receipt selects one action
by the computed code and derives `change_if` from the same inclusive
minimum, unit and period. REVIEW lists the blocking reasons to resolve
before recalculating. Omitting the object preserves the old receipt.
The caller is responsible for extracting and verifying the count. Prices,
route scope, signatures and the meaning of prose remain outside this check.

### Regression replay

Run `python -m pytest -q tests/test_decision_follow_up.py`. The controls
separate the decision code, source set, chosen action, owner and reversal
condition. They check a missing value, an incompatible period, equality,
both sides of the threshold and a conflicting proposed action.
An action and its wording earn no separate scores. The legacy receipt and
the new receipt compute the same decisions on the common inputs. This
exercise tests software behavior only. It measures no model or analyst lift.
