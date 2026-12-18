"""Integration contract against the real optional Agenda Intelligence package."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from importlib.metadata import requires
from pathlib import Path

import pytest
from packaging.requirements import Requirement

from gtta.artifact import check_memo_artifact
from gtta.review import (
    REVIEW_BUNDLE_VERSION,
    build_review_bundle,
    check_review_bundle,
)
from gtta.verification import load_source_catalog, verify_memo_artifact


ROOT = Path(__file__).resolve().parents[1]
COOKBOOK = ROOT / "examples" / "cookbooks" / "secondary-sanctions"


def test_verification_extra_admits_supported_agenda_and_excludes_regression():
    requirements = map(Requirement, requires("global-think-tank-analyst") or [])
    agenda = next(requirement for requirement in requirements if requirement.name == "agenda-intelligence-md")

    assert all(version in agenda.specifier for version in ("1.9.0", "1.24.0", "1.26.0"))
    assert "1.25.0" not in agenda.specifier


def test_supported_agenda_checks_the_canonical_cookbook():
    agenda_intelligence = pytest.importorskip("agenda_intelligence")
    # CI covers pinned versions at both ends of the supported range.
    assert agenda_intelligence.__version__.split(".")[0] == "1"
    artifact_report = check_memo_artifact(
        (COOKBOOK / "memo.json").read_text(encoding="utf-8")
    )
    assert artifact_report.artifact is not None, artifact_report.findings
    catalog = load_source_catalog(
        (COOKBOOK / "memo.sources.json").read_text(encoding="utf-8")
    )

    report = verify_memo_artifact(
        artifact_report.artifact,
        source_catalog=catalog,
        base_dir=COOKBOOK,
        strict=True,
    )

    assert report.passed is True
    assert report.packet_status == "packet_complete"
    assert report.agenda_result["response"]["factuality_status"] == "not_assessed"


def test_portable_verification_benchmark_passes(tmp_path: Path):
    pytest.importorskip("agenda_intelligence")
    summary_path = tmp_path / "summary.json"
    sarif_path = tmp_path / "benchmark.sarif"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_verification_benchmark.py",
            "--out",
            str(summary_path),
            "--sarif",
            str(sarif_path),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["passed"] is True
    assert summary["case_count"] == 6
    assert summary["golden_case_count"] == 2
    assert summary["negative_control_count"] == 4
    assert summary["source_inputs_unchanged"] is True
    sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["results"] == []
    assert sarif["runs"][0]["properties"]["expectedNegativeFindingsRecordedInSummary"] is True


def test_supported_agenda_builds_the_complete_review_bundle(tmp_path: Path):
    agenda_intelligence = pytest.importorskip("agenda_intelligence")
    # CI covers pinned versions at both ends of the supported range.
    assert agenda_intelligence.__version__.split(".")[0] == "1"

    result = build_review_bundle(
        COOKBOOK / "memo.json",
        output_dir=tmp_path / "review-bundle",
    )

    assert result.report.passed is True
    assert result.manifest["interface"] == REVIEW_BUNDLE_VERSION
    assert result.manifest["packet_status"] == "packet_complete"
    assert (result.output_dir / "review.html").is_file()
    assert (result.output_dir / "verification.sarif").is_file()
    assert (result.output_dir / "repair.md").read_text(encoding="utf-8").startswith(
        "# GTTA Memo Repair Status: Complete"
    )
    assert check_review_bundle(result.output_dir).passed is True


def test_cli_verify_refuses_missing_cataloged_source_file(tmp_path: Path):
    """A citation in a catalog is not evidence if the local document is absent."""
    pytest.importorskip("agenda_intelligence")
    from typer.testing import CliRunner

    from gtta.cli import app

    work = tmp_path / "memo"
    shutil.copytree(COOKBOOK, work)
    catalog = load_source_catalog((work / "memo.sources.json").read_text(encoding="utf-8"))
    source = next(record for record in catalog.sources if record.source_id == "shipping-record")
    (work / source.path).unlink()
    output = tmp_path / "verification.json"

    result = CliRunner().invoke(
        app, ["verify", str(work / "memo.json"), "--strict", "--format", "json", "--out", str(output)]
    )

    assert result.exit_code == 2, result.output
    assert "Cannot load source 'shipping-record'" in result.output
    assert not output.exists()
