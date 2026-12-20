# Method-contract checker

`gtta check-contract` runs deterministic preflight checks on observable parts
of the Policy Risk Memo Architect method. Each finding has a stable rule ID and
severity, and the report records its ruleset version.

This is a deliberately narrow interface:

- Global Think Tank Analyst checks method declarations, provenance-tag
  presence, likely untagged claims, explicit confidence, selected mode shape,
  and empty generic advice. Exact per-claim accounting uses the structured
  [`MemoArtifact`](memo-artifact.md) interface.
- Agenda Intelligence MD checks the evidence-packet seam: claim/source
  references, declared quotes, lexical support, unmatched numbers, and packet
  completeness.
- Neither checker establishes factual truth. Human review remains required.

## Usage

```bash
gtta check-contract memo.md --mode B
gtta check-contract memo.md --mode B --json
gtta check-contract memo.md --mode B --format sarif --out gtta.sarif
cat memo.md | gtta check-contract - --mode B
```

SARIF output follows SARIF 2.1.0, preserves the stable GTTA rule IDs and
severity, and emits `startLine` when a finding has a deterministic Markdown
line. It is suitable for GitHub code-scanning upload; warnings remain warnings
and do not change the command's existing exit semantics.

The command exits non-zero only when an `error` finding exists. Warnings expose
possible method-shape problems without claiming that a deterministic heuristic
understands analytical quality.

## Ruleset `gtta-method-contract@1.2.3`

| Rule | Severity | Checks |
|---|---|---|
| GTTA001 | error | Memo text is not empty |
| GTTA002 | error | Evidence mode is declared |
| GTTA003 | error | Evidence mode is one of the canonical four values |
| GTTA004 | error | At least one Axis A provenance tag is present outside Mode F |
| GTTA005 | warning | An inference or analyst-judgment tag is present outside Mode F |
| GTTA006 | warning | Confidence uses an explicit Low / Moderate / High label outside Mode F |
| GTTA007 | warning | Modes B, E and G have a separate judgment-reversal heading; prose mentions and fenced examples do not satisfy this warning |
| GTTA008 | warning | Requested mode output markers are visible |
| GTTA009 | warning | Generic advice is replaced by an observable trigger |
| GTTA010 | warning | A likely material prose or table-cell claim has an inline Axis A provenance tag |

The rules intentionally do not require URLs to resolve, decide whether a cited
source supports a claim, forbid citations on inferences, or treat high
confidence under `reasoning-only` as an automatic error. Those judgments are
not deterministic consequences of the method contract.

GTTA010 is intentionally a warning: Markdown claim boundaries are heuristic.
Use `gtta check-artifact` when exact ledger coverage and cross-reference
validation are required.

Version 1.2.0 reduces layout noise without relaxing claim coverage. Recipient
and sender metadata, direct questions, Markdown table headers, and identifier
columns such as Option or Scenario are treated as layout. Claim-bearing cells
remain checked independently and their warning identifies the table column.
Mode-marker checks accept narrow equivalents such as `Scenario Planning` for
`Scenarios` and `What to Watch` for `Indicators`.

Version 1.2.1 recognizes `Evidence Evaluation Matrix` as a narrow Mode G
equivalent of `Evidence Matrix`. Rule IDs, severities, and claim-warning
coverage are unchanged.

Version 1.2.2 makes two narrow precision refinements. The exact mandatory
`EVIDENCE ACCESS LIMITED` scope disclosure is no longer treated as an
analytical claim by GTTA010. GTTA009 ignores a generic-advice phrase only when
that occurrence is quoted and the same line explicitly rejects or replaces
it; quoted advice used as an actual recommendation and later unquoted uses
remain warnings. Rule IDs and severities are unchanged.

Version 1.2.3 does not change which findings are stored. It makes configured
finding limits explicit. Contract JSON includes `findings_truncated`,
`truncated_rule_ids`, and `finding_limits`; text output states when truncation
occurred. The paired-eval report exposes the same flag globally, adds
`truncated_samples` and `truncated_rule_counts` to each arm, and records the
flag on every sample. GTTA010 remains limited to 25 stored findings per sample.
Counts for a truncated sample are lower bounds, not exact totals.

The versioning and automated gate for the stable v1 interface are documented
in [`contract-release-criteria.md`](contract-release-criteria.md).

## Opt-in v2

`--strict` or `--sources` selects the separate v2 profile. Existing v1 checks are
unchanged. See [local capture and strict declarations](local-evidence.md).
