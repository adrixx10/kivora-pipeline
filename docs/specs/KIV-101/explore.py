"""Cifras esperadas de los escenarios de KIV-101 (docs/specs/KIV-101/spec.md).

    uv run python docs/specs/KIV-101/explore.py

Aplica las reglas de la especificación directamente a los ficheros de
data/inbox/, sin usar el código ni el SQL del proyecto, para que sirva de
referencia independiente. No escribe nada y no lee deliveries/.

Usa siempre las carpetas de los días 1 a 7 de septiembre de 2026: si llegan más
días, las cifras de la especificación siguen siendo reproducibles.
"""

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
INBOX = ROOT / "data" / "inbox"
FX_FILE = ROOT / "data" / "reference" / "fx_rates.csv"
FIRST_DAY, LAST_DAY = "2026-09-01", "2026-09-07"

MADRID = ZoneInfo("Europe/Madrid")
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
AMOUNT_LIMIT = Decimal("1000000000000")

METRICS_HEADER = ("metric_date,customer_id,country,orders_count,gross_amount,"
                  "refunded_amount,net_amount,refunds_count,last_purchase_date")
REJECTED_HEADER = "source,record_id,reason,day,amount,currency"

COLUMNS = {
    "orders": ["order_id", "customer_id", "created_at", "updated_at", "status", "currency",
               "total_amount"],
    "customers": ["customer_id", "name", "country", "signup_date"],
    "payments": ["payment_id", "order_id", "paid_at", "method", "status", "amount"],
}
REFUND_FIELDS = ["refund_id", "order_id", "refunded_at", "amount", "currency"]


# --- Lectura ---------------------------------------------------------------

def is_incomplete(row):
    """¿Le falta a una devolución algún campo obligatorio? (KIV-102, R28)"""
    others = set(REFUND_FIELDS) - {"amount"}
    return not others <= set(row) or not {"amount", "refund_amount"} & set(row)


def read_rows(source, content):
    """Filas de un fichero. ValueError si no se puede leer entero (R24)."""
    text = content.decode("utf-8-sig")  # sin BOM (P21); UnicodeDecodeError es un ValueError
    if source == "refunds":
        rows = json.loads(text, parse_float=Decimal)  # JSONDecodeError también
        if not isinstance(rows, list):
            raise ValueError("no es una lista")
        if not all(isinstance(row, dict) for row in rows):  # P11
            raise ValueError("hay elementos que no son objetos")
        # Un campo ausente es un valor ausente: el registro se rechaza con su motivo (R15).
        return [{**dict.fromkeys(REFUND_FIELDS), **row, "_incomplete": is_incomplete(row)}
                for row in rows]
    reader = csv.DictReader(text.splitlines())
    if not set(COLUMNS[source]) <= set(reader.fieldnames or []):
        raise ValueError("faltan columnas")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("hay una fila con campos de más o de menos")  # R24, P18 y P24
    return rows


