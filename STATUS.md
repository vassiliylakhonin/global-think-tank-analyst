# Project status

Updated 2026-09-13. Maturity definitions are in
[`docs/maturity-framework.md`](docs/maturity-framework.md); gates for specific
claims are in [`docs/definition-of-done.md`](docs/definition-of-done.md).

## Maintenance update — 2026-09-30

Explicit per-claim verification serialization has been added to the EN/RU and
Codex runtime instructions. Ten separate development cases and an opt-in compact
candidate support a future controlled comparison. These are prepared instruments,
not new model results: the published holdout and its null result remain unchanged.
The Agenda seam tests now exercise both the minimum supported 1.9 release in CI
and the latest allowed 1.x release rather than rejecting it by version alone.
No maturity coordinate or usefulness claim is advanced.

## Current coordinates: R3 / M3 / U0

| Axis | Level | Evidence | Next level requires |
|---|---:|---|---|
| Release readiness | R3 | `1.8.0` is on PyPI (wheel uploaded 2026-09-13T16:25:21Z; sdist 2026-09-13T16:25:22Z) through an authenticated one-use workflow that repeated the full release gate. A clean Python 3.12 environment installed `global-think-tank-analyst[verification]==1.8.0` and confirmed GTTA 1.8.0, Agenda Intelligence 1.9.0, both installed schemas, and a complete review-bundle run. **Caveat, and it is the point of the R axis:** the upload workflow ran in a sibling repository because this one still cannot authenticate to PyPI. R3 is the highest defined release level | — |
| Method evidence | M3 | Four disclosed Markdown runs report 12/12 skill passes vs. 0/12 baseline. Declared-behavior runs on the original suite record 8/12 vs. 3/12 on Gemini and 3/12 vs. 0/12 on Claude. The preregistered broader-domain holdout passed structure 10/10 in both arms but declared behavior 0/10 in both; the null result and execution caveats are retained. | M3 is the highest defined method level; stronger quality/usefulness claims require different evidence and remain tracked under U |
| External usefulness | U0 | No external practitioner review record exists; `reviews/` contains scaffolding only | One real review reaches U1; two independent relevant reviews with recorded findings reach U2 |

## Release state

