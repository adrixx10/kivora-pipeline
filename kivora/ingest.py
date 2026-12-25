"""Load the raw sources into SQLite, as text, without cleaning anything."""

import csv
import io
import json
from datetime import date
from pathlib import Path

from kivora.values import same_amount

SOURCES = {
    "orders": ["order_id", "customer_id", "created_at", "updated_at", "status",
               "currency", "total_amount"],
    "customers": ["customer_id", "name", "country", "signup_date"],
    "payments": ["payment_id", "order_id", "paid_at", "method", "status", "amount"],
    # The amount comes in one of two fields (KIV-102, R25): refunds.py chooses.
    "refunds": ["refund_id", "order_id", "refunded_at", "amount", "refund_amount", "currency"],
}
FILES = {"orders": "orders.csv", "customers": "customers.csv", "payments": "payments.csv",
         "refunds": "refunds.json"}
OPTIONAL = {"refunds"}  # days without refunds do not bring the file
# What every refund has to bring: at least one name of each group (KIV-102, R28).
REQUIRED = [{"refund_id"}, {"order_id"}, {"refunded_at"}, {"currency"},
            {"amount", "refund_amount"}]


def _create(conn, table, columns, position=False):
    fields = [f"{c} TEXT" for c in columns] + (["_day TEXT", "_row INTEGER"] if position else [])
    conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute(f"CREATE TABLE {table} ({', '.join(fields)})")


def _parse_csv(text, columns):
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not set(columns) <= set(reader.fieldnames or []):
        raise ValueError("missing columns")
    rows = []
    for record in reader:
        # DictReader fills what is missing with None, and keeps what is left over under None.
        # Any column counts, also the ones that are not used: the values have moved.
        if None in record or None in record.values():
            raise ValueError("wrong number of fields")  # a cut file, or a comma out of place
        rows.append([record[c] for c in columns])
    return rows, []


def _as_text(value):
    if isinstance(value, str):
        # JSON allows half a surrogate pair ("\ud83d"), but SQLite cannot store it.
        return value.encode("utf-8", "backslashreplace").decode("utf-8")
    return value if value is None else json.dumps(value)


def _parse_json(text, columns):
    # Numbers stay as they were written: a float would lose the original amount.
    items = json.loads(text, parse_float=str, parse_int=str, parse_constant=str)
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("not a list of objects")
    # Once loaded, a missing field and a null one look the same.
    incomplete = [n for n, item in enumerate(items, start=1)
                  if any(names.isdisjoint(item) for names in REQUIRED)]
    return [[_as_text(item.get(c)) for c in columns] for item in items], incomplete


def _read(path, columns):
    """All the rows of a file, and the positions of those without a required field.

    ValueError, csv.Error or OSError if it cannot be read whole.
    """
    # -sig drops the BOM, if there is one. UnicodeDecodeError is a ValueError.
    text = path.read_bytes().decode("utf-8-sig")
    return (_parse_json if path.suffix == ".json" else _parse_csv)(text, columns)


def is_day(name):
    """YYYY-MM-DD: only then the order of the names is the order of the days."""
    try:
        return date.fromisoformat(name).isoformat() == name
    except ValueError:
        return False


def load_inbox(conn, inbox):
    """One raw_<source> table per source, with the day folder and the position in the file.

    A file that cannot be read whole adds no rows: its name goes to `unreadable_files`.
    A CSV without a final newline may have lost the end of its last value: it is loaded, and
    noted in `unterminated_files`.
    A refund without a required field is loaded, and noted in `incomplete_refunds`.
    """
    for source, columns in SOURCES.items():
        _create(conn, f"raw_{source}", columns, position=True)
    _create(conn, "unreadable_files", ["name"])
    _create(conn, "unterminated_files", ["name"])
    _create(conn, "incomplete_refunds", [], position=True)
    days = sorted(p for p in Path(inbox).iterdir() if p.is_dir())
    for day in days:
        for source, columns in SOURCES.items():
            path = day / FILES[source]
            if source in OPTIONAL and not path.exists():
                continue
            try:
                rows, incomplete = _read(path, columns)
            except (ValueError, csv.Error, OSError):  # OSError: also a missing file
                conn.execute("INSERT INTO unreadable_files VALUES (?)",
                             [f"{day.name}/{path.name}"])
                continue
            if path.suffix == ".csv" and not path.read_bytes().endswith(b"\n"):
                conn.execute("INSERT INTO unterminated_files VALUES (?)",
                             [f"{day.name}/{path.name}"])
            placeholders = ", ".join("?" for _ in range(len(columns) + 2))
            conn.executemany(f"INSERT INTO raw_{source} VALUES ({placeholders})",
                             [[*row, day.name, n] for n, row in enumerate(rows, start=1)])
            conn.executemany("INSERT INTO incomplete_refunds VALUES (?, ?)",
                             [[day.name, n] for n in incomplete])
    conn.commit()
    return [d.name for d in days]


def load_reference(conn, reference):
    """One rate per currency: the last one, if it is repeated.

    A currency with different rates is noted in `conflicting_rates`.
    """
    _create(conn, "ref_fx_rates", ["currency", "rate_to_eur"])
    _create(conn, "conflicting_rates", ["currency"])
    rates, conflicting = {}, set()
    with open(Path(reference) / "fx_rates.csv", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            currency, rate = row["currency"], row["rate_to_eur"]
            if currency in rates and not same_amount(rates[currency] or "", rate or ""):
                conflicting.add(currency)
            rates[currency] = rate
    conn.executemany("INSERT INTO ref_fx_rates VALUES (?, ?)", rates.items())
    conn.executemany("INSERT INTO conflicting_rates VALUES (?)", [[c] for c in conflicting])
    conn.commit()
