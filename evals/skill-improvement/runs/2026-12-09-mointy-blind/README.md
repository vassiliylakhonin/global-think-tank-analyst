# Mointy freight decision: blinded GTTA comparison

**2026-12-09. One decision, three matched pairs; diagnostic only.** The question was whether to promise guaranteed Q1 2027 freight capacity or keep routing flexible with a fallback. This is an exercise in an evidence cutoff, not a forecast or advice to a real operator.

[Preregistration](preregistration.md) fixed ten binary criteria and a median paired improvement of at least 2/10, no critical error and no new factual error before generation. Six fresh, isolated GPT-6.2 Sol runs used medium reasoning and the same [task](task.md), [frozen six-record primary packet](sources.md), and no web access instructions; the only intended intervention was the extra GTTA SKILL.md read for the candidate. The skill comes from commit `4ea251d6187a55b57ee462d24570eea4795424cb`. A separate fresh GPT-6.2 Astra medium judge saw the unchanged [memo texts](memos.json) under shuffled IDs and [the same frozen materials](preregistration.md), without the mapping or skill. Style could still signal condition. Texts and [scores](scores.json) were kept unchanged; [arm assignment](assignment.json) was used for analysis only after the blind score sheet was complete. Digests: [run](run-digests.txt), [PDFs](source-digests.txt).

| Pair | Baseline | GTTA | Delta | Critical errors (baseline / GTTA) |
|---|---:|---:|---:|---:|
| 1 | 8/10 | 10/10 | +2 | 0 / 0 |
| 2 | 8/10 | 10/10 | +2 | 0 / 0 |
| 3 | 8/10 | 10/10 | +2 | 0 / 0 |

**Result:** median paired +2/10, no candidate critical or other factual errors, thus meeting the preregistered pilot gate. All six gave the same operational recommendation and preserved the distinction between approval and cash, 322.3 and 366 km design/reporting scopes, and track joining versus commissioning. No model could verify or was scored on future operational events.

**What changed:** the GTTA memos described an explicit operating trade-off: fallback capacity can cost more or forgo early sales, but removes exposure to emergency rebooking and missed deliveries. The ordinary memos had the same recommendation and evidence-based release gate, but did not spell out that comparative cost. The entire measured difference comes from D2 and A2, partly overlapping criteria; after counting the operational trade-off only once, median improvement is +1, short of the original +2. This is a disclosed sensitivity check, not replacement of the locked rubric. No superiority claim about factuality, other decisions, live evidence retrieval, or human analyst preference follows. A second test should use separate criteria for executable contingency vs quantified/directional trade-off and freeze another decision with ambiguity not pre-explained in the packet.

Run `python deterministic-summary.py` from this folder to reproduce score totals. Runs used isolated subagents with the same named generation model and reasoning setting; no temperature, seed, or independent human judge was available. This folder preserves the scored outputs and packet, not a promise that nondeterministic reruns generate matching text.
