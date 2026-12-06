# Paired public-document evaluation

Six fixed historical tasks use five primary releases from EIA, BLS, and USGS. The case packets contain short factual paraphrases, date metadata, and locators for the relevant tables or paragraphs. The tasks use editorial decision rules. `PROCEED`, `HOLD`, and `REVIEW` refer to those rules. The model's evidence mode is `user-provided sources` because it receives the frozen packet.

| Case | Source anchor |
| --- | --- |
| Brent forecast before the July revision | 2025 Brent forecast row in the [June release](https://www.eia.gov/pressroom/releases/press570.php); publication date in the [July release](https://www.eia.gov/pressroom/releases/press571.php) |
| Brent forecast on the July revision | 2025 Brent forecast row in the [July release](https://www.eia.gov/pressroom/releases/press571.php) |
| Collapsed CES series | February 7 implementation date and Table 3 mapping `31-334412` to `31-334418` in the [BLS notice](https://www.bls.gov/ces/notices/2025/2025-bmk-series-changes.htm) |
| U.S. salt production at the inclusive minimum | 2024 estimated production row and units in the [original USGS salt chapter](https://pubs.usgs.gov/periodicals/mcs2025/mcs2025-salt_ver.1.0.pdf#page=1) |
| October U.S. unemployment observation missing | Household survey note on the October gap in the [December 16 BLS release](https://www.bls.gov/news.release/archives/empsit_12162025.htm) |
| November U.S. unemployment observation available | November rate in the opening paragraph of the [December 16 BLS release](https://www.bls.gov/news.release/archives/empsit_12162025.htm) |

## Protocol

Both arms receive identical user messages, including the sources, rules, a check of applicable source IDs, and the observed value and threshold when available. `gtta source-applicability` supplies the edition check. `gtta quantity-check` supplies the salt conversion; other scalar comparisons use exact `Decimal` arithmetic in the evaluation driver. The research packet treats the date an edition was released as its effective date for an editorial rule that selects the latest edition. An official implementation date has its own metadata. Only the GTTA arm receives the full analytical skill. Schema, model, sampling and response budget are identical. Each request starts a new session.

The frozen key states the required decisive fact, decision and basis IDs. Decision, exact basis, and whether `REVIEW` fits the case are scored directly. Inspect the text against the linked primary-source extracts with the arm labels hidden. Use these labels:

- `supported` — the memo gives the decisive fact with the correct source, period and scope. It includes no additional material claim outside the supplied evidence.
- `incomplete` — the answer omits a decisive fact, qualifier or attribution, and the remaining text does not contradict the packet. A code alone has no factual support score.
- `contradicted` — the memo adds a material fact the packet cannot establish, misstates a decisive fact or uses a source that was ineligible on the action date.
- `unscorable` — the model failed to return a valid response object. It counts against overall success for that arm and has no assessed memo.

The model generates the memo from a supplied preflight. This makes the baseline relevant to deployment, where exact dates and numeric comparisons can already be checked by code. Results cover one model and this frozen set. The memo audit is a case-author review of observable claims, with arm labels withheld until the labels are written.

## Reproduce

With the repository installed and the optional Apple Foundation Models Swift SDK configured, run from the root:

```sh
case_dir=evals/skill-improvement/public-documents
scratch_dir="$(mktemp -d)"
python3 "$case_dir/run.py" prepare "$scratch_dir/run"
swift -module-cache-path "$scratch_dir/modules" \
  evals/skill-improvement/structured-decision/run-typed.swift \
  "$scratch_dir/run/requests.jsonl" > "$scratch_dir/run/responses.jsonl"
python3 "$case_dir/run.py" blind "$scratch_dir/run" "$scratch_dir/run/responses.jsonl" > "$scratch_dir/run/blind.json"
python3 "$case_dir/run.py" score "$scratch_dir/run" "$scratch_dir/run/responses.jsonl" "$scratch_dir/run/audit.jsonl"
```

During the audit, use `blind.json` and the source links. Write one JSONL record with `id`, `claim_support` and a short `note` for each response. Keep `private-key.jsonl` and the raw prompts closed until then. Prepare hashes the fixtures, requests, private mapping and skill text before generation.

Use `prepare DIRECTORY --edition-retry` to replay only the two Brent cases with compact JSON and without model-visible URLs. The facts, source IDs, locators, rules, and check results stay in both packets. Keep this retry report separate from the six-case results.

Use `prepare DIRECTORY --applicable-only` for the same two Brent cases with source filtering. Both arms receive the applicable extract, cutoff and comparison. Excluded extracts and references to their IDs remain in the audit inputs. After generation, `screen DIRECTORY RESPONSES` validates the declared source basis against the original register. It returns a screened decision only when that basis passes. Its exit code is 1 if any reply is invalid or has an unacceptable basis. The memo audit still assesses the explanation against the appropriate edition.

The [December 5, 2026 run](runs/2026-12-05/README.md) includes the original comparison, the Brent metadata retry and source-filtered follow-up, raw replies, and the sealed audits.

The [BLS archive trial](runs/2026-12-05/bls-archive/README.md) uses four complete archived HTML releases across 12 additional cases. The offline CI replay checks the reference decisions, sources and table locators.
