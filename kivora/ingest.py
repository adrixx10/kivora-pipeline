"""Load the raw sources into SQLite, as text, without cleaning anything."""

import csv
import io
import json
from pathlib import Path

SOURCES = {
    "orders": ["order_id", "customer_id", "created_at", "updated_at", "status",
               "currency", "total_amount"],
    "customers": ["customer_id", "name", "country", "signup_date"],
    "payments": ["payment_id", "order_id", "paid_at", "method", "status", "amount"],
    "refunds": ["refund_id", "order_id", "refunded_at", "amount", "currency"],
}
FILES = {"orders": "orders.csv", "customers": "customers.csv", "payments": "payments.csv",
         "refunds": "refunds.json"}
OPTIONAL = {"refunds"}  # days without refunds do not bring the file


def _create(conn, table, columns, position=False):
    fields = [f"{c} TEXT" for c in columns] + (["_day TEXT", "_row INTEGER"] if position else [])
    conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute(f"CREATE TABLE {table} ({', '.join(fields)})")


def _parse_csv(text, columns):
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not set(columns) <= set(reader.fieldnames or []):
        raise ValueError("missing columns")
    rows = [[row[c] for c in columns] for row in reader]
    if any(None in row for row in rows):
        raise ValueError("incomplete row")  # the file was cut
    return rows


def _as_text(value):
    return value if value is None or isinstance(value, str) else json.dumps(value)


def _parse_json(text, columns):
    # Numbers stay as they were written: a float would lose the original amount.
    items = json.loads(text, parse_float=str, parse_int=str, parse_constant=str)
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("not a list of objects")
    return [[_as_text(item.get(c)) for c in columns] for item in items]


def _read(path, columns):
    """All the rows of a file. ValueError, csv.Error or OSError if it cannot be read whole."""
    text = path.read_bytes().decode("utf-8")  # UnicodeDecodeError is a ValueError
    return (_parse_json if path.suffix == ".json" else _parse_csv)(text, columns)


def load_inbox(conn, inbox):
    """One raw_<source> table per source, with the day folder and the position in the file.

    A file that cannot be read whole adds no rows: its name goes to `unreadable_files`.
    """
    for source, columns in SOURCES.items():
        _create(conn, f"raw_{source}", columns, position=True)
    _create(conn, "unreadable_files", ["name"])
    days = sorted(p for p in Path(inbox).iterdir() if p.is_dir())
    for day in days:
        for source, columns in SOURCES.items():
            path = day / FILES[source]
            if source in OPTIONAL and not path.exists():
                continue
            try:
                rows = _read(path, columns)
            except (ValueError, csv.Error, OSError):  # OSError: also a missing file
                conn.execute("INSERT INTO unreadable_files VALUES (?)",
                             [f"{day.name}/{path.name}"])
                continue
            placeholders = ", ".join("?" for _ in range(len(columns) + 2))
            conn.executemany(f"INSERT INTO raw_{source} VALUES ({placeholders})",
                             [[*row, day.name, n] for n, row in enumerate(rows, start=1)])
    conn.commit()
    return [d.name for d in days]


def load_reference(conn, reference):
    _create(conn, "ref_fx_rates", ["currency", "rate_to_eur"])
    with open(Path(reference) / "fx_rates.csv", encoding="utf-8", newline="") as fh:
        rows = [[row["currency"], row["rate_to_eur"]] for row in csv.DictReader(fh)]
    conn.executemany("INSERT INTO ref_fx_rates VALUES (?, ?)", rows)
    conn.commit()
