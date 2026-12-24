"""Quality checks (docs/specs/KIV-101/spec.md, R16, R17 and R24; KIV-102/spec.md, R28).

The first five read the final tables, not the intermediate steps, so a mistake anywhere in
the pipeline shows up here. The last two are about the input. A failed check is reported,
but it does not stop the pipeline.
"""

import json
from collections import Counter, defaultdict
from decimal import Decimal


def _wrong_net(conn):
    """Rows whose net is not gross minus refunded."""
    return sum(Decimal(net) != Decimal(gross) - Decimal(refunded)
               for gross, refunded, net in conn.execute(
                   "SELECT gross_amount, refunded_amount, net_amount FROM daily_customer_metrics"))


def _orders_over_refunded(conn):
    """Orders with more refunded than their amount, in their currency."""
    amounts = {order_id: Decimal(amount) for order_id, amount in conn.execute(
        "SELECT order_id, amount FROM sales")}
    refunded = defaultdict(Decimal)
    for order_id, amount in conn.execute("SELECT order_id, amount FROM accepted_refunds"):
        refunded[order_id] += Decimal(amount)
    # Nothing can be refunded of an order that is not a sale.
    return sum(total > amounts.get(order_id, 0) for order_id, total in refunded.items())


def _repeated_rows(conn):
    """Rows left over, if there should be one per customer and day."""
    return conn.execute(
        "SELECT COALESCE(SUM(copies - 1), 0) FROM (SELECT COUNT(*) AS copies "
        "FROM daily_customer_metrics GROUP BY metric_date, customer_id)").fetchone()[0]


def _different_gross(conn):
    """1 if the total gross amount is not the one in daily_sales."""
    metrics, daily = (
        sum(Decimal(gross) for (gross,) in conn.execute(f"SELECT gross_amount FROM {table}"))
        for table in ("daily_customer_metrics", "daily_sales"))
    return int(metrics != daily)


def _lost_or_repeated_refunds(conn):
    """Differences between the refunds received and the ones used or rejected.

    Compared one by one (P17): with the totals, a lost refund and a repeated one would
    cancel out. Copies of a `refund_id` are one refund; each one without id is another.
    """
    received = Counter()
    for refund_id, copies in conn.execute(
            "SELECT COALESCE(refund_id, ''), COUNT(*) FROM raw_refunds GROUP BY 1"):
        received[refund_id] = 1 if refund_id else copies
    final = Counter(refund_id for (refund_id,) in conn.execute(
        "SELECT refund_id FROM accepted_refunds "
        "UNION ALL SELECT record_id FROM rejected WHERE source = 'refunds'"))
    return ((received - final) + (final - received)).total()


def _unreadable_files(conn):
    return conn.execute("SELECT COUNT(*) FROM unreadable_files").fetchone()[0]


def _incomplete_refunds(conn):
    """Refunds received without a required field: the shop may have changed the format."""
    return conn.execute("SELECT COUNT(*) FROM incomplete_refunds").fetchone()[0]


# In the order of R16, as changed by KIV-102.
CHECKS = {
    "net_equals_gross_minus_refunded": _wrong_net,
    "refunds_within_order_amount": _orders_over_refunded,
    "one_row_per_customer_and_day": _repeated_rows,
    "gross_matches_daily_sales": _different_gross,
    "all_refunds_used_or_rejected": _lost_or_repeated_refunds,
    "all_input_files_readable": _unreadable_files,
    "all_refunds_have_required_fields": _incomplete_refunds,
}


def checks(conn):
    results = {name: count(conn) for name, count in CHECKS.items()}
    return [{"name": name, "passed": failed == 0, "failed_records": failed}
            for name, failed in results.items()]


def write_report(conn, path):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"checks": checks(conn)}, fh, indent=2)
        fh.write("\n")
