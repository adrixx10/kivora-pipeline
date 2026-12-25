"""Dates, amounts and conversion to EUR, from the original text of the raw_* tables.

An impossible value gives None, never an exception: the record is rejected and the rest
is processed. `register` makes the same rules available in SQL.
"""

from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
# Far above any real order, and its cents (and their sums) fit in a SQLite integer.
AMOUNT_LIMIT = Decimal("1000000000000")


def _madrid_time(text):
    try:
        moment = datetime.fromisoformat(text or "")
        # Without a time zone there is no way to know which moment it is.
        return moment.astimezone(MADRID) if moment.tzinfo else None
    except (ValueError, OverflowError):
        return None


def instant(text):
    """Microseconds since 1970: moments are compared with it, not with their text."""
    moment = _madrid_time(text)
    return None if moment is None else (moment - EPOCH) // timedelta(microseconds=1)


def madrid_day(text):
    """Calendar day in Madrid, as YYYY-MM-DD."""
    moment = _madrid_time(text)
    return None if moment is None else moment.date().isoformat()


def parse_amount(text, *, allow_zero):
    """Exact amount. An order can be worth zero (a 100 % coupon); a refund cannot."""
    try:
        amount = Decimal(text or "")
    except InvalidOperation:
        return None
    if not amount.is_finite() or not 0 <= amount < AMOUNT_LIMIT:
        return None
    return amount if amount or allow_zero else None


def show_amount(text, *, allow_zero):
    """Amount for rejected.csv: two decimals, or as it came if it is not valid or has more."""
    amount = parse_amount(text, allow_zero=allow_zero)
    if amount is None:
        return text or ""
    shown = f"{amount:.2f}"
    return shown if Decimal(shown) == amount else text


def same_amount(first, second):
    """The same number, even if written differently, or the same text (KIV-102, R26)."""
    if first == second:
        return True
    try:
        first, second = Decimal(first), Decimal(second)
    except InvalidOperation:
        return False
    return first.is_finite() and second.is_finite() and first == second


def to_cents(amount, rate):
    """EUR cents of an amount, rounded half up. None without a rate or a valid amount."""
    amount = parse_amount(amount, allow_zero=True)
    if amount is None or rate is None:
        return None
    return int((amount * Decimal(rate) * 100).quantize(Decimal(1), ROUND_HALF_UP))


def register(conn):
    """The functions for SQL, where allow_zero is a second argument: 0 or 1."""
    functions = {
        "instant": (1, instant),
        "madrid_day": (1, madrid_day),
        "is_amount": (2, lambda text, zero: parse_amount(text, allow_zero=zero) is not None),
        "show_amount": (2, lambda text, zero: show_amount(text, allow_zero=zero)),
        "to_cents": (2, to_cents),
    }
    for name, (arguments, function) in functions.items():
        conn.create_function(name, arguments, function, deterministic=True)
