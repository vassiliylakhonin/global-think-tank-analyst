# Offline regional evidence replay

Compare the same decision with complete evidence and one defective input, using the actual validators. The comparison is **clean vs mutated inputs on the same code**, not an old-vs-new release comparison. No model, API key, live feed, or customer record is used.

Run with Python 3.11+ and Pydantic 2 in an environment already provisioned for the packages. The runner loads source code from trusted local Git checkouts. Pass their roots in this order:

```sh
python scripts/regional_evidence_replay.py /path/to/gtta /path/to/central-asia /path/to/gulf
```

The replay exits nonzero if any scored check fails. Take the following refs from the first run as exact **source revisions**, not Registry or release claims:

- GTTA: `83a40756e5a3c2a0ac503afeb2f7f66fdc3c2908`
- Central Asia: `5998f9bbd8d70bc2a22d35e15e5c71ea62f3b0c9`
- Gulf: `2e16e8eec5791137787c09ff955fb146ee6e46c1`

| Task | Clean result | One evidence mutation | Review boundary |
|---|---|---|---|
| GTTA: Is a fictional source applicable on the action date? | Decision's source basis passes; CAP-1 is applicable | Cite successor CAP-2 one day before it takes effect → submitted source basis fails | Reviewer decides which records govern the real decision. Passing is not a decision approval. |
| Central Asia: Can a ferry departure delay be substantiated? | 64,800 seconds (18h), actual departure tied to D01 | Blank the actual-departure source → needs human review, no computed offset or cause | Reviewer obtains matching departure records and substantiates any causal or contractual conclusion separately. |
| Gulf: Can a fictional charter's fuel cost be estimated from stated numbers? | USD 52,083.3–120,000, distance tied to A1 | Remove distance source → invalid input, no estimates | Both outputs require human review. Caller-stated provenance is not independent validation; no broker or insurer confirmed any figure. |

Observed: 3/3 complete inputs accepted for their limited task, 3/3 planted problems flagged, and 3/3 evidence anchors retained. The Gulf's human-review flag remained set on both variants. The primary material is synthetic. This is a small regression sentinel, **not** a measured gain over a previous release, reviewer time savings, model quality estimate, compliance or coverage determination. To measure reviewer impact, have independent reviewers blind-check clean and flawed packets with and without the tool, counting missed evidence problems and elapsed time; no such reviewer study was performed here.
