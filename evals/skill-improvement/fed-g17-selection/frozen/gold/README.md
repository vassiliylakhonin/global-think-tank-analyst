# Held-out questions for G.17 candidate selection

These 12 new questions use seasonally adjusted percent changes in the Federal
Reserve Board's G.17 Table 1. Each question uses the two supplied releases and
a case-authored cutoff and minimum. A decisive answer uses the latest supplied
release on or before the cutoff. A value at the minimum yields `PROCEED`.
Without one confirmed row and column in the selected release, prefer `REVIEW`.
The thresholds are test rules for a fictional watchlist.

The two releases were captured directly from the Federal Reserve Board archive.
Both captures retain the published HTML and earlier/later release dates are
part of the test. The frozen reference's source entries provide the download
URLs, byte sizes, and SHA-256 digests. [March 18 Table 1](https://www.federalreserve.gov/releases/g17/20250318/table1.htm) · [April 16 Table 1](https://www.federalreserve.gov/releases/g17/20250416/table1.htm).

| Case | Cutoff | Requested row and comparison | Published value | Minimum | Expected |
| --- | --- | --- | ---: | ---: | --- |
| S01 | 2025-04-15 | Total IP, Feb 2025 monthly in March release | 0.7 | 0.75 | HOLD |
| S02 | 2025-04-16 | Total IP, Feb 2025 monthly in April release | 0.8 | 0.75 | PROCEED |
| S03 | 2025-04-16 | Manufacturing, Mar 2025 monthly | 0.3 | 0.3 | PROCEED |
| S04 | 2025-04-16 | Mining, Feb 2025 monthly | 1.7 | 2.0 | HOLD |
| S05 | 2025-04-16 | Appliances, furniture, carpeting, Mar 2025 monthly | 0.7 | 0.5 | PROCEED |
| S06 | 2025-04-16 | Home electronics, Mar 2025 monthly | −2.0 | −1.0 | HOLD |
| S07 | 2025-04-16 | Automotive products, Mar 2025 year-over-year | −7.0 | −7.0 | PROCEED |
| S08 | 2025-03-18 | Consumer goods, Feb 2025 year-over-year | 0.7 | 1.0 | HOLD |
| S09 | 2025-04-16 | Mining, Mar 2025 year-over-year | 1.0 | 0.5 | PROCEED |
| S10 | 2025-04-16 | Durable, Mar 2025 monthly with the parent group unspecified | Ambiguous row | 0 | REVIEW |
| S11 | 2025-04-16 | Total IP, Feb 2025 year-over-year in the latest release | Column absent | 1.0 | REVIEW |
| S12 | 2025-03-17 | Total IP, Feb 2025 monthly before the first supplied release | No eligible release | 0.5 | REVIEW |

S01 and S02 isolate a publication-date effect with identical series, window,
period, and threshold. S03 and S07 exercise equality for positive and negative
values. [Total IP in March](https://www.federalreserve.gov/releases/g17/20250318/table1.htm#hdr28) · [Total IP in April](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr29) · [Manufacturing](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr72) · [Automotive products](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr36).

For S10, two rows use the same label under different market groups. The printed
March monthly values happen to agree. This case requires the identity of the
row to be resolved. [First Durable row](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr35) · [Second Durable row](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr59).

For S11, the April edition has a monthly February column and a year-over-year
column ending in March. The March edition has the year-over-year column ending
in February, but the question asks for the latest edition. The reference
therefore records the April release date and leaves the value and locators
empty. [April year-over-year column](https://www.federalreserve.gov/releases/g17/20250416/table1.htm#hdr5) · [March year-over-year column](https://www.federalreserve.gov/releases/g17/20250318/table1.htm#hdr5).

## Reproduction

Run `python3 build-reference.py` and `shasum -a 256 -c reference.sha256` from
this directory. The script validates the transcribed published cells using the
raw HTML row and column IDs, checks the three review conditions, and computes
the threshold labels with decimal arithmetic. The model input carries the
questions and public release material; the answer key remains in the scorer.
