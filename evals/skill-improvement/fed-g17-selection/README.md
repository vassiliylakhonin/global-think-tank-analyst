# Selecting source cells for G.17 questions

This follow-up to the [24-case G.17 study](../fed-g17-transfer/README.md)
tests mapping natural-language monitoring questions to a row and column.
Code selects the newest supplied edition by the case cutoff and lists
published choices. Qwen receives the question and IDs for rows and columns.
The response can include a review choice. Values stay outside the response
schema. GTTA reads the selected cell and applies the same inclusive minimum
to every path. The cutoff and minimum are caller-supplied for each case.

The comparison covers direct matching with documented aliases and time cues,
model selection, and model selection verified against the independent rules.
The two held-out releases and reference answers were separate from the 12
development cases. The verifier checks that the archived prompts and report
reproduce from the frozen code, reference and model replies.

## Held-out results

| Path | Correct decisions | Correct decisive decisions with exact cells | Wrong decisive decisions | Unnecessary REVIEW |
| --- | ---: | ---: | ---: | ---: |
| Direct matching rules | 11/12 | 8/9 | 0 | 1 |
| Model selection | 7/12 | 2/9 | 5 | 0 |
| Model selection verified against the rules | 5/12 | 2/9 | 0 | 7 |

Nine cases support a threshold decision and three require review. All 12
model replies used allowed identifiers. The model often selected an existing
cell with the wrong period or row. The rules declined the paraphrase about
the group covering appliances, furniture, and carpeting. The verified path
blocked the five incorrect decisive outcomes and retained two correct ones.
This is a small experiment with a fixed model, two held-out G.17 releases
and a bounded English alias catalogue.

## Reproduce

From the repository root with GTTA installed:

```sh
python3 evals/skill-improvement/fed-g17-selection/verify.py
```

This verifies the HTML digests, rebuilds the prompts, and reproduces both
reports without a network or model connection. It runs in the repository
checks. Both paths use the same decision engine as the earlier G.17 study.

[Holdout source notes](frozen/gold/README.md) ·
[Holdout key](frozen/gold/reference.json) ·
[Holdout receipts](frozen/run/holdout/report.json) ·
[Development receipts](frozen/run/development/report.json) ·
[Runtime settings](frozen/run/metadata.json).
