from __future__ import annotations

import importlib.util
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def load_script(filename):
    spec = importlib.util.spec_from_file_location(filename, ROOT / "scripts" / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_landing_routes_to_site_docs_or_to_the_repository(tmp_path):
    build = load_script("build_docs.py")
    config = build.stage_site(ROOT, tmp_path)
    assert config == tmp_path / "mkdocs.yml"
    landing = (tmp_path / "docs/index.md").read_text(encoding="utf-8")
    assert "(analysis-contract.md)" in landing
    assert "(#start-with-the-skill)" in landing
    assert "(https://pypi.org/project/global-think-tank-analyst/)" in landing
    assert "(https://pypi.org/project/global-think-tank-analyst/1.11.0/)" in landing
    assert f"({build.REPO}/blob/main/examples/live-source-backed-memo.md)" in landing
    assert f"({build.REPO}/blob/main/examples/cookbooks/checked-capacity/README.md)" in landing
    assert f"({build.REPO}/tree/main/docs/integrations)" in landing
    nested = (tmp_path / "docs/integrations/agenda-intelligence-md.md").read_text(encoding="utf-8")
    assert "(../SKILL.md)" in nested
    assert f"({build.REPO}/blob/main/examples/evidence-packet-handoff.json)" in nested


def test_link_rewriting_preserves_fragments_external_links_and_fenced_examples():
    build = load_script("build_docs.py")
    text = (
        '[section](../SKILL.md#scope "Keep title")\n'
        "[example](../examples/live-source-backed-memo.md#scope)\n"
        "[external](https://example.com/#scope)\n"
        "[missing](../absent.md)\n"
        "```markdown\n[example](../examples/live-source-backed-memo.md)\n```\n"
    )
    updated = build.rewrite_links(
        text, root=ROOT, source=PurePosixPath("docs/analysis-contract.md"),
        target=PurePosixPath("analysis-contract.md"), paths=build.site_paths(ROOT),
    )
    assert '[section](SKILL.md#scope "Keep title")' in updated
    assert f"[example]({build.REPO}/blob/main/examples/live-source-backed-memo.md#scope)" in updated
    assert "[external](https://example.com/#scope)" in updated
    assert "[missing](../absent.md)" in updated
    assert "```markdown\n[example](../examples/live-source-backed-memo.md)" in updated


def test_link_check_counts_only_actual_successes(monkeypatch, capsys):
    checker = load_script("check_markdown_links.py")
    monkeypatch.setattr(checker, "tracked_markdown_files", lambda: [ROOT / "README.md"])
    statuses = {
        "https://github.com/vassiliylakhonin/agenda-intelligence-md": (200, None),
        "https://github.com/vassiliylakhonin/vizier": (403, None),
        "https://github.com/vassiliylakhonin/global-think-tank-analyst/issues": (None, "timed out"),
    }
    assert checker.own_site_target(next(iter(statuses))) is not None
    monkeypatch.delenv("SKIP_SITE_LINK_CHECK", raising=False)
    monkeypatch.setattr(checker, "own_site_target", lambda target: target if target in statuses else None)
    monkeypatch.setattr(checker, "site_link_status", statuses.__getitem__)
    assert checker.main() == 0
    output = capsys.readouterr().out
    assert "1 verified, 2 not verified" in output
    assert "HTTP 403" in output and "timed out" in output
    statuses["https://github.com/vassiliylakhonin/vizier"] = (410, None)
    assert checker.main() == 1