def read_inbox(last_day=LAST_DAY, broken=(), missing=()):
    """Todas las filas de cada fuente, con su carpeta de origen en `_day`.

    `broken` simula ficheros cortados a la mitad y `missing`, ficheros que no
    han llegado; no modifican los reales.
    """
    data = {"orders": [], "customers": [], "payments": [], "refunds": [], "unreadable": []}
    for folder in sorted(p for p in INBOX.iterdir() if p.is_dir()):
        if not FIRST_DAY <= folder.name <= last_day:
            continue
        for source in ("orders", "customers", "payments", "refunds"):
            path = folder / (f"{source}.json" if source == "refunds" else f"{source}.csv")
            name = f"{folder.name}/{path.name}"
            if name in missing or not path.exists():
                if source != "refunds":  # solo refunds.json puede faltar (R10)
                    data["unreadable"].append(name)
                continue
            content = path.read_bytes()
            if name in broken:
                content = content[:len(content) // 2]
            try:
                rows = read_rows(source, content)
            except ValueError:
                data["unreadable"].append(name)  # no se usa ninguna fila suya
                continue
            data[source] += [{**row, "_day": folder.name} for row in rows]
    return data


def read_rates():
    with open(FX_FILE, encoding="utf-8", newline="") as fh:
        return {row["currency"]: Decimal(row["rate_to_eur"]) for row in csv.DictReader(fh)}


# --- Conversión de valores: None si el valor es imposible ------------------

def parse_time(text):
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        if moment.tzinfo:
            moment.astimezone(MADRID)  # si no tiene día de Madrid, no sirve (R4, R15)
    except (ValueError, OverflowError):
        return None
    return moment if moment.tzinfo else None


def parse_amount(value, source):
    """Un pedido puede valer cero (cupón del 100 %); una devolución, no (P6).

    Desde un billón, el importe es imposible (P12)."""
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if (not amount.is_finite() or not 0 <= amount < AMOUNT_LIMIT
            or (amount == 0 and source == "refunds")):
        return None
    return amount


def madrid_day(text):
    return parse_time(text).astimezone(MADRID).date().isoformat()


def to_eur(amount, currency, rates):
    """Convierte y redondea un solo registro (C4)."""
    return (amount * rates[currency]).quantize(CENT, ROUND_HALF_UP)


# --- Reglas de la especificación -------------------------------------------

def own_problem(row, source, date_field, amount_field, rates):
    """Primer problema de datos del propio registro, o None (B8)."""
    if parse_time(row[date_field]) is None:
        return "invalid_date"
    if parse_amount(row[amount_field], source) is None:
        return "invalid_amount"
    if row["currency"] not in rates:
        return "unknown_currency"
    return None


def reject(rejected, source, record_id, reason, row, amount_field):
    amount, original = parse_amount(row[amount_field], source), row[amount_field]
    shown = "" if original is None else str(original)
    if amount is not None and amount == amount.quantize(CENT):  # con más decimales, como llegó
        shown = f"{amount:.2f}"
    rejected.append((source, record_id or "", reason, row["_day"], shown, row["currency"] or ""))


def last_countries(customers):
    """Último país no vacío de cada cliente (C1, C2)."""
    countries = {}
    for row in customers:  # ya vienen por carpeta y posición
        if row["country"]:
            countries[row["customer_id"]] = row["country"]
    return countries


def classify_orders(data, rates, rejected):
    """Devuelve las ventas y el motivo por el que cada otro pedido no lo es."""
    captured = {p["order_id"] for p in data["payments"] if p["status"] == "captured"}
    versions = defaultdict(list)
    for row in data["orders"]:
        if row["order_id"]:
            versions[row["order_id"]].append(row)
        else:
            reject(rejected, "orders", "", "missing_id", row, "total_amount")

    sales, not_sales = {}, {}
    for order_id, rows in versions.items():
        if any(parse_time(row["updated_at"]) is None for row in rows):
            # No se puede saber cuál es la última versión.
            reject(rejected, "orders", order_id, "invalid_date", rows[-1], "total_amount")
            not_sales[order_id] = "order_rejected"
            continue
        # Con el mismo updated_at gana la última recibida.
        _, last = max(enumerate(rows), key=lambda x: (parse_time(x[1]["updated_at"]), x[0]))
        if last["status"] == "cancelled":
            not_sales[order_id] = "order_cancelled"
        elif order_id not in captured:
            not_sales[order_id] = "order_not_paid"
        elif problem := own_problem(last, "orders", "created_at", "total_amount", rates):
            reject(rejected, "orders", order_id, problem, last, "total_amount")
            not_sales[order_id] = "order_rejected"
        else:
            amount = parse_amount(last["total_amount"], "orders")
            sales[order_id] = {
                "customer": last["customer_id"] or "UNKNOWN",
                "created": parse_time(last["created_at"]),
                "day": madrid_day(last["created_at"]),
                "amount": amount,
                "currency": last["currency"],
                "eur": to_eur(amount, last["currency"], rates),
            }
    return sales, not_sales


def classify_refunds(data, sales, not_sales, rates, rejected):
    """Devuelve las devoluciones aceptadas y cuántas únicas se han recibido."""
    unique, total = {}, 0
    for row in data["refunds"]:
        if row["refund_id"]:
            unique[row["refund_id"]] = row  # gana la carpeta más reciente (B6)
        else:
            total += 1
            reject(rejected, "refunds", "", "missing_id", row, "amount")
    total += len(unique)

    candidates = []
    for refund_id, row in unique.items():
        order = sales.get(row["order_id"])
        reason = own_problem(row, "refunds", "refunded_at", "amount", rates)
        if reason is None and order is None:
            reason = not_sales.get(row["order_id"], "order_not_found")
        if reason is None and row["currency"] != order["currency"]:
            reason = "currency_mismatch"
        if reason is None and parse_time(row["refunded_at"]) < order["created"]:
            reason = "refund_before_order"
        if reason:
            reject(rejected, "refunds", refund_id, reason, row, "amount")
        else:
            candidates.append((parse_time(row["refunded_at"]), refund_id, row))

    # B2: por orden, cada una entra solo si cabe en lo que queda del pedido.
    # Se compara en la moneda del pedido: el redondeo a EUR no interviene.
    accepted, used = [], defaultdict(Decimal)
    for _, refund_id, row in sorted(candidates, key=lambda c: c[:2]):
        order, amount = sales[row["order_id"]], parse_amount(row["amount"], "refunds")
        if used[row["order_id"]] + amount > order["amount"]:
            reject(rejected, "refunds", refund_id, "exceeds_order_amount", row, "amount")
            continue
        used[row["order_id"]] += amount
        accepted.append({"id": refund_id, "order": row["order_id"], "amount": amount,
                         "customer": order["customer"], "day": madrid_day(row["refunded_at"]),
                         "eur": to_eur(amount, row["currency"], rates)})
    return accepted, total


def calculate(data, rates):
    """Todas las salidas esperadas para unos datos de entrada."""
    rejected = []
    sales, not_sales = classify_orders(data, rates, rejected)
    refunds, refunds_received = classify_refunds(data, sales, not_sales, rates, rejected)
    countries = last_countries(data["customers"])

    metrics = {}  # (día, cliente) -> cifras
    empty = {"orders": 0, "gross": ZERO, "refunded": ZERO, "refunds": 0}
    daily = defaultdict(lambda: [0, ZERO])  # (día, país) -> [ventas, bruto]
    top = defaultdict(lambda: [0, ZERO])  # cliente -> [ventas, bruto]
    purchases = defaultdict(set)
    for sale in sales.values():
        row = metrics.setdefault((sale["day"], sale["customer"]), dict(empty))
        row["orders"] += 1
        row["gross"] += sale["eur"]
        purchases[sale["customer"]].add(sale["day"])
        for group in (daily[sale["day"], countries.get(sale["customer"], "UNKNOWN")],
                      top[sale["customer"]]):
            group[0] += 1
            group[1] += sale["eur"]
    for refund in refunds:
        row = metrics.setdefault((refund["day"], refund["customer"]), dict(empty))
        row["refunds"] += 1
        row["refunded"] += refund["eur"]
    for (day, customer), row in metrics.items():
        row["country"] = countries.get(customer, "UNKNOWN")
        row["net"] = row["gross"] - row["refunded"]
        row["last"] = max(d for d in purchases[customer] if d <= day)

    return {"metrics": dict(sorted(metrics.items())), "rejected": sorted(rejected),
            "daily": dict(sorted(daily.items())), "sales": sales, "refunds": refunds,
            "refunds_received": refunds_received, "unreadable": data.get("unreadable", []),
            "incomplete": sum(row.get("_incomplete", False) for row in data["refunds"]),
            "top": sorted(top.items(), key=lambda t: (-t[1][1], t[0]))[:10]}


def quality_checks(result):
    """Controles D6 sobre el resultado final (D4), ficheros ilegibles (P8) y campos
    obligatorios (KIV-102, R28)."""
    metrics, sales = result["metrics"], result["sales"]
    refunded = defaultdict(Decimal)
    for refund in result["refunds"]:
        refunded[refund["order"]] += refund["amount"]
    lines = metric_lines(result)
    gross_metrics = sum(row["gross"] for row in metrics.values())
    gross_daily = sum(gross for _, gross in result["daily"].values())
    rejected = sum(1 for row in result["rejected"] if row[0] == "refunds")
    failed = {
        "net_equals_gross_minus_refunded":
            sum(r["net"] != r["gross"] - r["refunded"] for r in metrics.values()),
        "refunds_within_order_amount":
            sum(total > sales[order]["amount"] for order, total in refunded.items()),
        "one_row_per_customer_and_day":
            len(lines) - len({tuple(line.split(",")[:2]) for line in lines}),
        "gross_matches_daily_sales": int(gross_metrics != gross_daily),
        "all_refunds_used_or_rejected":
            abs(result["refunds_received"] - len(result["refunds"]) - rejected),
        "all_input_files_readable": len(result["unreadable"]),
        "all_refunds_have_required_fields": result["incomplete"],
    }
    return [{"name": n, "passed": f == 0, "failed_records": f} for n, f in failed.items()]


# --- Impresión -------------------------------------------------------------

def metric_lines(result, customer=None, days=None):
    return [f"{day},{who},{r['country']},{r['orders']},{r['gross']},{r['refunded']},"
            f"{r['net']},{r['refunds']},{r['last']}"
            for (day, who), r in result["metrics"].items()
            if customer in (None, who) and (days is None or day in days)]


def rejected_lines(result, ids=None):
    return [",".join(row) for row in result["rejected"] if ids is None or row[1] in ids]


def show(title, *blocks):
    print(f"\n## {title}")
    for block in blocks:
        for line in block or ["(ninguna fila)"]:
            print(line)


def real_scenarios(result):
    def rows(customer, *days):
        return metric_lines(result, customer, [f"2026-09-{d:02}" for d in days])

    def rejects(*ids):
        return rejected_lines(result, ids)

    print(f"daily_customer_metrics: {METRICS_HEADER}")
    print(f"rejected: {REJECTED_HEADER}")
    show("E1 Varias devoluciones: K-10068 (C011)", rows("C011", 3, 4, 6))
    show("E2 Exceso: K-10148 (C022)", rows("C022", 4, 5, 7), rejects("R-1004", "R-1009"))
    show("E3 Pedido modificado: K-10151 (C010)", rows("C010", 4))
    show("E4 Pago dividido: K-10145 (C018) y K-10146 (C006)", rows("C018", 4), rows("C006", 6))
    show("E5 Devolución sin pedido: R-1003", rejects("R-1003"))
    show("E6 Pedido cancelado: R-1005, K-10149 (C014), días 4 y 5",
         rows("C014", 4), rows("C014", 5), rejects("R-1005", "K-10149"))
    show("E7 Devolución repetida: R-1006 (C028)", rows("C028", 5, 6), rejects("R-1006"))
    show("E8 Devolución de madrugada: R-1008 (C020)", rows("C020", 5, 6, 7))
    show("E9 Cliente modificado: C005", rows("C005", 5))
    show("E10 Cliente sin país: C032", rows("C032", 4, 5, 7))
    show("E11 Devolución total en GBP: K-10153 (C025)", rows("C025", 6, 7))
    show("E12 Pedido sin cobrar: K-10062 (C024)", rows("C024", 2), rejects("K-10062"))
    show("E13 Pedido repetido: K-10156 (C017)", rows("C017", 6), rejects("K-10156"))
    show("E14 Compras de madrugada: K-10143 (C002) y K-10144 (C027)",
         rows("C002", 4, 5), rows("C027", 6, 7))
    show("E15 rejected.csv completo", rejected_lines(result))

    per_day = defaultdict(lambda: [0, ZERO])
    for (day, _), (count, gross) in result["daily"].items():
        per_day[day][0] += count
        per_day[day][1] += gross
    show("E16 daily_sales: ventas y bruto por día, y total",
         [f"{day}: {n} ventas, {gross}" for day, (n, gross) in per_day.items()],
         [f"TOTAL: {sum(n for n, _ in per_day.values())} ventas, "
          f"{sum(g for _, g in per_day.values())}, {len(result['daily'])} filas"])

    shown = [("2026-09-01", "ES"), ("2026-09-01", "UNKNOWN"), ("2026-09-02", "ES"),
             ("2026-09-03", "GB")]
    show("E17 daily_sales, filas concretas: sales_date,country,orders_count,gross_amount",
         [f"{day},{country},{n},{gross}" for (day, country), (n, gross)
          in result["daily"].items() if (day, country) in shown])

    values = result["metrics"].values()
    show("E18 daily_customer_metrics: totales",
         [f"filas: {len(values)}",
          f"filas sin compras: {sum(r['orders'] == 0 for r in values)}",
          f"filas con neto negativo: {sum(r['net'] < 0 for r in values)}",
          f"orders_count: {sum(r['orders'] for r in values)}",
          f"gross_amount: {sum(r['gross'] for r in values)}",
          f"refunded_amount: {sum(r['refunded'] for r in values)}",
          f"net_amount: {sum(r['net'] for r in values)}",
          f"refunds_count: {sum(r['refunds'] for r in values)}",
          f"devoluciones únicas recibidas: {result['refunds_received']}",
          "devoluciones en días 1 a 3 (sin refunds.json): "
          f"{sum(r['refunds'] for (d, _), r in result['metrics'].items() if d <= '2026-09-03')}"])
    show("E19 quality_report.json", [json.dumps(c) for c in quality_checks(result)])
    show("E20 top_customers: customer_id,orders_count,gross_amount",
         [f"{who},{n},{gross}" for who, (n, gross) in result["top"]])


def closed_days(rates, final):
    """¿Qué filas ya publicadas el día 4 cambian al recibir los días 5 a 7?"""
    before = set(metric_lines(calculate(read_inbox("2026-09-04"), rates)))
    before = {line for line in before if line[:10] <= "2026-09-04"}
    after = {line for line in metric_lines(final) if line[:10] <= "2026-09-04"}
    show("E21 Filas hasta el día 4 que cambian al recibir los días 5 a 7",
         [f"antes:   {line}" for line in sorted(before - after)],
         [f"después: {line}" for line in sorted(after - before)])


def unreadable_files(rates):
    """Datos reales con un fichero cortado a la mitad (E22) o ausente (E23)."""
    def totals(result):
        values = result["metrics"].values()
        return [f"ficheros ilegibles: {', '.join(result['unreadable'])}",
                f"orders_count: {sum(r['orders'] for r in values)}",
                f"gross_amount: {sum(r['gross'] for r in values)}",
                f"refunded_amount: {sum(r['refunded'] for r in values)}",
                f"net_amount: {sum(r['net'] for r in values)}",
                f"refunds_count: {sum(r['refunds'] for r in values)}"]

    result = calculate(read_inbox(broken=["2026-09-05/refunds.json"]), rates)
    show("E22 Fichero ilegible: 2026-09-05/refunds.json", totals(result),
         metric_lines(result, "C028", ["2026-09-05"]),
         metric_lines(result, "C022", ["2026-09-05", "2026-09-07"]),
         rejected_lines(result), [json.dumps(c) for c in quality_checks(result)])
    result = calculate(read_inbox(missing=["2026-09-05/payments.csv"]), rates)
    show("E23 Fichero ausente: 2026-09-05/payments.csv", totals(result),
         rejected_lines(result), [json.dumps(c) for c in quality_checks(result)])


# --- Casos sintéticos: reglas que los datos reales no activan --------------

def order(order_id, customer, created, amount="10.00", currency="EUR", updated=None,
          folder=None):
    return {"order_id": order_id, "customer_id": customer, "created_at": created,
            "updated_at": updated or created, "status": "confirmed", "currency": currency,
            "total_amount": amount, "_day": folder or created[:10]}


def refund(refund_id, order_id, at, amount, currency="EUR", folder=None):
    return {"refund_id": refund_id, "order_id": order_id, "refunded_at": at,
            "amount": amount, "currency": currency, "_day": folder or at[:10]}


def synthetic(title, rates, orders, refunds=(), countries=("ES",), paid=None,
              payment_status=None):
    """Los pedidos tienen un pago `captured` por su importe, salvo que `paid` dé
    otro importe o `payment_status` otro estado. C1 recibe `countries` en orden."""
    data = {"orders": orders, "refunds": list(refunds),
            "customers": [{"customer_id": "C1", "country": c} for c in countries],
            "payments": [{"order_id": o["order_id"],
                          "status": (payment_status or {}).get(o["order_id"], "captured"),
                          "amount": (paid or {}).get(o["order_id"], o["total_amount"])}
                         for o in orders]}
    result = calculate(data, rates)
    show(title, ["metrics:"], metric_lines(result), ["rejected:"], rejected_lines(result))


def synthetic_scenarios(rates):
    noon = "2026-12-15T12:00:00Z"
    synthetic("E24 Invierno (UTC+1): 22:30Z no cambia de día, 23:30Z sí", rates,
              [order("K1", "C1", "2026-12-15T22:30:00Z"),
               order("K2", "C1", "2026-12-15T23:30:00Z")],
              [refund("R1", "K1", "2026-12-16T22:30:00Z", 4),
               refund("R2", "K2", "2026-12-16T23:30:00Z", 3)])
    synthetic("E25 Tras un exceso, una devolución posterior que cabe se acepta", rates,
              [order("K1", "C1", noon)],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 6),
               refund("R2", "K1", "2026-12-16T11:00:00Z", 5),
               refund("R3", "K1", "2026-12-16T12:00:00Z", 4)])
    synthetic("E26 Moneda desconocida: se rechazan el pedido y su devolución", rates,
              [order("K1", "C1", noon, "1000", "JPY")],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5, "EUR")])
    synthetic("E27 Devolución en otra moneda y devolución anterior al pedido", rates,
              [order("K1", "C1", noon)],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5, "USD"),
               refund("R2", "K1", "2026-12-14T10:00:00Z", 5)])
    synthetic("E28 Importes y fechas imposibles", rates,
              [order("K1", "C1", noon), order("K2", "C1", noon, "")],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", None),
               refund("R2", "K1", "2026-12-16T10:00:00Z", -5),
               refund("R3", "K1", "ayer", 5, folder="2026-12-16"),
               refund("R4", "K2", "2026-12-16T10:00:00Z", 5)])
    synthetic("E29 Cliente inexistente: cuenta en UNKNOWN", rates, [order("K1", "C9", noon)])
    synthetic("E30 País: cambia de ES a FR y después llega vacío", rates,
              [order("K1", "C1", noon)], countries=("ES", "FR", ""))
    synthetic("E31 Mismo refund_id con otro importe: gana la carpeta más reciente", rates,
              [order("K1", "C1", noon)],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5),
               refund("R1", "K1", "2026-12-16T10:00:00Z", 7, folder="2026-12-17")])
    synthetic("E32 Importes cero y negativos", rates,
              [order("K1", "C1", noon, "0.00"), order("K2", "C1", noon),
               order("K3", "C1", noon, "-10.00")],
              [refund("R1", "K2", "2026-12-16T10:00:00Z", 0)])
    synthetic("E33 Identificadores ausentes", rates,
              [order("K1", "", noon), order("", "C1", noon, "20.00")],
              [refund(None, "K1", "2026-12-16T10:00:00Z", 5)])
    synthetic("E34 Devolución de un pedido no cobrado", rates,
              [order("K1", "C1", noon)],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5)], payment_status={"K1": "failed"})
    synthetic("E35 Dos versiones con el mismo updated_at: gana la última recibida", rates,
              [order("K1", "C1", noon), order("K1", "C1", noon, "8.00")])
    later = {"updated": "2026-12-16T09:00:00Z", "folder": "2026-12-16"}
    synthetic("E36 Una versión válida seguida de otra imposible", rates,
              [order("K1", "C1", noon), order("K1", "C1", noon, "-8.00", **later),
               order("K2", "C1", noon),
               order("K2", "C1", noon, "9.00", updated="ayer", folder="2026-12-16"),
               order("K3", "C1", noon)],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5)])
    synthetic("E37 Pedido de 10.00 con solo 4.00 cobrados", rates,
              [order("K1", "C1", noon)], paid={"K1": "4.00"})
    synthetic("E38 Estados desconocidos en un pedido (K1) y en un pago (K2)", rates,
              [{**order("K1", "C1", noon), "status": "on_hold"},
               order("K2", "C1", noon, "20.00"), order("K3", "C1", noon, "30.00")],
              [refund("R1", "K1", "2026-12-16T10:00:00Z", 5)],
              payment_status={"K2": "pending"})


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rates = read_rates()
    result = calculate(read_inbox(), rates)
    print(f"Datos reales: carpetas {FIRST_DAY} a {LAST_DAY}")
    real_scenarios(result)
    closed_days(rates, result)
    unreadable_files(rates)
    print("\nDatos sintéticos: reglas que los datos reales no activan")
    synthetic_scenarios(rates)
    return 0


if __name__ == "__main__":
    sys.exit(main())
