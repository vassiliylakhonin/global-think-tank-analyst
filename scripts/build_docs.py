#!/usr/bin/env python3
"""Build or deploy the MkDocs site from a temporary, link-correct source tree."""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/vassiliylakhonin/global-think-tank-analyst"
ROOT_PAGES = {
    "README.md": "index.md",
    **{name: name for name in (
        "SKILL.md", "SKILL_RU.md", "PORTFOLIO.md", "CONTRIBUTING.md",
        "VALIDATION_PLAN.md", "STATUS.md", "CHANGELOG.md",
    )},
}
LINK = re.compile(r"(\]\()(?P<url><[^>]+>|[^\s)]+)")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")


def site_paths(root: Path) -> dict[PurePosixPath, PurePosixPath]:
    paths = {
        PurePosixPath(path.relative_to(root).as_posix()): PurePosixPath(path.relative_to(root / "docs").as_posix())
        for path in (root / "docs").rglob("*") if path.is_file()
    }
    paths.update({PurePosixPath(source): PurePosixPath(target) for source, target in ROOT_PAGES.items()})
    if len(set(paths.values())) != len(paths):
        raise ValueError("a repository page and a docs file map to the same site path")
    return paths


def rewrite_links(text: str, *, root: Path, source: PurePosixPath, target: PurePosixPath,
                  paths: dict[PurePosixPath, PurePosixPath]) -> str:
    def replace(match: re.Match[str]) -> str:
        url = match.group("url")
        bracketed = url.startswith("<")
        parts = urlsplit(url[1:-1] if bracketed else url)
        if parts.scheme or parts.netloc or not parts.path:
            return match.group(0)
        raw_path = unquote(parts.path)
        repo_path = PurePosixPath(posixpath.normpath(
            raw_path.lstrip("/") if raw_path.startswith("/") else str(source.parent / raw_path)
        ))
        site_target = paths.get(repo_path)
        if site_target is not None:
            rewritten = quote(posixpath.relpath(site_target, target.parent))
        else:
            repo_target = root / repo_path
            if not repo_target.exists() or repo_path.parts[:1] == ("..",):
                # Keep genuine broken links visible to the strict MkDocs gate.
                return match.group(0)
            kind = "tree" if repo_target.is_dir() else "blob"
            rewritten = f"{REPO}/{kind}/main/{quote(str(repo_path))}"
        if parts.query:
            rewritten += "?" + parts.query
        if parts.fragment:
            rewritten += "#" + parts.fragment
        return match.group(1) + (f"<{rewritten}>" if bracketed else rewritten)

    output = []
    opened = ""
    for line in text.splitlines(keepends=True):
        fence = FENCE.match(line)
        if fence:
            token, rest = fence.groups()
            if not opened:
                opened = token
            elif token.startswith(opened) and not rest.strip():
                opened = ""
            output.append(line)
        else:
            output.append(line if opened else LINK.sub(replace, line))
    return "".join(output)


def stage_site(root: Path, stage: Path) -> Path:
    paths = site_paths(root)
    for source, target in sorted(paths.items()):
        output = stage / "docs" / target
        output.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".md":
            text = (root / source).read_text(encoding="utf-8")
            output.write_text(rewrite_links(text, root=root, source=source, target=target, paths=paths),
                              encoding="utf-8")
        else:
            shutil.copyfile(root / source, output)
    config = stage / "mkdocs.yml"
    shutil.copyfile(root / "mkdocs.yml", config)
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", default=ROOT / "site", type=Path)
    parser.add_argument("--deploy", action="store_true", help="deploy to GitHub Pages (only used by the release job)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="gtta-docs-") as work:
        config = stage_site(ROOT, Path(work))
        command = ["mkdocs", "gh-deploy" if args.deploy else "build", "--strict", "-f", str(config)]
        if not args.deploy:
            command.extend(["--site-dir", str(args.site_dir.resolve())])
        return subprocess.run(command, cwd=ROOT, env={**os.environ, "NO_MKDOCS_2_WARNING": "1"}).returncode


if __name__ == "__main__":
    raise SystemExit(main())