- Latest stable release: [`v1.8.0`](https://github.com/vassiliylakhonin/global-think-tank-analyst/releases/tag/v1.8.0), superseding `v1.8.0rc1`.
- Latest prerelease: [`v1.8.0rc1`](https://github.com/vassiliylakhonin/global-think-tank-analyst/releases/tag/v1.8.0rc1),
  now superseded by stable `v1.8.0`. Its tagged release workflow and the
  independent installed-wheel burn-in passed before promotion.
- Package version for the next release on `main`: `1.9.0`. It adds the
  strict-by-default `gtta.review-bundle@1.0` orchestration interface and its
  Agenda-independent integrity checker over the released Agenda Intelligence
  verification bridge.
- `v1.6.0rc1` is superseded: its release build failed before packaging because
  the workflow omitted the optional LangChain test dependency. `rc2` passed
  the corrected distribution-integrity gate; its PyPI job was intentionally
  skipped.
- **The PyPI blocker was narrower than recorded.** It was stated as "account
  recovery / two-factor access", and account access is indeed impaired:
  `pypi/support#12033` has been open since 2026-08-28. But an API token does
  not need a second factor to upload — a web login does, and a web login is
  what registering a Trusted Publisher requires. The sibling repository
  `agenda-intelligence-md` published six releases on a stored token over the
  same period, most recently `1.8.0` on 2026-08-28. This repository was blocked
  because it offered only the credential that needs the login.
- That token is account-scoped, not project-scoped: it was created at
  `2026-05-01T17:44:48Z`, five minutes before that project's first upload at
  `17:49:52Z`, and a project-scoped token cannot exist before its project does.
- **`1.6.0`, `1.7.0`, and `1.8.0` were published from that sibling repository**, through
  one-use dispatch-only bridge workflows that checked this repository out at
  the exact tag, refused unexpected project metadata, and repeated this
  repository's release gate before uploading. Each bridge was deleted after
  PyPI readback and clean-install verification. The `1.8.0` bridge run
  [`34768333961`](https://github.com/vassiliylakhonin/agenda-intelligence-md/actions/runs/34768333961)
  and cleanup are recorded in the sibling repository's decision workspace.
- **This repository still cannot publish itself.** Its own `publish-pypi.yml`
  accepts a stored token or Trusted Publishing and has neither: no secret is set
  here, and no publisher is registered. Its stable `v1.8.0` release workflow
  [`34767712577`](https://github.com/vassiliylakhonin/global-think-tank-analyst/actions/runs/34767712577)
  built, tested, checked, packaged, smoke-tested, and retained the
  distributions, then PyPI rejected the OIDC exchange with
  `invalid-publisher`. Making the next release self-sufficient needs either a
  registered Trusted Publisher (owner `vassiliylakhonin`, repository
  `global-think-tank-analyst`, workflow `publish-pypi.yml`, environment
  `pypi`) or this repository's own copy of a token.
- No prerelease is sent to PyPI automatically.

## Claims currently allowed

- GTTA is an experimental, testable strategic-risk reasoning framework.
- Its package, CLI, MCP adapter, method checker, and structured memo artifact
  have automated conformance tests.
- The repository has executed and published four controlled 12-case paired
  evaluations under Antigravity: two with Gemini 3.7 Flash (High) and two with
  Claude Opus 4.6 (Thinking). Their deterministic scorer found 12/12 contract
  passes with the skill and 0/12 for the baseline in every run. The fresh
  Claude replication stores 111 skill warnings versus 170 in the prior
  same-ruleset rescore, but cap saturation and sampling variation prevent a
  precise causal interpretation. This is author-operated structural evidence,
  not a factual-quality, decision-quality, or usefulness result.
- The first strict structured-artifact run passed 10/12 baseline samples and
  only 1/12 skill samples. This is evidence of a `1.0.0` output-contract defect,
  not evidence of analytical inferiority: GTTA's human-facing headings were
  not mapped to exact machine keys. A fresh protocol 1.1.0 replication passes
  12/12 in both arms. This confirms the adapter correction for one run but does
  not establish a skill advantage.
- The first preregistered declared-behavior run passed 8/12 skill samples versus
  3/12 baseline samples after both arms passed 12/12 structural checks. The
  observed `+41.7` percentage-point difference applies only to frozen counts
  over declared artifact fields in one Gemini run; it is not a factual,
  analytical-quality, causal, or usefulness result.
- The Claude Code / Opus 4.6 replication passed 3/12 skill samples versus 0/12
  baseline on declared behavior, while structural passes were 11/12 versus
  12/12. It repeats the direction across a second model family but not the
  magnitude, and the low absolute pass rate prevents a strong adoption claim.
- The preregistered 10-case broader-domain holdout passed strict structure in
  both arms but passed zero complete declared-behavior expectations in either
  arm. Missing `verify: true` declarations dominated. This does not reproduce
  the original suite's positive combined-pass difference and limits any claim
  of reliable cross-domain contract transfer.
- External practitioner usefulness and production reliability are unvalidated.

## Immediate development order

1. Keep `gtta.memo@1.x`, `gtta-method-contract@1.x`, and the new
   `gtta.review-bundle@1.x` orchestration contract stable and testable.
2. Keep the new per-sample truncation telemetry in every published rescore and
   avoid presenting capped warning totals as exact quality deltas.
3. Freeze the completed holdout and its null result; do not tune the skill or
   thresholds against these 10 cases.
4. Complete PyPI Trusted Publishing after account access is restored.
5. Accept practitioner review if access becomes available; do not manufacture a
   substitute metric while the project remains U0.
