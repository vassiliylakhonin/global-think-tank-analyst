# Offline regional evidence replay

Compare the same decision with complete evidence and one defective input, using the actual validators. The comparison is **clean vs mutated inputs on the same code**, not an old-vs-new release comparison. No model, API key, live feed, or customer record is used.

Run with Python 3.11+ and Pydantic 2 in an environment already provisioned for the packages. The runner loads source code from trusted local Git checkouts. Pass their roots in this order:

```sh
python scripts/regional_evidence_replay.py /path/to/gtta /path/to/central-asia /path/to/gulf
```

The replay exits nonzero if any scored check fails. The replay was verified on these exact default-branch **source revisions** (GTTA's PR base and the other repositories' main heads). No Registry PR or release is required:

- GTTA: `831501cc7235745a2fe957dec5f4cfc0ba46d416`
- Central Asia: `6c6514aa86add4c96cbb5e97a02f5391d27d249f`
- Gulf: `0943cf318e0c37a96b319b92c15a3679e8ed3e2d`

| Task | Clean result | One evidence mutation | Review boundary |
|---|---|---|---|
| GTTA: Is a fictional source applicable on the action date? | Decision's source basis passes; CAP-1 is applicable | Cite successor CAP-2 one day before it takes effect → submitted source basis fails | Reviewer decides which records govern the real decision. Passing is not a decision approval. |
| Central Asia: Can a ferry departure delay be substantiated? | 64,800 seconds (18h), actual departure tied to D01 | Blank the actual-departure source → needs human review, no computed offset or cause | Reviewer obtains matching departure records and substantiates any causal or contractual conclusion separately. |
| Gulf: Can a fictional charter's fuel cost be estimated from stated numbers? | USD 52,083.3–120,000, distance tied to A1 | Remove distance source → invalid input, no estimates | Both outputs require human review. Caller-stated provenance is not independent validation; no broker or insurer confirmed any figure. |

Observed: 3/3 complete inputs accepted for their limited task, 3/3 planted problems flagged, and 3/3 evidence anchors retained. The Gulf's human-review flag remained set on both variants. The primary material is synthetic. This is a small regression sentinel, **not** a measured gain over a previous release, reviewer time savings, model quality estimate, compliance or coverage determination. To measure reviewer impact, have independent reviewers blind-check clean and flawed packets with and without the tool, counting missed evidence problems and elapsed time; no such reviewer study was performed here.
