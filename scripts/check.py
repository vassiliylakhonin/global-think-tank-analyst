#!/usr/bin/env python3
"""Run every supported repository check through one interface."""

import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    ("skill package", ("scripts/validate_skill_package.py",)),
    ("runtime skill resources", ("scripts/validate_runtime_resources.py",)),
    ("repository JSON", ("scripts/validate_json.py",)),
    ("Russian method parity", ("scripts/validate_language_parity.py",)),
    ("signal archive", ("scripts/validate_signals.py",)),
    ("signal pipeline tests", ("scripts/test_signal_pipeline.py",)),
    ("evidence-packet handoff", ("scripts/validate_evidence_packet_handoff.py",)),
    ("example evidence discipline", ("scripts/validate_examples.py",)),
    ("Codex variant sync", ("scripts/validate_codex_sync.py",)),
    (
        "skill-improvement cases",
        (
            "evals/skill-improvement/tools/validate_cases.py",
            "evals/skill-improvement/cases/global-think-tank-analyst.jsonl",
            "evals/skill-improvement/cases/structured-decision.jsonl",
        ),
    ),
    ("structured decision fixtures", ("evals/skill-improvement/structured-decision/cases.py", "validate")),
    ("public-document evaluation fixtures", ("evals/skill-improvement/public-documents/run.py", "validate")),
    ("BLS archived HTML replay", ("scripts/check_bls_archive.py",)),
    ("Federal Reserve G.17 study replay", ("evals/skill-improvement/fed-g17-transfer/verify.py",)),
    ("Federal Reserve G.17 cell selection replay", ("evals/skill-improvement/fed-g17-selection/verify.py",)),
    ("verification development cases", ("scripts/agent_eval.py", "validate", "--cases", "evals/skill-improvement/verification-development/cases.jsonl")),
    ("ACH development cases", ("scripts/agent_eval.py", "validate", "--cases", "evals/skill-improvement/ach-development/cases.jsonl")),
    ("mode development cases", ("scripts/agent_eval.py", "validate", "--cases", "evals/skill-improvement/mode-development/cases.jsonl")),
    ("paired agent-eval cases", ("scripts/agent_eval.py", "validate")),
    ("Markdown links", ("scripts/check_markdown_links.py",)),
)


def main():
    checks = CHECKS
    if os.environ.get("GITHUB_ACTIONS") == "true":
        checks = (*checks, ("BLS live HTTPS probe (informational)", ("scripts/check_bls_archive.py", "--live")))
    for label, arguments in checks:
        print(f"\n== {label} ==", flush=True)
        result = subprocess.run((sys.executable, *arguments), cwd=ROOT)
        if result.returncode:
            print(f"\nFAILED: {label}", file=sys.stderr)
            return result.returncode

    print(f"\nPASS: {len(checks)} repository checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
