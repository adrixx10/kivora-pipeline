"""Fallos latentes de daily_sales, demostrados con datos sintéticos (KIV-100).

    uv run python docs/analysis/latent_cases.py

Los datos actuales de data/inbox/ no activan estos fallos. La zona horaria sí
falla ya con ellos, pero solo en horario de verano: aquí se añade el invierno.
Cada caso crea un inbox mínimo en una carpeta temporal, ejecuta el pipeline real con
kivora.pipeline.run y compara daily_sales.csv con lo que pide el contrato
(docs/data-contracts/daily_sales.md). No lee data/inbox/ ni escribe en output/.

Es una demostración, no un test: termina con código 0 aunque haya diferencias.
"""

import contextlib
import csv
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # permite importar kivora desde docs/analysis/

from kivora.pipeline import run  # noqa: E402

REFERENCE = ROOT / "data" / "reference"
DAY_1, DAY_2 = "2026-09-01", "2026-09-02"
WINTER_DAY, NEXT_WINTER_DAY = "2026-12-15", "2026-12-16"

FIELDS = {
    "orders": ["order_id", "customer_id", "created_at", "updated_at", "status",
               "currency", "total_amount"],
    "customers": ["customer_id", "name", "country", "signup_date"],
    "payments": ["payment_id", "order_id", "paid_at", "method", "status", "amount"],
}


# --- Registros por defecto: un pedido de 10 EUR, pagado, de un cliente de ES ---

def order(**changes):
    return {"order_id": "K-1", "customer_id": "C1",
            "created_at": f"{DAY_1}T10:00:00Z", "updated_at": f"{DAY_1}T10:00:00Z",
            "status": "confirmed", "currency": "EUR", "total_amount": "10.00", **changes}


def payment(**changes):
    return {"payment_id": "P-1", "order_id": "K-1", "paid_at": f"{DAY_1}T10:01:00Z",
            "method": "card", "status": "captured", "amount": "10.00", **changes}


def winter_sale(time):
    """Entrega con un pedido pagado del 15 de diciembre, a la hora UTC indicada."""
    created = f"{WINTER_DAY}T{time}Z"
    return {WINTER_DAY: {"orders": [order(created_at=created, updated_at=created)],
                         "payments": [payment(paid_at=created)],
                         "customers": [customer()]}}


def customer(**changes):
    return {"customer_id": "C1", "name": "Ana", "country": "ES",
            "signup_date": "2025-01-01", **changes}


# --- Casos: (título, entregas por día, filas que pide el contrato) ---
# Cada fila esperada es (sales_date, country, orders_count, gross_amount).

CASES = [
    (
        "Control: un pedido normal (debe coincidir)",
        {DAY_1: {"orders": [order()], "payments": [payment()], "customers": [customer()]}},
        [(DAY_1, "ES", 1, 10.0)],
    ),
    (
        "Última versión: el pedido baja de 64.00 a 58.50 al día siguiente",
        {
            DAY_1: {"orders": [order(total_amount="64.00")],
                    "payments": [payment(amount="64.00")], "customers": [customer()]},
            DAY_2: {"orders": [order(total_amount="58.50", updated_at=f"{DAY_2}T09:00:00Z")]},
        },
        [(DAY_1, "ES", 1, 58.5)],
    ),
    (
        "Última versión: el pedido se cancela al día siguiente",
        {
            DAY_1: {"orders": [order()], "payments": [payment()], "customers": [customer()]},
            DAY_2: {"orders": [order(status="cancelled", updated_at=f"{DAY_2}T09:00:00Z")]},
        },
        [],
    ),
    (
        "Varios pagos: 4.00 + 6.00 cobrados para un pedido de 10.00",
        {DAY_1: {"orders": [order()],
                 "payments": [payment(amount="4.00"), payment(payment_id="P-2", amount="6.00")],
                 "customers": [customer()]}},
        [(DAY_1, "ES", 1, 10.0)],
    ),
    (
        "Cliente modificado: cambia el nombre",
        {
            DAY_1: {"orders": [order()], "payments": [payment()], "customers": [customer()]},
            DAY_2: {"customers": [customer(name="Ana Gil")]},
        },
        [(DAY_1, "ES", 1, 10.0)],
    ),
    (
        # El contrato no dice si manda el país antiguo o el nuevo. Se toma el
        # último; en ambos casos la venta cuenta una sola vez.
        "Cliente modificado: cambia el país de ES a FR",
        {
            DAY_1: {"orders": [order()], "payments": [payment()], "customers": [customer()]},
            DAY_2: {"customers": [customer(country="FR")]},
        },
        [(DAY_1, "FR", 1, 10.0)],
    ),
    (
        # Asignarlo a UNKNOWN es una propuesta: el contrato solo garantiza que
        # el total incluye todas las ventas.
        "Pedido sin cliente: C9 no existe en customers",
        {DAY_1: {"orders": [order(customer_id="C9")], "payments": [payment()],
                 "customers": [customer()]}},
        [(DAY_1, "UNKNOWN", 1, 10.0)],
    ),
    (
        # El contrato exige además informar del registro no convertido. Este
        # script no lo comprueba: solo mira que no se use en daily_sales.
        "Moneda desconocida: 1000 JPY, que no está en fx_rates.csv",
        {DAY_1: {"orders": [order(currency="JPY", total_amount="1000")],
                 "payments": [payment(amount="1000")], "customers": [customer()]}},
        [],
    ),
    (
        # En invierno Madrid es UTC+1: las 22:30Z son las 23:30 del mismo día.
        "Zona horaria en invierno: 2026-12-15T22:30:00Z se queda en el día 15",
        winter_sale("22:30:00"),
        [(WINTER_DAY, "ES", 1, 10.0)],
    ),
    (
        # Las 23:30Z son las 00:30 del día siguiente.
        "Zona horaria en invierno: 2026-12-15T23:30:00Z pasa al día 16",
        winter_sale("23:30:00"),
        [(NEXT_WINTER_DAY, "ES", 1, 10.0)],
    ),
]


def write_inbox(inbox, days):
    """Escribe una carpeta por día; las fuentes sin registros llevan solo cabecera."""
    for day, sources in days.items():
        folder = inbox / day
        folder.mkdir(parents=True)
        for name, fields in FIELDS.items():
            with open(folder / f"{name}.csv", "w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
                writer.writeheader()
                writer.writerows(sources.get(name, []))


def daily_sales(days):
    """Ejecuta el pipeline real sobre un inbox temporal y devuelve sus filas."""
    with tempfile.TemporaryDirectory() as tmp:
        inbox, out = Path(tmp) / "inbox", Path(tmp) / "out"
        write_inbox(inbox, days)
        with contextlib.redirect_stdout(io.StringIO()):  # oculta el resumen de run()
            run(inbox, REFERENCE, out)
        with open(out / "daily_sales.csv", encoding="utf-8", newline="") as fh:
            return [(row["sales_date"], row["country"], int(row["orders_count"]),
                     float(row["gross_amount"])) for row in csv.DictReader(fh)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    different = 0
    for title, days, expected in CASES:
        actual = daily_sales(days)
        matches = actual == expected
        different += not matches
        print(f"[{'OK' if matches else 'DIFIERE'}] {title}")
        print(f"    pipeline: {actual or 'sin filas'}")
        print(f"    contrato: {expected or 'sin filas'}")
    print(f"\n{different} de {len(CASES)} casos difieren del contrato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
