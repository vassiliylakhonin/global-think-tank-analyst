"""Read the archived Federal Reserve G.17 Table 1 HTML used by this evaluation."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

TABLE = "Table 1 Industrial Production: Market and Industry Group Summary"
UNIT = "Percent change, seasonally adjusted"
MONTHS = "January February March April May June July August September October November December".split()
DECIMAL = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"


def clean(text: str) -> str:
    return " ".join(text.split())


def month_number(text: str) -> int:
    name = text.rstrip(".").casefold()
    for number, month in enumerate(MONTHS, 1):
        if name in {month.casefold(), month[:3].casefold()}:
            return number
    if name == "sept":
        return 9
    raise TableError("unrecognized_month")


def canonical_value(text: str) -> str:
    normalized = text.strip().replace("−", "-")
    if re.fullmatch(DECIMAL, normalized) is None:
        raise ValueError("unrecognized decimal")
    return format(Decimal(normalized), "f")


class TableError(ValueError):
    """The source cannot confirm the requested measurement."""


@dataclass
class Cell:
    tag: str
    attrs: dict[str, str | None]
    parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return clean("".join(self.parts))

    @property
    def id(self) -> str | None:
        return self.attrs.get("id")

    @property
    def headers(self) -> set[str]:
        return set((self.attrs.get("headers") or "").split())


class TableHTML(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.release_dates: list[list[str]] = []
        self.units: list[list[str]] = []
        self.tables = 0
        self.headers: list[Cell] = []
        self.rows: list[list[Cell]] = []
        self._active_table = False
        self._head = False
        self._foot = False
        self._row: list[Cell] | None = None
        self._cell: Cell | None = None
        self._date_text: list[str] | None = None
        self._unit_text: list[str] | None = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "div" and "dates" in classes:
            self._date_text = []
            self.release_dates.append(self._date_text)
        if tag == "span" and "tableunit" in classes:
            self._unit_text = []
            self.units.append(self._unit_text)

        if tag == "table" and attrs.get("title") == TABLE:
            self._active_table = True
            self.tables += 1
        if not self._active_table:
            return
        if tag == "thead":
            self._head = True
        elif tag == "tfoot":
            self._foot = True
        elif tag == "tr":
            self._row = []
        elif tag in {"th", "td"} and self._row is not None:
            self._cell = Cell(tag, attrs)
            self._row.append(self._cell)
        elif tag == "br" and self._cell is not None:
            self._cell.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "div":
            self._date_text = None
        elif tag == "span":
            self._unit_text = None

        if not self._active_table:
            return
        if tag == "table":
            self._active_table = False
        elif tag == "thead":
            self._head = False
        elif tag == "tfoot":
            self._foot = False
        elif tag == "tr" and self._row is not None:
            if self._head:
                self.headers.extend(self._row)
            elif not self._foot:
                self.rows.append(self._row)
            self._row = None
        elif tag in {"th", "td"}:
            self._cell = None

    def handle_data(self, data):
        for target in (self._date_text, self._unit_text):
            if target is not None:
                target.append(data)
        if self._cell is not None:
            self._cell.parts.append(data)


@dataclass(frozen=True)
class Column:
    window: str
    period: str
    heading_id: str

    @property
    def label(self) -> str:
        return f"{self.period} {self.window}"


@dataclass(frozen=True)
class Observation:
    release_date: str
    series: str
    row_id: str
    column: Column
    printed: str
    value: str | None

    def as_record(self, url: str) -> dict:
        return {
            "release_date": self.release_date, "series": self.series, "row_id": self.row_id,
            "column_id": self.column.heading_id, "column": self.column.label, "period": self.column.period,
            "printed": self.printed, "value": self.value, "unit": "percent", "link": f"{url}#{self.row_id}",
        }


class Archive:
    def __init__(self, path: Path, release_date: str):
        self.released = date.fromisoformat(release_date)
        html = TableHTML(path.read_bytes().decode("utf-8-sig"))
        if html.tables != 1 or [clean("".join(unit)) for unit in html.units] != [UNIT]:
            raise TableError("unrecognized_table_or_unit")
        dates = [clean("".join(parts)) for parts in html.release_dates]
        expected = f"Release Date: {MONTHS[self.released.month - 1]} {self.released.day}, {self.released.year}"
        if dates != [expected]:
            raise TableError("unconfirmed_release_date")

        heads = [cell for cell in html.headers if cell.id]
        self.headers = {cell.id: cell.text for cell in heads}
        if len(self.headers) != len(heads):
            raise TableError("ambiguous_column_header")
        self.monthly_id = self._header_id("Monthly rate")
        self.year_column = self._year_over_year()
        month_headings = {}
        for ident, text in self.headers.items():
            if re.fullmatch(r"[A-Za-z]+\.?\[[rp]\]", text):
                try:
                    month_headings[ident] = month_number(text[:-3])
                except TableError:
                    continue
        self.month_headings = month_headings
        self.year_headings = {ident: int(text) for ident, text in self.headers.items() if re.fullmatch(r"[0-9]{4}", text)}
        self.data_rows = [
            (row[0], row[1:]) for row in html.rows
            if len(row) > 1 and row[0].tag == "th" and row[0].text
        ]
        if not self.data_rows:
            raise TableError("no_data_rows")
        self.columns = tuple(self._measurements(*self.data_rows[0]))
        if len(self.columns) != 7:
            raise TableError("unrecognized_measurement_columns")

    def _header_id(self, label: str) -> str:
        matches = [ident for ident, text in self.headers.items() if text == label]
        if len(matches) != 1:
            raise TableError("unrecognized_table_heading")
        return matches[0]

    def _year_over_year(self) -> Column:
        matches = []
        for ident, text in self.headers.items():
            match = re.fullmatch(r"([A-Za-z]+\.?) '([0-9]{2}) to ([A-Za-z]+\.?) '([0-9]{2})", text)
            if match is None:
                continue
            before, after = month_number(match[1]), month_number(match[3])
            year = self.released.year - (self.released.year - int(match[4])) % 100
            if before != after or int(match[2]) != (year - 1) % 100:
                raise TableError("unrecognized_year_over_year")
            matches.append(Column("year-over-year", f"{year}-{after:02d}", ident))
        if len(matches) != 1:
            raise TableError("unrecognized_year_over_year")
        return matches[0]

    def _measurements(self, stub: Cell, cells: list[Cell]) -> dict[Column, list[Cell]]:
        measured: dict[Column, list[Cell]] = defaultdict(list)
        for cell in cells:
            if cell.tag != "td" or stub.id not in cell.headers:
                continue
            if self.monthly_id in cell.headers:
                months = cell.headers & self.month_headings.keys()
                years = cell.headers & self.year_headings.keys()
                if len(months) != 1 or len(years) != 1:
                    raise TableError("unconfirmed_monthly_heading")
                month_id, year_id = next(iter(months)), next(iter(years))
                month = self.month_headings[month_id]
                year = self.year_headings[year_id]
                measured[Column("monthly", f"{year}-{month:02d}", month_id)].append(cell)
            elif self.year_column.heading_id in cell.headers:
                measured[self.year_column].append(cell)
        return measured

    def lookup(self, series: str, period: str, window: str) -> Observation:
        candidates = [(stub, cells) for stub, cells in self.data_rows if stub.text.casefold() == series.casefold()]
        if not candidates:
            raise TableError("row_not_in_table")
        if len(candidates) != 1:
            raise TableError("ambiguous_row")
        stub, cells = candidates[0]
        columns = [column for column in self.columns if (column.period, column.window) == (period, window)]
        if not columns:
            raise TableError("period_not_in_table")
        if len(columns) != 1:
            raise TableError("ambiguous_column")
        column = columns[0]
        values = self._measurements(stub, cells).get(column, [])
        if len(values) != 1 or stub.id is None:
            raise TableError("unconfirmed_cell")
        text = values[0].text
        if text in {"", "-", "–", "—", "…", "...", "NA", "n.a."}:
            value = None
        else:
            try:
                value = canonical_value(text)
            except ValueError as exc:
                raise TableError("unrecognized_value") from exc
        return Observation(self.released.isoformat(), stub.text, stub.id, column, text, value)

    def render(self) -> str:
        """Supply every data row and in-scope column without selecting a case answer."""
        lines = ["Series | " + " | ".join(column.label for column in self.columns)]
        for stub, cells in self.data_rows:
            measurements = self._measurements(stub, cells)
            values = [measurements.get(column, []) for column in self.columns]
            lines.append(" | ".join([stub.text, *(entry[0].text if len(entry) == 1 else "" for entry in values)]))
        return "\n".join(lines)
