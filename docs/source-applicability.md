# Source applicability

`gtta source-applicability packet.json` prepares the source pool for a decision using metadata supplied by the caller. It uses the operation date and an exact jurisdiction identifier, which can include the relevant scope as part of the caller's identifier. It does not derive dates, legal status, or jurisdiction from document text. Keep the metadata and its provenance with the source packet.

## Example input

This is an illustrative source packet with fictional notices and a fictional jurisdiction.

```json
{
  "schema_version": "gtta.source-applicability@1.0",
  "action_on": "2031-04-18",
  "jurisdiction": "ALPHA",
  "sources": [
    {"source_id": "NOTICE-A", "status": "final", "jurisdiction": "ALPHA", "effective_on": "2031-04-01"},
    {"source_id": "NOTICE-B", "status": "final", "jurisdiction": "ALPHA", "effective_on": "2031-04-20", "supersedes": "NOTICE-A"},
    {"source_id": "DRAFT-C", "status": "draft", "jurisdiction": "ALPHA"}
  ]
}
```

`NOTICE-A` is the only applicable source on April 18. On April 20, `NOTICE-B` applies and replaces `NOTICE-A`. Dates use `YYYY-MM-DD` and the effective date is inclusive. Jurisdiction identifiers match exactly after trimming. Status can be `final`, `draft`, or missing. Use `supersedes` for an explicitly declared full replacement within the same jurisdiction and include the earlier document in the packet. The check supports several applicable documents and leaves interpretation of their contents to the memo workflow.

An excluded draft, future document, or out-of-jurisdiction document can be classified even when its other fields are missing. A potentially applicable document lacking required metadata sets `review_required` and reports the missing fields by source ID. An unresolved declared replacement also requires review. An empty applicable pool requires review.

Two currently applicable notices claiming to replace the same predecessor are not a precedence rule. The checker returns `competing_supersession` and names the predecessor on each competing source row. A claimed replacement effective before its predecessor returns `supersession_effective_date_conflict` for human reconciliation, not a statement that retroactivity is invalid. Equal effective dates are allowed with one explicit replacement. A future or draft alternative does not create a conflict unless the caller later supplies an applicable final notice.

## Before and after generation

```sh
gtta source-applicability packet.json
gtta source-applicability packet.json --decision decision.json
```

Generate from the documents listed in `applicable_source_ids`. Keep excluded documents, links, and references to their IDs in the audit record outside the generation prompt. If `review_required` is true, return `REVIEW` and use `review_reasons` and the per-document reasons to explain what needs confirmation. Check the resulting decision with `--decision` before handing it to the caller. The command reads standard input when the packet path is `-`.

When an applicable notice supplies a capacity for a minimum-mass decision, pass the declared quantity and source ID to the [quantity check](quantity-check.md).

The optional decision file needs `decision` (`PROCEED`, `HOLD`, or `REVIEW`) and `basis_source_ids` (an array of source IDs). A decisive answer needs at least one applicable source. A `REVIEW` can have an empty basis. The check rejects unknown or excluded IDs, duplicates, or a decisive answer while review is required. A failed basis check returns exit code 1 with a JSON report. Malformed input returns exit code 2, and a successfully assessed packet without `--decision` returns 0 even if review is required.

The report applies only the metadata supplied to it. The operation date (`action_on`) and the effective date (`effective_on`) are not the date the document was issued, published, or retrieved. For a historical replay, filter the supplied register to sources known at the evidence cutoff before running the checker. Publishing dates, document expiry, partial amendments, exceptions, and overlapping jurisdictions are not tested. The result does not verify source content or establish legal clearance.
