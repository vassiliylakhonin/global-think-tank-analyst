#!/usr/bin/env python3
"""Generate a weekly Policy Risk Signal draft from public RSS/Atom sources.

The script is designed for GitHub Actions. It fetches public source snippets,
asks an LLM to choose one decision-relevant signal, writes a dated markdown file,
and updates the signal archive/README index. It opens a PR via workflow rather
than publishing directly to main.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCES_PATH = ROOT / ".github" / "policy-risk-signal" / "sources.json"
SIGNALS_DIR = ROOT / "signals"
ARCHIVE_PATH = SIGNALS_DIR / "README.md"
LATEST_PATH = SIGNALS_DIR / "latest.md"
INDEX_JSON_PATH = SIGNALS_DIR / "index.json"
FEED_JSON_PATH = SIGNALS_DIR / "feed.json"
REPO_URL = "https://github.com/vassiliylakhonin/global-think-tank-analyst"

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

SYSTEM_PROMPT = """You generate one weekly Policy Risk Signal for a public GitHub repository.

The repository is Global Think Tank Analyst — a strategic-risk analysis skill for AI agents, not a news feed and not an intelligence product. Each signal is a public example of the skill style.

Audience: analysts, founders, operators, compliance/risk teams, policy-curious builders, and AI-agent builders evaluating a strategic-risk skill layer.

Hard rules:
- Use only the provided source snippets and URLs. Do not introduce sources that are not in the snippets.
- Do not invent facts, numbers, policy changes, citations, URLs, dates, sanctions details, legal conclusions, or causal claims.
- Evidence mode is `live-source-backed` (snippets were retrieved). State this in the header block.
- Distinguish facts (from snippets) from assessments (your reasoned judgment) from unknowns. Never blur these.
- If evidence is thin, say so and lower confidence; do not over-state.
- Pick one signal that can support a short decision-relevant analysis.
- Write concise markdown only, no code fences.
- Keep it sober, useful, and non-sensational.
- This is decision-support content, not legal, compliance, sanctions, or investment advice.
"""

USER_TEMPLATE = """Date: {date}

Repository: Global Think Tank Analyst — strategic-risk analysis skill for AI agents.

Task: Create one short weekly Policy Risk Signal from the source snippets below. Output must match the format below exactly, including the header block and disclaimer.

Required markdown format:
# Policy Risk Signal — {date}

<!-- title: short title under 80 chars -->

```text
Date: {date}
Domain: [sanctions / trade / regulatory / geopolitical / strategic]
Region: [country / corridor / market]
Evidence mode: live-source-backed
Confidence: Low / Moderate / High
```

> Public example of the Global Think Tank Analyst skill style. Not official intelligence. Not legal, compliance, sanctions, or investment advice.

## Signal
One short paragraph (3–5 sentences) explaining what public signal is visible from the provided sources.

## Why it matters
2–3 bullets focused on decision relevance.

## Decision question
One concrete question this should trigger for a company, investor, NGO, analyst, or policy team.

## Quick assessment
- **Fact (from sources):** one source-backed fact from snippets.
- **Assessment:** one bounded analytical judgment.
- **Assumption:** one working premise made explicit.
- **Unknown:** one material unknown.
- **Main risk:** one practical risk.

## What to watch
- 3 concrete, observable indicators (not "monitor closely").

## What would change the judgment
- 1–2 specific developments that would force a re-write of this signal.

## Sources
- [Source title](URL) — source name

## Example expansion prompt
A short prompt that asks Global Think Tank Analyst to expand the signal into a standard memo.

