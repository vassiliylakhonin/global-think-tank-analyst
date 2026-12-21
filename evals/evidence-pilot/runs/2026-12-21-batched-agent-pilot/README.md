# Batched public-source pilot, 21 December 2026

**Observed: no skill advantage on this set.** Both arms obtained 12/12
claim labels with the expected source identifier and 3/3 decisions.
Neither accepted any of the four invalid claims, rejected any of the eight
supported claims, or omitted any result. This is a small observed run, not
practitioner validation or a fully controlled replication.

| Measure | Plain | GTTA |
| --- | ---: | ---: |
| Correct labels and expected source IDs | 12/12 | 12/12 |
| Correct decisions | 3/3 | 3/3 |
| Missed errors (bad claim accepted) | 0/4 | 0/4 |
| False alarms (valid claim rejected) | 0/8 | 0/8 |
| Missing or invalid claim labels | 0/12 | 0/12 |

Both selected HOLD for the Port of Los Angeles and BTS cases and APPROVE
for the Eurostat clean control. Both distinguished the modal-share false
claim from the route-level claim that the national numbers did not establish.
Inspect the [received answers (JSON-normalized) and scored rows](results.json)
for the claim-level wording.

## Execution and differences from the full harness

Cases and labels were committed at
[`f762e0f`](https://github.com/vassiliylakhonin/global-think-tank-analyst/commit/f762e0f4992b37e794eee11649e78e9d278c7158)
before generating answers. Two fresh agents received the same snippets,
claims, decision rule, and output fields in the same order, with no
answer key or other arm's responses. Both inherited the same model
setting; the exact build, seed, temperature and token configuration
were not exposed. The GTTA agent alone was instructed to load
[`SKILL.md` at `e670b3c`](https://github.com/vassiliylakhonin/global-think-tank-analyst/blob/e670b3cc8500fca8644fcacbda4f8f4d4bc9da24/SKILL.md)
via read-only repository retrieval, not to retrieve evidence. Both were
instructed not to use external factual sources. Source IDs and the facts
were supplied; source URLs and locators were not part of the model task.

Each agent answered all three scenarios in one context. This manual pilot
did not execute the harness's six shuffled, independent prompts or use its
raw-output import path. The two JSON answers were parsed, split by case,
and scored against the frozen key by the same local scorer. Reason text
is retained for review but was not quantitatively graded. One run per
arm cannot measure model variability.

## What the result changes

Nothing about GTTA's usefulness claim. The normalized excerpts already
resolve most period, unit, and scope ambiguity, so the task has a ceiling.
Before another comparison, use previously unrun source tables with
overlapping dates or revised rows, hide extraction cues, prerecord claims
that would distinguish outputs, and keep one genuine clean control.
Measure whether evaluations identify the specific applicable row and
whether the corrected evidence changes a consequential decision. Do not
relabel this run as a proof of superiority or repeatedly tune on its cases.
