"""Exercise the parser with the October and November development releases only."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from archive import Archive, TableError


def check(snapshots: Path):
    prior = snapshots / "20241017.htm"
    later = snapshots / "20241115.htm"
    october = Archive(prior, "2024-10-17")
    november = Archive(later, "2024-11-15")
    assert october.lookup("Total IP", "2024-09", "monthly").value == "-0.3"
    assert november.lookup("Total IP", "2024-09", "monthly").value == "-0.5"
    assert october.lookup("Total IP", "2024-09", "year-over-year").value == "-0.6"
    assert november.lookup("Total IP", "2024-10", "year-over-year").value == "-0.3"
    checks = [
        (october, "Durable", "2024-09", "ambiguous_row"),
        (october, "Capacity utilization", "2024-09", "row_not_in_table"),
        (october, "Total IP", "2024-10", "period_not_in_table"),
    ]
    for release, series, month, error in checks:
        try:
            release.lookup(series, month, "monthly")
        except TableError as exc:
            assert str(exc) == error
        else:
            raise AssertionError(f"accepted unconfirmed row or month: {series} {month}")
    original = prior.read_text(encoding="utf-8")
    changed = original.replace("hdr4 hdr8 hdr24 hdr27", "hdr4 hdr8 hdr23 hdr27", 1)
    assert changed != original
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / prior.name
        file.write_text(changed, encoding="utf-8")
        try:
            Archive(file, date(2024, 10, 17).isoformat())
        except TableError as exc:
            assert str(exc) == "unrecognized_measurement_columns"
        else:
            raise AssertionError("accepted changed monthly header association")
    print("Development check passed on two releases and four negative controls.")


if __name__ == "__main__":
    import sys
    check(Path(sys.argv[1]))