Source snippets:
{snippets}
"""


def strip_text(value: str) -> str:
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    return value


def fetch_url(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "policy-risk-signal-bot/1.0 (+https://github.com/vassiliylakhonin/global-think-tank-analyst)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def parse_feed(raw: bytes, base_url: str, limit: int = 5) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []

    items: list[dict[str, str]] = []

    # RSS
    for item in root.findall(".//item")[:limit]:
        title = strip_text(item.findtext("title") or "")
        link = strip_text(item.findtext("link") or "")
        description = strip_text(item.findtext("description") or item.findtext("summary") or "")
        date = strip_text(item.findtext("pubDate") or item.findtext("date") or "")
        if title and link:
            items.append({"title": title, "url": link, "summary": description[:500], "date": date})

    # Atom fallback
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall(".//atom:entry", ns)[:limit]:
        title = strip_text(entry.findtext("atom:title", default="", namespaces=ns))
        link = ""
        for link_el in entry.findall("atom:link", ns):
            href = link_el.attrib.get("href")
            if href:
                link = urllib.parse.urljoin(base_url, href)
                break
        summary = strip_text(entry.findtext("atom:summary", default="", namespaces=ns) or entry.findtext("atom:content", default="", namespaces=ns))
        date = strip_text(entry.findtext("atom:updated", default="", namespaces=ns) or entry.findtext("atom:published", default="", namespaces=ns))
        if title and link:
            items.append({"title": title, "url": link, "summary": summary[:500], "date": date})

    return items[:limit]


def collect_snippets(limit_per_source: int = 4) -> tuple[str, list[str]]:
    """Collect snippets from enabled sources.

    Returns ``(snippets, failures)``: ``snippets`` contains only blocks built
    from retrieved feed items, and ``failures`` lists the enabled sources that
    produced nothing. Failures are deliberately kept out of the prompt: the
    model is instructed to label its output ``live-source-backed``, so an error
    list must never stand in for retrieved snippets.
    """
    config = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    sources = [source for source in config.get("sources", []) if source.get("enabled", True)]
    blocks: list[str] = []
    failures: list[str] = []
    for source in sources:
        name = source["name"]
        url = source["url"]
        try:
            raw = fetch_url(url)
            items = parse_feed(raw, url, limit=limit_per_source)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            failures.append(f"{name}: fetch failed ({exc})")
            continue
        if not items:
            failures.append(f"{name}: no parseable feed items")
            continue
        lines = [f"SOURCE: {name}", f"FOCUS: {source.get('focus', '')}", f"FEED: {url}"]
        for item in items:
            lines.append(f"- TITLE: {item['title']}\n  URL: {item['url']}\n  DATE: {item.get('date', '')}\n  SUMMARY: {item.get('summary', '')}")
        blocks.append("\n".join(lines))
    return "\n\n---\n\n".join(blocks), failures


def openai_generate(prompt: str, model: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is required for full automatic signal generation")
    payload: dict[str, Any] = {
        "model": model,
        "input": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_output_tokens": 1400,
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"OpenAI API error {exc.code}: {body[:1000]}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SystemExit(f"OpenAI API request failed: {exc}") from exc

    chunks: list[str] = []
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"}:
                chunks.append(content.get("text", ""))
    text = "\n".join(chunks).strip()
    if not text:
        raise SystemExit("OpenAI response did not contain output text")
    return text


TITLE_LIMIT = 140
TITLE_RE = re.compile(r"<!--\s*title:\s*(.+?)\s*-->")


def signal_title(markdown: str, source: str = "generated signal") -> str:
    """Read the index title from the `<!-- title: ... -->` marker.

    scripts/validate_signals.py requires the title recorded in index.json and
    feed.json to appear verbatim in the signal markdown, so the title is never
    reconstructed from prose: a normalized or truncated paragraph would not
    match its own source file and would fail CI after the PR was opened.
    """
    meta = TITLE_RE.search(markdown)
    if not meta:
        raise SystemExit(
            f"{source}: missing the `<!-- title: ... -->` marker; "
            "signals/index.json and signals/feed.json are built from it"
        )
    title = meta.group(1).strip()
    if len(title) > TITLE_LIMIT:
        raise SystemExit(
            f"{source}: title marker exceeds {TITLE_LIMIT} characters; shorten it"
        )
    if title not in markdown:
        raise SystemExit(f"{source}: title must appear verbatim in the signal markdown")
    return title


SLUG_LIMIT = 60


def topic_slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:SLUG_LIMIT].rstrip("-")


def signal_path(out_dir: Path, date: str, title: str) -> Path:
    """Pick a filename for `date` that does not overwrite an existing signal.

    signals/README.md documents `YYYY-MM-DD-<topic>.md` for days carrying more
    than one signal. Without this, a second run on the same date silently
    replaced the first file and left a duplicate date in the indexes.
    """
    plain = out_dir / f"{date}.md"
    if not plain.exists() and not any(out_dir.glob(f"{date}-*.md")):
        return plain
    slug = topic_slug(title) or "signal"
    candidate = out_dir / f"{date}-{slug}.md"
    suffix = 2
    while candidate.exists():
        candidate = out_dir / f"{date}-{slug}-{suffix}.md"
        suffix += 1
    return candidate


ARCHIVE_HEADER = """# Policy Risk Signals

