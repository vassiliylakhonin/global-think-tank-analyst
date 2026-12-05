"""Read declared BLS archive releases and pass a supported observation to decision-check."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .applicability import CalendarDate, Identifier
from .decision import _render_decision_memo, check_decision
from .harvest import MAX_BYTES, fetch_https
from .quantity import ScalarValue

SCHEMA = "gtta.bls-decision-check@1.0"
CPI_TABLE = "cpi_pressa"
MONTHS = "January February March April May June July August September October November December".split()
QUARTERS = ("first", "second", "third", "fourth")
PROD_COLUMNS = (
    "Labor productivity", "Output", "Hours worked", "Hourly compensation", "Real hourly compensation", "Unit labor costs",
)
DECIMAL = r"[+-]?[0-9]+(?:\.[0-9]+)?"


def _archive_url(url: str) -> tuple[str, str, date]:
    match = re.fullmatch(r"https://www\.bls\.gov/news\.release/archives/((cpi|prod2)_([0-9]{8}))\.htm", url)
    if match is None:
        raise ValueError("expected a canonical BLS CPI or Productivity archive HTTPS URL")
    source_id, family, stamp = match.groups()
    return source_id, family, date(int(stamp[4:]), int(stamp[:2]), int(stamp[2:4]))


class BLSInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["gtta.bls-decision-check@1.0"]
    as_of: CalendarDate
    releases: list[str] = Field(min_length=1)
    series: Identifier
    period: str
    comparison: Literal["monthly-sa", "12-month-nsa", "previous-quarter-annualized", "year-over-year"]
    metric: Literal[
        "Labor productivity", "Output", "Hours worked", "Hourly compensation", "Real hourly compensation", "Unit labor costs",
    ] | None = None
    minimum: ScalarValue

    @model_validator(mode="after")
    def validate_request(self):
        is_cpi = self.comparison in {"monthly-sa", "12-month-nsa"}
        family = "cpi" if is_cpi else "prod2"
        if len(set(self.releases)) != len(self.releases) or any(_archive_url(url)[1] != family for url in self.releases):
            raise ValueError("release URLs must be unique and match the requested comparison")
        period_pattern = r"[0-9]{4}-(?:0[1-9]|1[0-2])" if is_cpi else r"[0-9]{4}-Q[1-4]"
        if re.fullmatch(period_pattern, self.period) is None or is_cpi == (self.metric is not None):
            raise ValueError("CPI needs YYYY-MM with no metric; Productivity needs YYYY-Qn and a metric")
        return self


@dataclass
class _Cell:
    tag: str
    attrs: dict
    parts: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join("".join(self.parts).split())

    @property
    def id(self) -> str | None:
        return self.attrs.get("id")

    @property
    def headers(self) -> set[str]:
        return set((self.attrs.get("headers") or "").split())


class _Page(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.release: list[str] = []
        self.caption: list[str] = []
        self.rows: dict[str, list[list[_Cell]]] = {"thead": [], "tbody": [], "tfoot": []}
        self.table_count = 0
        self._in_pre = False
        self._pre_seen = False
        self._in_table = False
        self._in_caption = False
        self._section: str | None = None
        self._row: list[_Cell] | None = None
        self._cell: _Cell | None = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "pre" and not self._pre_seen:
            self._in_pre = self._pre_seen = True
        if tag == "table" and attrs.get("id") == CPI_TABLE:
            self.table_count += 1
            self._in_table = True
        if not self._in_table:
            return
        if tag == "caption":
            self._in_caption = True
        elif tag in self.rows:
            self._section = tag
        elif tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = _Cell(tag, attrs)
            self._row.append(self._cell)
        elif tag == "br" and self._cell is not None:
            self._cell.parts.append(" ")
        elif tag == "a" and self._cell is not None and attrs.get("href"):
            self._cell.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "pre":
            self._in_pre = False
        if not self._in_table:
            return
        if tag == "table":
            self._in_table = False
        elif tag == "caption":
            self._in_caption = False
        elif tag == self._section:
            self._section = None
        elif tag == "tr" and self._row is not None:
            if self._section is not None:
                self.rows[self._section].append(self._row)
            self._row = None
        elif tag in {"td", "th"}:
            self._cell = None

    def handle_data(self, data):
        if self._in_pre:
            self.release.append(data)
        if self._in_caption:
            self.caption.append(data)
        if self._cell is not None:
            self._cell.parts.append(data)


@dataclass
class _Evidence:
    table: str
    row: str
    column: str
    link: str
    printed: str
    column_id: str | None = None
    notes: str | None = None

    def receipt(self) -> dict:
        return {key: value for key, value in vars(self).items() if value is not None}


class _Review(ValueError):
    """A supplied release cannot confirm the requested observation."""


def _month(token: str) -> int:
    token = token.rstrip(".").casefold()
    if token == "sept":
        return 9
    for index, month in enumerate(MONTHS, 1):
        if token in {month.casefold(), month[:3].casefold()}:
            return index
    raise _Review("bls_unrecognized_date")


def _released_on(page: _Page) -> date:
    header = "".join(page.release).splitlines()
    for index, line in enumerate(header[:15]):
        if "this release is embargoed until" in line.casefold():
            after_embargo = " ".join([line, *header[index + 1:index + 3]])
            match = re.search(r"\(ET\)\s+[A-Za-z]+,\s+([A-Za-z]+)\s+([0-9]{1,2}),\s+([0-9]{4})\b", after_embargo)
            if match:
                month, day, year = match.groups()
                try:
                    return date(int(year), _month(month), int(day))
                except ValueError:
                    break
    raise _Review("bls_unconfirmed_release_date")


def _decode_html(html: bytes, content_type: str) -> str:
    if len(html) > MAX_BYTES or content_type.split(";", 1)[0].strip().lower() not in {"text/html", "application/xhtml+xml"}:
        raise _Review("bls_invalid_html")
    charset = re.search(r"charset\s*=\s*[\"']?([\w-]+)", content_type, re.I)
    if charset is not None:
        return html.decode(charset[1])
    try:
        return html.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Historical BLS release bodies also use Windows-1252 without a charset.
        return html.decode("cp1252")


def _cpi_month(text: str) -> str:
    match = re.fullmatch(r"([A-Za-z]+\.?) ([0-9]{4})", text)
    if match is None:
        raise _Review("bls_unrecognized_table")
    return f"{match[2]}-{_month(match[1]):02d}"


def _cpi_columns(page: _Page) -> tuple[dict[str, _Cell], str, _Cell, _Cell]:
    caption = " ".join("".join(page.caption).split())
    headings = page.rows["thead"]
    if page.table_count != 1 or caption != "Table A. Percent changes in CPI for All Urban Consumers (CPI-U): U.S. city average":
        raise _Review("bls_unrecognized_table")
    if len(headings) != 2 or len(headings[0]) != 3 or not headings[1]:
        raise _Review("bls_unrecognized_table")
    stub, group, annual = headings[0]
    monthly = headings[1]
    annual_date = re.fullmatch(r"Un-?\s*adjusted 12-mos\. ended (.+)", annual.text)
    if (stub.text or stub.attrs.get("rowspan") != "2" or annual.attrs.get("rowspan") != "2"
            or group.text != "Seasonally adjusted changes from preceding month"
            or group.attrs.get("colspan") != str(len(monthly)) or annual_date is None):
        raise _Review("bls_unrecognized_table")
    all_headers = [stub, group, annual, *monthly]
    ids = {cell.id for cell in all_headers}
    if None in ids or len(ids) != len(all_headers) or any(group.id not in cell.headers for cell in monthly):
        raise _Review("bls_unrecognized_table")
    months = {_cpi_month(cell.text): cell for cell in monthly}
    if len(months) != len(monthly):
        raise _Review("bls_unrecognized_table")
    return months, _cpi_month(annual_date[1]), annual, group


def _cpi_evidence(page: _Page, request: BLSInput, url: str) -> _Evidence:
    months, annual_month, annual, group = _cpi_columns(page)
    monthly = request.comparison == "monthly-sa"
    header = months.get(request.period) if monthly else annual if request.period == annual_month else None
    if header is None:
        raise _Review("bls_period_not_in_table")

    series = request.series.casefold()
    matches = []
    for row in page.rows["tbody"]:
        if row and row[0].tag == "th":
            label = re.sub(r"(?:\s*\([0-9]+\))+$", "", row[0].text).strip()
            if label.casefold() == series:
                matches.append((label, row))
    if len(matches) != 1:
        raise _Review("bls_row_missing_or_ambiguous")
    label, row = matches[0]
    stub = row[0]
    required = {stub.id, header.id}
    if monthly:
        required.add(group.id)
    cells = [cell for cell in row[1:] if cell.tag == "td" and required.issubset(cell.headers)]
    if None in required or len(cells) != 1 or len(row) != len(months) + 2:
        raise _Review("bls_cell_missing_or_ambiguous")
    cell = cells[0]
    # Require the semantic header association to agree with the physical column.
    position = list(months).index(request.period) + 1 if monthly else len(months) + 1
    if cell is not row[position] or cell.attrs.get("rowspan", "1") != "1" or cell.attrs.get("colspan", "1") != "1":
        raise _Review("bls_cell_header_mismatch")
    column = f"{request.period} monthly SA" if monthly else f"{request.period} 12-month NSA"
    evidence = _Evidence("Table A", label, column, f"{url}#{quote(stub.id)}", cell.text, header.id)
    row_links = set(stub.links)
    footer = " ".join(cell.text for row in page.rows["tfoot"] for cell in row)
    if row_links == {"#cpi_pressa.f.1"} and re.search(r"\(1\)\s*Not seasonally adjusted\.", footer):
        evidence.notes = "Not seasonally adjusted."
    elif row_links or re.search(r"\([0-9]+\)$", stub.text):
        evidence.notes = "Unrecognized row footnote."
    if cell.links and cell.text not in {"-", "–", "—"} and not re.fullmatch(r"[-–—]\s*\([A-Za-z0-9]+\)", cell.text):
        evidence.notes = "Unrecognized cell footnote."
    return evidence


def _prod_rows(page: _Page, period: str) -> tuple[str, list[tuple[str, str, list[str]]]]:
    release = "".join(page.release).replace("\r\n", "\n")
    matches = list(re.finditer(
        r"^\s*(Table A1\. Labor productivity growth and related measures[^\n]*)\n([\s\S]*?)^\s*={10,}\s*$",
        release, flags=re.M,
    ))
    if len(matches) != 1:
        raise _Review("bls_unrecognized_table")
    title, body = matches[0].groups()
    heading = re.fullmatch(
        r"Table A1\. Labor productivity growth and related measures\s*[-–—]\s*(?:preliminary|revised) ([a-z]+)[ -]quarter ([0-9]{4})\s*",
        title,
    )
    if heading is None or heading[1] not in QUARTERS:
        raise _Review("bls_unrecognized_table")
    quarter = f"{heading[2]}-Q{QUARTERS.index(heading[1]) + 1}"
    if quarter != period:
        raise _Review("bls_period_not_in_table")
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if len(lines) < 6 or re.fullmatch(r"-{10,}", lines[3]) is None:
        raise _Review("bls_unrecognized_table")
    shape = [" ".join(line.split()) for line in lines[:3]]
    if shape != [
        "(percent change from previous quarter at annual rate and from same quarter a year ago)",
        "Labor Hours Hourly Real hourly Unit labor",
        "Sector Percent change from: productivity Output worked compensation compensation costs",
    ]:
        raise _Review("bls_unrecognized_table")

    rows = []
    sector = None
    values: list[str] = []
    for line in lines[4:]:
        columns = re.split(r"\s{2,}", line)
        if len(columns) not in {7, 8} or not all(re.fullmatch(rf"(?:{DECIMAL}|[-–—])", cell) for cell in columns[-6:]):
            raise _Review("bls_unrecognized_table")
        window = columns[-7].casefold()
        if window == "previous quarter" and len(columns) == 8 and sector is None:
            sector, values = columns[0], columns[-6:]
        elif window == "a year ago" and sector is not None:
            if len(columns) == 8:
                sector = f"{sector} {columns[0]}"
            rows.extend([(sector, "previous quarter", values), (sector, "a year ago", columns[-6:])])
            sector = None
        else:
            raise _Review("bls_unrecognized_table")
    if not rows or sector is not None:
        raise _Review("bls_unrecognized_table")
    return title.strip(), rows


def _prod_evidence(page: _Page, request: BLSInput, url: str) -> _Evidence:
    title, rows = _prod_rows(page, request.period)
    window = "previous quarter" if request.comparison == "previous-quarter-annualized" else "a year ago"
    matches = [(label, cells) for label, interval, cells in rows if label.casefold() == request.series.casefold() and interval == window]
    if len(matches) != 1:
        raise _Review("bls_row_missing_or_ambiguous")
    label, cells = matches[0]
    metric = request.metric
    return _Evidence(
        "Table A1", f"{label} / {window}", metric, f"{url}#:~:text={quote(title)}",
        cells[PROD_COLUMNS.index(metric)],
    )


def _read_archive(url: str, archive_dir: Path | None) -> tuple[bytes, str]:
    if archive_dir is None:
        try:
            html, content_type, _ = fetch_https(url, follow_redirects=False)
        except (OSError, ValueError, HTTPException) as exc:
            raise _Review("bls_retrieval_failed") from exc
        return html, content_type
    source_id, _, _ = _archive_url(url)
    try:
        with (archive_dir / f"{source_id}.htm").open("rb") as stream:
            return stream.read(MAX_BYTES + 1), "text/html"
    except OSError as exc:
        raise _Review("bls_snapshot_unavailable") from exc


def _observed(evidence: _Evidence, request: BLSInput) -> tuple[str | None, str | None]:
    value = evidence.printed.replace("−", "-")
    if evidence.notes == "Not seasonally adjusted." and request.comparison == "monthly-sa":
        return None, "bls_seasonal_adjustment_mismatch"
    if evidence.notes not in {None, "Not seasonally adjusted."}:
        return None, "bls_unrecognized_footnote"
    if re.fullmatch(r"[-–—](?:\s*\([A-Za-z0-9]+\))?", value):
        return None, "bls_value_unavailable"
    if not re.fullmatch(DECIMAL, value):
        return None, "bls_unrecognized_value"
    return value.lstrip("+"), None


def check_bls_decision(
    payload: str | dict, *, archive_dir: Path | None = None,
    decision: str | dict | None = None, memo: str | dict | None = None,
) -> dict:
    """Select an explicitly listed release, extract its supported cell, and compare."""
    request = BLSInput.model_validate_json(payload) if isinstance(payload, str) else BLSInput.model_validate(payload)
    candidates = [(url, *_archive_url(url)) for url in request.releases]
    eligible = [item for item in candidates if item[3] <= request.as_of]
    selected = max(eligible, key=lambda item: item[3], default=None)
    archive = {"as_of": request.as_of.isoformat(), "supplied_urls": request.releases,
               "input_mode": "saved_html" if archive_dir is not None else "https"}
    sources = []
    observations = []
    reason = "bls_no_release_by_as_of" if selected is None else None
    if selected is not None:
        url, source_id, family, released_on = selected
        archive.update(url=url, source_id=source_id)
        try:
            html, content_type = _read_archive(url, archive_dir)
            archive["html_sha256"] = hashlib.sha256(html).hexdigest()
            page = _Page(_decode_html(html, content_type))
            if _released_on(page) != released_on:
                raise _Review("bls_release_date_mismatch")
            archive["released_on"] = released_on.isoformat()
            sources.append({"source_id": source_id, "effective_on": released_on.isoformat(), "status": "final", "jurisdiction": "US"})
            extract = _cpi_evidence if family == "cpi" else _prod_evidence
            evidence = extract(page, request, url)
            archive["cell"] = evidence.receipt()
            value, reason = _observed(evidence, request)
            observations.append({"source_id": source_id, "value": value, "unit": "percent", "period": request.period})
        except _Review as exc:
            reason = str(exc)
        except (UnicodeError, LookupError):
            reason = "bls_invalid_html"

    packet = {
        "applicability": {"action_on": request.as_of.isoformat(), "jurisdiction": "US", "sources": sources},
        "measure": "scalar",
        "observations": observations,
        "minimum": {"value": format(request.minimum, "f"), "unit": "percent", "period": request.period},
    }
    result = check_decision(packet, decision=decision, memo=memo)
    if reason is not None:
        result["review_reasons"] = [reason]
        result["decision_memo"] = _render_decision_memo(result)
    return {**result, "bls_archive": archive}
