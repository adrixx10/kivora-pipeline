"""Run the whole pipeline: raw load, SQL transformations and CSV export."""

import csv
import sqlite3
from pathlib import Path

from kivora import ingest, quality, refunds, values

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"

# staging.sql goes first, then the refunds, and then one script per result.
RESULTS = ["daily_sales", "top_customers", "daily_customer_metrics"]
# `rejected` has no script: staging.sql and the refunds fill it.
EXPORTS = [*RESULTS, "rejected"]


def run_script(conn, name):
    conn.executescript((SQL_DIR / name).read_text(encoding="utf-8"))


def export_table(conn, table, path, order=""):
    cursor = conn.execute(f"SELECT * FROM {table} {order}")
    header = [column[0] for column in cursor.description]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(cursor.fetchall())


def run(inbox, reference, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    database = out / "warehouse.db"
    if database.exists():
        database.unlink()
    conn = sqlite3.connect(database)
    try:
        days = ingest.load_inbox(conn, inbox)
        ingest.load_reference(conn, reference)
        values.register(conn)
        run_script(conn, "staging.sql")
        refunds.classify(conn)
        for table in RESULTS:
            run_script(conn, f"{table}.sql")
            export_table(conn, table, out / f"{table}.csv")
        export_table(conn, "rejected", out / "rejected.csv",
                     "ORDER BY source, record_id, reason, day, amount, currency")
        quality.write_report(conn, out / "quality_report.json")
        sales = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
        unreadable = conn.execute("SELECT name FROM unreadable_files ORDER BY name").fetchall()
        unterminated = conn.execute("SELECT name FROM unterminated_files ORDER BY name").fetchall()
        rates = conn.execute("SELECT f.currency, f.rate_to_eur FROM ref_fx_rates f "
                             "JOIN conflicting_rates USING (currency) ORDER BY 1").fetchall()
    finally:
        conn.close()
    for (name,) in unreadable:
        print(f"AVISO: {name} falta o no se puede leer; no se usa ninguna de sus filas")
    for (name,) in unterminated:
        print(f"AVISO: {name} no acaba en salto de línea; se usa, pero puede estar cortado")
    for day in days:
        if not ingest.is_day(day):
            print(f"AVISO: la carpeta {day} no es una fecha AAAA-MM-DD; se usa, "
                  "pero lo que trae puede quedar en un orden incorrecto")
    for currency, rate in rates:
        print(f"AVISO: fx_rates.csv trae varios tipos para {currency}; se usa el último ({rate})")
    print(f"Días procesados: {len(days)} ({days[0]} .. {days[-1]})" if days else "Sin días.")
    print(f"Ventas: {sales}")
    print(f"Salida en {out}/: " + ", ".join(
        [*(f"{t}.csv" for t in EXPORTS), "quality_report.json"]))
