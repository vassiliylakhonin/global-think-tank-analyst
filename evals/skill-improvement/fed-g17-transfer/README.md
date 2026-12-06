# Federal Reserve G.17 archive transfer

This research evaluation reuses GTTA's inclusive-minimum decision engine with a separate reader for Federal Reserve G.17 Table 1. The reader extracts one seasonally adjusted percent change using the archived HTML header associations. It checks the publication date, series, period and comparison window. Direct extraction is compared with Qwen2.5-1.5B extraction and with the same responses verified against the selected cell. [Federal Reserve archive](https://www.federalreserve.gov/releases/g17/).

The October and November 2024 editions were reserved for development. The 24 evaluation cases use two other release pairs covering December 2024–January 2025 and July–August 2025. The 20 decisive cases include five pairs with a different outcome at the revision date, and the four review cases cover unavailable or ambiguous evidence. The thresholds are experimental. The model receives the tables and extraction tasks with the reference key and threshold held aside.

| Path | Correct decisions | Decisive outcomes | Wrong decisive outcomes | Extra REVIEW | Decisive with exact evidence |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen extraction | 7/24 | 14 | 8 | 9 | 1 |
| Direct HTML lookup | 24/24 | 20 | 0 | 0 | 20 |
| Qwen extraction checked against the cell | 5/24 | 1 | 0 | 19 | 1 |

The extra-review denominator is 20. The model returned 24 valid structured objects. The cell check blocked all eight incorrect decisive outputs and accepted one decisive response. Model and hybrid paths share the same raw Qwen output. The single model, one table family and correlated revision pairs limit interpretation. This is a research evaluation of supplied HTML and exact series labels.

## Replay the experiment

From a clean checkout with GTTA installed, run:

```sh
python3 evals/skill-improvement/fed-g17-transfer/verify.py
```

The same command runs in CI. It restores the six archived HTML captures from
[frozen fixtures](frozen/), verifies their digests, regenerates the original prompts,
and reproduces all three paths from the recorded model replies.
[Reference and source notes](frozen/gold/README.md) ·
[Reference decisions](frozen/gold/reference.json) ·
[Run metadata](frozen/eval/metadata.json) ·
[Per-case results](frozen/eval/report.json).

To run the model again, decompress `frozen/eval/requests.jsonl.gz` and use the
[local llama.cpp runner](../public-documents/run-llama.py) with the settings in
the run metadata. This is a research evaluation of the G.17 format using the
existing GTTA decision API.
