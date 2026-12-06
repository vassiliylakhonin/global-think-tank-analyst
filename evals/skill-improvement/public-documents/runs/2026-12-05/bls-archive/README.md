# Decisions from archived BLS HTML releases

The trial used 12 additional cases from four archived BLS releases. The parser read the full captured HTML bodies and selected exact cells for the caller's requested series, period and comparison. The local Qwen model received all rows and columns of the same relevant tables and their publication date headers. Its evidence mode was `user-provided sources`. Thresholds were set for the experiment and kept outside the model prompts.

## Source documents and reference key

The reference values and expected decisions were checked against the official releases before model generation. The preparation step records hashes of the case definitions, key, prompt file and manifest. The manifest records the exact size and hash of each original BLS HTML body preserved by Internet Archive's identity replay. The archived bytes and saved responses can be replayed offline. [Capture manifest](captures.json) · [Cases](cases.json) · [Reference key](key.json) · [Pre-generation commitment](commitment.json).

| Cases | Reference behavior |
| --- | --- |
| B01–B04 | June 2024 monthly all-items CPI-U −0.1%, annual all-items 3.0%, monthly gasoline −3.8%, and a food-away-from-home value marked as not seasonally adjusted. The last case requests a seasonally adjusted rate and requires `REVIEW`. [June 2024 CPI, Table A](https://www.bls.gov/news.release/archives/cpi_07112024.htm#cpi_pressa) |
| B05–B08 | November all-items and October energy rates are missing. December all-items is 0.3%. The table reports 0.3% for November used cars and trucks. [December 2025 CPI, Table A](https://www.bls.gov/news.release/archives/cpi_01132026.htm#cpi_pressa) |
| B09–B12 | The two Q3 2024 release editions change nonfarm unit labor costs from 1.9% to 0.8% and nondurable manufacturing productivity from −0.3% to −0.6%. Both editorial decisions change on the revised release date. [November 7 preliminary release](https://www.bls.gov/news.release/archives/prod2_11072024.htm) · [December 10 revised release](https://www.bls.gov/news.release/archives/prod2_12102024.htm) |

## Results

| Path | Correct decision | Correct decision and source | Wrong `PROCEED` or `HOLD` | Extra `REVIEW` |
| --- | ---: | ---: | ---: | ---: |
| BLS parser and decision code, saved HTML | 12/12 | 12/12 | 0 | 0 |
| Qwen extraction and the same decision code | 4/12 | 2/12 | 2 | 6 |
| Same Qwen responses with `%` accepted as `percent` | 4/12 | 3/12 | 6 | 2 |

The parser supplied the correct locator and printed cell on **12/12** cases. It returned the expected three review reasons, preserving the exact source basis on each. CPI receipts identify the row anchor and the column header ID. Productivity receipts identify the heading, sector, comparison window and metric.

Qwen's extraction used the requested schema in all 12 cases. The comparison checks the returned edition, unit and period before using its value. The percent-alias row is a replay of the same responses with the two equivalent unit spellings treated alike. It exposes errors that the stricter input check had routed to review. For example, the model returned the annual gasoline rate for a monthly question and supplied a number for the missing November all-items observation. It also returned a negative figure for the revised nonfarm labor-cost observation, which yielded the expected code even though the extracted value was wrong. [Model prompts](requests.jsonl) · [Model replies](responses.jsonl) · [Receipts and scores](report.json).

Direct BLS retrieval was attempted separately. An HTTPS request to the official host returned HTTP 403 from the test environment. The installed CLI returned `REVIEW` with `bls_retrieval_failed` on the live request. The 12-case comparison measures parsing and decision correctness using original saved HTML. Successful direct retrieval was unavailable in this environment. [Live request](live-request.json) · [Live receipt](live-response.json).

The trial covers these two table formats on a small author-scored set. The candidate edition list and exact series label are caller inputs. The parser does not discover editions or generalize the result to arbitrary PDF or HTML. BLS provides values, footnotes and publication dates. The inclusive threshold is a test rule.

## Reproduce

Run from the repository root with GTTA installed. The offline check verifies the bundled snapshots against [captures.json](captures.json) and runs all 12 cases through the CLI. GitHub Actions includes this check in the repository validation step. It reports the informational live HTTPS result separately in the job summary.

```sh
python scripts/check_bls_archive.py
python scripts/check_bls_archive.py --live
```

To replay the archived Qwen comparison, unpack the original HTML files into a temporary directory:

```sh
suite=evals/skill-improvement/public-documents
run="$suite/runs/2026-12-05/bls-archive"
snapshots="$(mktemp -d)"
for compressed in "$run"/snapshots/*.gz; do
  gzip -dc "$compressed" > "$snapshots/$(basename "$compressed" .gz)"
done
python3 "$suite/bls-archive-eval.py" score "$run" "$snapshots"
gtta decision-check "$run/live-request.json" --bls-html-dir "$snapshots"
```

To regenerate model prompts, copy the run directory to scratch and use `bls-archive-eval.py prepare RUN SNAPSHOTS`. Submit the generated requests with `run-llama.py` using the settings in [metadata.json](metadata.json). The scoring step rechecks the recorded capture hashes and the committed prompt and key before reading a response file.
