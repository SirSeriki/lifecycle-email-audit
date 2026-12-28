import argparse
import csv
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import demo
from .audit import audit, find_gaps

COLUMNS = {
    "triggers": {"flow", "email", "at"},
    "enrollments": {"flow", "email", "at"},
    "messages": {"flow", "email", "at", "status", "reason"},
    "conversions": {"flow", "email", "at"},
}


def read(folder: Path, table: str) -> list[dict]:
    path = folder / f"{table}.csv"
    if not path.exists():
        sys.exit(f"{path} is missing.")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = COLUMNS[table] - set(reader.fieldnames or [])
        if missing:
            sys.exit(f"{path} needs these columns: {', '.join(sorted(missing))}")
        rows = []
        for line, row in enumerate(reader, start=2):
            try:
                at = datetime.fromisoformat(row["at"])
            except ValueError:
                sys.exit(f"{path} line {line}: {row['at']!r} is not a date like 2027-01-31T09:00")
            row["at"] = at if at.tzinfo else at.replace(tzinfo=UTC)
            row["email"] = row["email"].strip().lower()
            if "status" in row:
                row["status"] = row["status"].strip().lower()
            rows.append(row)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(prog="emailaudit", description="Audit automated emails.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="audit 90 days of made-up data")
    run = sub.add_parser("run", help="audit four CSV files")
    run.add_argument("folder", type=Path)
    run.add_argument("--window-hours", type=int, default=48)
    run.add_argument("--out", type=Path, default=Path("out/missed.csv"))
    args = parser.parse_args(argv)
    if args.command == "demo":
        demo.run()
        return
    data = {table: read(args.folder, table) for table in COLUMNS}
    outcomes = audit(**data, window=timedelta(hours=args.window_hours))
    demo.print_report(outcomes, find_gaps(data["triggers"], data["enrollments"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Flow", "Email", "Happened at", "What went wrong"])
        for o in outcomes:
            if o.missed:
                writer.writerow([o.flow, o.email, o.happened_at.isoformat(), o.result])
    print(f"\nSaved {args.out}. It holds personal data, so keep it out of git.")


if __name__ == "__main__":
    main()