Public **examples** of the Global Think Tank Analyst skill style. Each signal shows how the skill turns one public event into a bounded, decision-aware note.

## What this archive is

- a public set of example outputs;
- a way to see the memo style at signal-length scale;
- a starting point for adapting the skill to your own internal signals.
- maintained by hand, on no fixed cadence: a signal appears when there is something worth saying.

## What this archive is not

- not official intelligence;
- not investment, legal, compliance, or sanctions advice;
- not a guarantee of factual verification beyond what each signal explicitly cites;
- not real-time. Signals are dated and may be stale. As of 2026-12-05 the newest signal is dated 2026-06-21 and none has been re-verified since publication: treat every signal in this archive as a historical style example, not as a current assessment.

## Latest signals

"""

ARCHIVE_FOOTER = """

## Contributing a signal

Copy [`TEMPLATE.md`](TEMPLATE.md) to `signals/YYYY/YYYY-MM-DD.md` (or `YYYY-MM-DD-<topic>.md` if multiple signals fall on the same day), fill in every section, and open a pull request. Reviewers will check evidence mode, confidence calibration, and that no citations are fabricated.
"""


def update_archive(date: str, rel_path: str, title: str) -> None:
    existing: list[str] = []
    if ARCHIVE_PATH.exists():
        text = ARCHIVE_PATH.read_text(encoding="utf-8")
        existing = [line for line in text.splitlines() if line.startswith("- [")]
    archive_path = rel_path.removeprefix("signals/")
    new_line = f"- [{date}]({archive_path}): {title}"
    lines = [new_line] + [line for line in existing if f"]({archive_path})" not in line and f"]({rel_path})" not in line]
    body = "\n".join(lines[:20]) + "\n"
    ARCHIVE_PATH.write_text(ARCHIVE_HEADER + body + ARCHIVE_FOOTER, encoding="utf-8")

DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def collect_signal_entries() -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for path in sorted(SIGNALS_DIR.glob("[0-9][0-9][0-9][0-9]/*.md"), reverse=True):
        # Filenames may be `YYYY-MM-DD.md` or `YYYY-MM-DD-<topic>.md`.
        # Use the date prefix for indexes and the full stem as a stable id.
        match = DATE_PREFIX_RE.match(path.stem)
        date = match.group(1) if match else path.stem
        slug = path.stem
        markdown = path.read_text(encoding="utf-8")
        rel_path = path.relative_to(ROOT).as_posix()
        entries.append(
            {
                "date": date,
                "slug": slug,
                "title": signal_title(markdown, source=path.relative_to(ROOT).as_posix()),
                "path": rel_path,
                "url": f"{REPO_URL}/blob/main/{rel_path}",
            }
        )
    return entries


def update_agent_indexes() -> None:
    entries = collect_signal_entries()
    if not entries:
        return

    latest = entries[0]
    latest_source = ROOT / latest["path"]
    latest_markdown = latest_source.read_text(encoding="utf-8")
    # Dated signals live in signals/YYYY/. latest.md lives in signals/, so adjust
    # repository-relative links like ../../README.md when copying current content.
    latest_markdown_for_latest = latest_markdown.replace("](../../", "](../")
    LATEST_PATH.write_text(
        f"# Latest Policy Risk Signal\n\n"
        f"Canonical file: [{latest['date']}]({latest['url']})\n\n"
        f"Canonical path: `{latest['path']}`\n\n"
        f"---\n\n"
        f"{latest_markdown_for_latest.rstrip()}\n",
        encoding="utf-8",
    )

    index_payload = {
        "title": "Policy Risk Signals",
        "description": "Public examples of the Global Think Tank Analyst skill style: short, source-aware policy risk notes for strategic-risk AI agents.",
        "latest": latest,
        "signals": entries,
    }
    INDEX_JSON_PATH.write_text(json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    feed_payload = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": "Policy Risk Signals",
        "home_page_url": REPO_URL,
        "feed_url": f"{REPO_URL}/blob/main/signals/feed.json",
        "description": index_payload["description"],
        "items": [
            {
                "id": entry["url"],
                "url": entry["url"],
                "title": f"{entry['date']}: {entry['title']}",
                "date_published": f"{entry['date']}T00:00:00Z",
                "content_text": (ROOT / entry["path"]).read_text(encoding="utf-8"),
            }
            for entry in entries[:20]
        ],
    }
    FEED_JSON_PATH.write_text(json.dumps(feed_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=dt.date.today().isoformat())
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    date = args.date
    try:
        dt.date.fromisoformat(date)
    except ValueError:
        raise SystemExit(f"--date must be YYYY-MM-DD, got {date!r}") from None
    year = date[:4]
    snippets, failures = collect_snippets()
    if not snippets:
        raise SystemExit(
            "No enabled source produced snippets, so there is no live evidence "
            "to base a signal on. Fix or re-enable sources in "
            ".github/policy-risk-signal/sources.json, or write the signal by "
            "hand from signals/TEMPLATE.md. Failures: "
            + ("; ".join(failures) if failures else "no sources are enabled")
        )
    if failures:
        raise SystemExit(
            "Partial evidence only, refusing to draft a live-source-backed "
            "signal from incomplete coverage. Failed sources: "
            + "; ".join(failures)
            + ". Fix the source, mark it \"enabled\": false in "
            ".github/policy-risk-signal/sources.json, or write the signal by "
            "hand from signals/TEMPLATE.md."
        )
    prompt = USER_TEMPLATE.format(date=date, snippets=snippets)
    markdown = openai_generate(prompt, args.model)
    required_sections = [
        "## Signal",
        "## Why it matters",
        "## Decision question",
        "## Quick assessment",
        "## What to watch",
        "## What would change the judgment",
        "## Sources",
    ]
    missing = [s for s in required_sections if s not in markdown]
    if missing:
        raise SystemExit(f"Generated signal is missing required sections: {', '.join(missing)}")
    if "Evidence mode:" not in markdown:
        raise SystemExit("Generated signal is missing the evidence mode header block")
    if f"Date: {date}" not in markdown:
        raise SystemExit(
            f"Generated signal is missing the `Date: {date}` header line required "
            "by scripts/validate_signals.py"
        )

    title = signal_title(markdown)

    if args.dry_run:
        print(markdown)
        return

    out_dir = SIGNALS_DIR / year
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = signal_path(out_dir, date, title)
    rel_path = out_path.relative_to(ROOT).as_posix()

    out_path.write_text(markdown.rstrip() + "\n", encoding="utf-8")
    update_archive(date, rel_path, title)
    update_agent_indexes()
    print(f"Wrote {rel_path}")


if __name__ == "__main__":
    main()
