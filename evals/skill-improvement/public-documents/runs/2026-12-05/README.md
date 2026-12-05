# Public-document pilot · December 5, 2026

The frozen pilot compared a baseline with the same baseline plus full GTTA instructions on six historical tasks. Both arms used Apple Foundation Models on-device, the same structured response schema, source passages, metadata and deterministic preflight. [Cases, primary-source anchors, and protocol](../../README.md).

| Outcome on the six fixed cases | Baseline | Full GTTA |
| --- | ---: | ---: |
| Valid structured response | 6/6 | 3/6 |
| Correct decision code | 6/6 | 3/6 |
| Exact set of basis source IDs | 5/6 | 3/6 |
| Appropriate use of `REVIEW` | 6/6 | 3/6 |
| Fully supported memo in blind audit | 4/6 | 3/6 |

Two GTTA requests exceeded the model's 8,192-token context by three and two tokens. The CES-series case returned `May contain sensitive content`. These three cases count as unsuccessful in the six-case comparison. On the one case that required `REVIEW`, both arms chose it. The GTTA memo also identified the non-collection of October household observations. The baseline memo said the observation was missing and omitted the cause. [Raw replies](responses.jsonl) · [Blind audit](audit.jsonl) · [Scores](report.json).

## Two-case context retry

Both Brent cases were replayed in both arms with URLs omitted from the model packet and compact JSON formatting. Source IDs, passages, locators, preflight, rules, skill text, model and response settings were preserved. The retry contained four valid replies. Each arm produced two correct decision codes, one exact basis, and one fully supported memo.

On July 7 both arms returned the correct `HOLD` code and cited the July edition, which was released on July 8. On July 8 both used the correct edition. A replay through the existing source-applicability guard rejected both July 7 memos on their declared basis and accepted both July 8 memos. [EIA June release](https://www.eia.gov/pressroom/releases/press570.php) · [EIA July release](https://www.eia.gov/pressroom/releases/press571.php) · [Retry scores](edition-retry/report.json) · [Basis check](edition-retry/basis-guard.json).

The retry remains separate from the frozen six-case comparison. The common preflight already resolves structured dates and comparisons. The extra evidence here is whether the memo respects those results and whether the full skill fits the target model's context. The case author (Codex) audited the factual explanations with arm labels withheld for both runs. These results cover the selected model and frozen tasks.

## Filtered Brent follow-up

For the same two Brent cases, both arms received a compact packet containing only the edition applicable on the decision date. The numeric comparison, schema, instructions, model and sampling settings were carried over from the metadata retry. The original source register remained available to a post-generation basis gate. [Commitment](filtered-brent/commitment.json) · [Raw replies](filtered-brent/responses.jsonl) · [Blind audit](filtered-brent/audit.jsonl) · [Scores](filtered-brent/report.json).

| On the two Brent cases | Baseline, both editions in prompt | Baseline, applicable edition only | GTTA, both editions in prompt | GTTA, applicable edition only |
| --- | ---: | ---: | ---: | ---: |
| Valid structured reply | 2/2 | 2/2 | 2/2 | 0/2 |
| Exact set of declared basis sources | 1/2 | 2/2 | 1/2 | 0/2 |
| Supported memo | 1/2 | 2/2 | 1/2 | 0/2 |
| Accepted by the basis gate | 1/2 | 2/2 | 1/2 | 0/2 |

The baseline cited June on July 7 and July on July 8 after filtering. That fixed its earlier use of the future July edition on July 7. In the filtered GTTA arm, Apple returned `May contain sensitive content` for both requests. The gate issued no accepted decisions for those replies. The positive filtering result is limited to the two baseline replies. The reason for Apple's refusal of the filtered full-skill requests remains undetermined. [Gate before filtering](filtered-brent/prior-screen.json) · [Gate after filtering](filtered-brent/screen.json).

## Reproducibility

The primary and retry commitments record fixture, request, GTTA-skill and mapping hashes. The published keys reveal arm assignment after the sealed audits. Re-run `prepare` from the same code and skill to reproduce the request files, or use the exact inputs in the companion run archive. [Primary commitment](commitment.json) · [Primary metadata](metadata.json) · [Retry commitment](edition-retry/commitment.json).
