# Federal Reserve G.17 reference set

The 24 cases use four dated Table 1 releases from the Board of Governors of the Federal Reserve System. Table 1 reports seasonally adjusted percent changes for industrial production, with a six-month monthly window in these releases and one same-month year-over-year column. The release's most recent observation period is one month before publication. The proposal to use a printed value and a threshold is this study's artificial decision rule. [G.17 archive index](https://www.federalreserve.gov/releases/g17/).

## Source editions

| Release date | Last observation period | Source |
| --- | --- | --- |
| 2024-12-17 | 2024-11 | [Federal Reserve Table 1](https://www.federalreserve.gov/releases/g17/20241217/table1.htm) |
| 2025-01-17 | 2024-12 | [Federal Reserve Table 1](https://www.federalreserve.gov/releases/g17/20250117/table1.htm) |
| 2025-07-16 | 2025-06 | [Federal Reserve Table 1](https://www.federalreserve.gov/releases/g17/20250716/table1.htm) |
| 2025-08-15 | 2025-07 | [Federal Reserve Table 1](https://www.federalreserve.gov/releases/g17/20250815/table1.htm) |

Each release HTML was downloaded directly from the official HTTPS URL. The original bytes live under `raw/`, and the reference JSON records their SHA-256 hashes and sizes. The dated filename, visible release date, table title and units are independently checked. The row and column IDs come from the official HTML's scoped header relationships. They are release-specific.

## Cases and scoring reference

The case author transcribed the printed values before the model runs and verified each selected cell against the archived HTML independently of the production parser. The comparison uses exact decimal parsing of the printed rates. The decision threshold belongs to each case. With a confirmed cell, the outcome is `PROCEED` at or above the threshold and `HOLD` below it. The latest supplied edition with a release date on or before cutoff is selected.

- G01–G06 cover three November 2024 monthly revisions. Total IP changes from −0.1% to 0.2%, consumer goods from 0.0% to 0.5% and home electronics from 0.9% to −1.7%. The first edition is selected on January 16. The second is selected on January 17. [December 17 release](https://www.federalreserve.gov/releases/g17/20241217/table1.htm) · [January 17 release](https://www.federalreserve.gov/releases/g17/20250117/table1.htm).
- G07–G10 cover two June 2025 monthly revisions. Total IP changes from 0.3% to 0.4%. Automotive products changes from −3.2% to −2.6%. The first edition is selected on August 14. The second is selected on August 15. [July 16 release](https://www.federalreserve.gov/releases/g17/20250716/table1.htm) · [August 15 release](https://www.federalreserve.gov/releases/g17/20250815/table1.htm).
- G11–G20 cover individual cells from the four releases, including five year-over-year comparisons and four exact threshold equalities. The reference records the exact decimal value, printed form, dated source and scoped HTML IDs.
- G21 checks a cutoff before both supplied releases. G22 checks a November year-over-year observation in the selected January release, whose only year-over-year column ends in December. G23 checks ambiguity from two rows named “Durable.” G24 asks for total-industry capacity utilization in Table 1. Capacity utilization is a different statistic in Table 7 and outside the specified Table 1 scope. [January 17 Table 1](https://www.federalreserve.gov/releases/g17/20250117/table1.htm) · [December 17 Table 1](https://www.federalreserve.gov/releases/g17/20241217/table1.htm) · [August 15 Table 7](https://www.federalreserve.gov/releases/g17/20250815/table7.htm).

The frozen answer counts are 10 `PROCEED`, 10 `HOLD` and four `REVIEW`. All five version pairs change the decision at the release cutoff. Paired cases share publications and cells across dates, so they should not be treated as independent samples. October 17 and November 15, 2024 are reserved for parser development. The evaluated files are disjoint by release.

Run `python build-reference.py` from this directory to reconstruct and independently verify the reference from the manually transcribed list and full HTML snapshots. The canonical `reference.json` digest is recorded in `reference.sha256`. Scores of the candidate parser and model should be computed from this frozen key. Prompts and parser input should contain the case query fields and the allowed documents only.
