"""Decide which refunds count (docs/specs/KIV-101/spec.md, R6 to R9, R13 and R15;
KIV-102/spec.md, R25 and R26).

Runs after sql/staging.sql. The accepted ones go to `accepted_refunds`; every other one is
added to `rejected`, with the first reason of R15 that applies.
"""

from collections import defaultdict
from decimal import Decimal

from kivora.values import (instant, madrid_day, parse_amount, same_amount, show_amount,
                           to_cents)


def _last_copies(conn):
    """The refunds without id, and the last copy received of each of the others.

    Each one with a single amount, from the field that brings a value, and whether both
    fields bring one and they differ (KIV-102, R25 and R26).
    """
    without_id, last = [], {}
    for refund_id, order_id, refunded_at, amount, refund_amount, currency, day in conn.execute(
            "SELECT refund_id, order_id, refunded_at, amount, refund_amount, currency, _day "
            "FROM raw_refunds ORDER BY _day, _row"):
        # They are texts: null and "" are not a value, but "0" is.
        conflict = bool(amount and refund_amount) and not same_amount(amount, refund_amount)
        fields = (order_id, refunded_at, refund_amount or amount, currency, day, conflict)
        if refund_id:
            last[refund_id] = (refund_id, *fields)
        else:
            without_id.append(("", *fields))
    return without_id, list(last.values())


def _problem(refund, sales, not_sales, rates):
    """First reason to reject a refund by itself, without looking at the other ones."""
    refund_id, order_id, refunded_at, amount, currency, _, conflict = refund
    if not refund_id:
        return "missing_id"
    if instant(refunded_at) is None:
        return "invalid_date"
    if conflict:
        return "amount_conflict"
    if parse_amount(amount, allow_zero=False) is None:
        return "invalid_amount"
    if currency not in rates:
        return "unknown_currency"
    if order_id not in sales:
        return not_sales.get(order_id, "order_not_found")
    _, created, _, order_currency = sales[order_id]
    if currency != order_currency:
        return "currency_mismatch"
    if instant(refunded_at) < created:
        return "refund_before_order"
    return None


def classify(conn):
    """Create `accepted_refunds` and add the refunds that cannot be used to `rejected`."""
    sales = {order_id: sale for order_id, *sale in conn.execute(
        "SELECT order_id, customer_id, created, amount, currency FROM sales")}
    not_sales = dict(conn.execute("SELECT order_id, reason FROM order_status"))
    rates = dict(conn.execute("SELECT currency, rate_to_eur FROM ref_fx_rates"))

    without_id, unique = _last_copies(conn)
    candidates, rejected = [], []
    for refund in without_id + unique:
        reason = _problem(refund, sales, not_sales, rates)
        if reason:
            rejected.append((refund, reason))
        else:
            candidates.append(refund)

    # Each refund is accepted if it fits in what is left of its order. In the currency of
    # the order: rounding each one to EUR could add up to more than the order.
    accepted, used = [], defaultdict(Decimal)
    for refund in sorted(candidates, key=lambda r: (instant(r[2]), r[0])):
        refund_id, order_id, refunded_at, amount, currency, _, _ = refund
        customer_id, _, order_amount, _ = sales[order_id]
        value = parse_amount(amount, allow_zero=False)
        if used[order_id] + value > Decimal(order_amount):
            rejected.append((refund, "exceeds_order_amount"))
            continue
        used[order_id] += value
        accepted.append((refund_id, order_id, customer_id, madrid_day(refunded_at), amount,
                         currency, to_cents(amount, rates[currency])))

    conn.execute("DROP TABLE IF EXISTS accepted_refunds")
    conn.execute("CREATE TABLE accepted_refunds (refund_id TEXT, order_id TEXT, "
                 "customer_id TEXT, refund_day TEXT, amount TEXT, currency TEXT, "
                 "refund_cents INTEGER)")
    conn.executemany("INSERT INTO accepted_refunds VALUES (?, ?, ?, ?, ?, ?, ?)", accepted)
    conn.executemany(
        "INSERT INTO rejected (source, record_id, reason, day, amount, currency) "
        "VALUES ('refunds', ?, ?, ?, ?, ?)",
        [(refund_id, reason, day, show_amount(amount, allow_zero=False), currency or "")
         for (refund_id, _, _, amount, currency, day, _), reason in rejected])
    conn.commit()
