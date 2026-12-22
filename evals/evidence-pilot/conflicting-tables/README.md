# Conflicting publisher tables: exact-cell decision replay

**Observed result: tie.** Plain and GTTA each got all **4/4 decisions**
and **4/4 exact, complete evidence receipts**. Neither produced a false
proceed, false block, or invalid answer. This is descriptive evidence on
two source families, not an estimate of real-world uplift.

| Check | Correct decision | Evidence |
| --- | --- | --- |
| NY-LOAD | REVIEW | The two publisher tables' 2024 loaded-import cells differ by **759 TEU** and fall on opposite sides of 4,439,000. No explicit supersession rule is supplied. |
| NY-RAIL | PROCEED | Both 2024 rail-lift cells equal **639,657**, above 635,000. Conflict on loaded imports does not disqualify rail lifts. |
| BEA-BEFORE | HOLD | At 08:20 ET on 25 November, the eligible Q3 real-GDP advance estimate was **3.4% SAAR**, below 4.0%. |
| BEA-AFTER | PROCEED | After the 08:30 ET release, the eligible second estimate is **4.3% SAAR**; the earlier **3.4%** stays visible as a comparator, not the decision basis. |

The [Port Authority of New York and New Jersey](https://www.panynj.gov/port/en/our-port/facts-and-figures.html)
publishes the two full December-YTD matrices under the 2024 and 2025
sections of Annual Performance. We have not established the reason for the
difference, which value should control a commercial decision, or whether
the publisher formally revised the table. The [BEA advance release](https://www.bea.gov/news/2026/gdp-advance-estimate-3rd-quarter-2026)
and [second release](https://www.bea.gov/news/2026/gdp-second-estimate-and-corporate-profits-3rd-quarter-2026)
show the dated vintage boundary and the full summary matrices.

## Reproduction and limits

The raw **numeric rows and all columns of the four selected source matrices**
were retained, with whitespace, abbreviated IDs, and table layout normalized.
Cells were not converted to curated prose. This does **not** measure searching
the publishers' websites, locating the tables without guidance, parsing PDF
layouts, or retrieving unpublished values. The decision rules and cutoffs are
hypothetical and not supplied by the publishers. Only two source families were
used; each yields two correlated cases.

Before generating either answer, we froze the [common packet](packet.md) and
[exact answer key](answer-key.json) at
[`ff379e7`](https://github.com/vassiliylakhonin/global-think-tank-analyst/commit/ff379e70e9764ca83bf9eb22db62c0e21b1ceb19).
Two fresh no-history agents loaded the very same pinned file, one four-case
batch per arm. Both used the same inherited model setting; exact build and
generation controls were not exposed. The GTTA arm was instructed additionally
to load only the pinned GTTA skill as method. Neither was given the key or
allowed to load other evidence or results. Responses were received once, then
scored without regeneration or grade changes. [Saved answers and scores](results.json)
retain the exact decision, cell values, and reason text as JSON.

```bash
cd evals/evidence-pilot/conflicting-tables
python3 score.py self-test
python3 score.py replay answer-key.json results.json
```

A receipt must match the complete multiset of expected table IDs, rows,
columns and numeric values. Missing, duplicate, wrong-column or extra cells
cannot receive receipt credit even if the decision is correct. The explanation
is retained for review; it is not part of the deterministic score.

**Recommendation:** no GTTA runtime change or release on this evidence. The
remaining practical question is whether the method improves a reviewer’s
judgment or time when starting from unprocessed source files or decision
drafts. Prefer an independent review of a real task with predetermined
criteria and active review time over another small table puzzle.
