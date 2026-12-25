"""Fechas, importes y conversión a euros (KIV-101: R3, R4, R20 y R23).

Las funciones reciben el texto original de las tablas raw_*, o None. Ante un valor
imposible devuelven None, sin excepciones: el registro se rechaza y el resto sigue.
"""

import sqlite3
from contextlib import closing
from decimal import Decimal

import pytest

from kivora import values

# --- Día de Madrid (R4) --------------------------------------------------------


@pytest.mark.parametrize("text, day", [
    ("2026-09-01T21:59:59Z", "2026-09-01"),  # verano: UTC+2
    ("2026-09-01T22:00:00Z", "2026-09-02"),
    ("2026-09-01T22:10:00Z", "2026-09-02"),
    ("2026-12-15T22:30:00Z", "2026-12-15"),  # invierno: UTC+1
    ("2026-12-15T23:30:00Z", "2026-12-16"),
    ("2026-03-28T22:30:00Z", "2026-03-28"),  # cambio de hora: 29 de marzo
    ("2026-03-28T23:30:00Z", "2026-03-29"),
    ("2026-03-29T22:30:00Z", "2026-03-30"),
    ("2026-10-24T22:30:00Z", "2026-10-25"),  # cambio de hora: 25 de octubre
    ("2026-10-25T22:30:00Z", "2026-10-25"),
    ("2026-10-25T23:30:00Z", "2026-10-26"),
    ("2026-12-31T23:30:00Z", "2027-01-01"),
])
def test_day_is_the_one_in_madrid(text, day):
    assert values.madrid_day(text) == day


# --- Instante, para ordenar y comparar --------------------------------------------

def test_instants_are_compared_as_moments_and_not_as_text():
    ten = values.instant("2026-09-01T10:00:00Z")
    assert ten == values.instant("2026-09-01T12:00:00+02:00")
    assert ten < values.instant("2026-09-01T10:00:00.5Z")  # como texto, ".5Z" < "Z"
    assert ten < values.instant("2026-09-01T10:00:01Z")


@pytest.mark.parametrize("text", [
    None, "", "ayer", "2026-13-01T10:00:00Z", "2026-02-30T10:00:00Z", "2026-09-01",
    "2026-09-01T10:00:00",  # sin zona horaria no se sabe qué momento es
    "0001-01-01T00:00:00+14:00", "9999-12-31T23:30:00Z",  # se salen del calendario
])
def test_impossible_date_is_none(text):
    assert values.instant(text) is None
    assert values.madrid_day(text) is None


# --- Importe válido (R2, R15) --------------------------------------------------------

@pytest.mark.parametrize("text, amount", [
    ("10.00", "10.00"), ("5", "5"), ("0.01", "0.01"),
    ("0.1234567890123456789", "0.1234567890123456789"),  # sin pasar por float
    ("999999999999.99", "999999999999.99"),  # el mayor posible (P12)
])
def test_valid_amount_is_an_exact_decimal(text, amount):
    for allow_zero in (True, False):
        assert values.parse_amount(text, allow_zero=allow_zero) == Decimal(amount)


@pytest.mark.parametrize("text", [
    None, "", "doce", "10,00", "true", '{"valor": "x"}', "NaN", "sNaN", "Infinity",
    "-Infinity", "-5", "-0.01",
    "1000000000000", "1e20",  # desmesurado: en céntimos podría no caber en SQLite (P12)
])
def test_impossible_amount_is_none(text):
    for allow_zero in (True, False):
        assert values.parse_amount(text, allow_zero=allow_zero) is None


@pytest.mark.parametrize("text", ["0", "0.00"])
def test_zero_is_valid_for_orders_and_not_for_refunds(text):
    assert values.parse_amount(text, allow_zero=True) == 0
    assert values.parse_amount(text, allow_zero=False) is None


# --- Importe en rejected.csv (R14) ----------------------------------------------------

@pytest.mark.parametrize("text, allow_zero, shown", [
    ("1000", True, "1000.00"),
    ("5.0", False, "5.00"),
    ("999999999999.99", True, "999999999999.99"),
    ("0", True, "0.00"),
    ("1e2", True, "100.00"),
    ("10.0000", False, "10.00"),
    # Es el importe original: no se redondea (P23).
    ("10.004", False, "10.004"),
    ("10.005", True, "10.005"),
    ("0.001", False, "0.001"),
    ("0", False, "0"),  # imposible en una devolución: como llegó
    ("-5", True, "-5"),
    ("doce", True, "doce"),
    ("", True, ""),
    (None, False, ""),
])
def test_amount_is_shown_with_two_decimals_or_as_it_came(text, allow_zero, shown):
    assert values.show_amount(text, allow_zero=allow_zero) == shown


# --- Dos importes de la misma devolución (KIV-102: R26, Q1) ------------------------------

@pytest.mark.parametrize("first, second", [
    ("4", "4"), ("4", "4.00"), ("1e2", "100"), ("0", "0.00"),
    ("-5", "-5.0"),  # imposibles, pero no se contradicen
    ("abc", "abc"), ("NaN", "NaN"), ("sNaN", "sNaN"), ("1e999999", "1e999999"),
])
def test_same_amount_even_if_written_differently(first, second):
    assert values.same_amount(first, second) is True
    assert values.same_amount(second, first) is True


@pytest.mark.parametrize("first, second", [
    ("4", "5"), ("4.00", "4.001"), ("5", "-5"), ("4", "abc"), ("abc", "ABC"),
    ("0.1234567890123456789", "0.1234567890123456788"),  # como float serían iguales
    ("4", "NaN"), ("4", "sNaN"), ("4", "Infinity"), ("4", "1e999999"),
])
def test_different_amounts_are_not_the_same(first, second):
    assert values.same_amount(first, second) is False
    assert values.same_amount(second, first) is False


# --- Conversión a céntimos de euro (R3) ------------------------------------------------

@pytest.mark.parametrize("amount, rate, cents", [
    ("10.00", "1.0", 1000),
    ("0.00", "1.0", 0),
    ("57.33", "1.17", 6708),  # 67.0761
    ("60.00", "0.92", 5520),
    ("0.50", "1.17", 59),     # 0.585: la mitad sube
    ("2.50", "1.17", 293),    # 2.925: al par más cercano daría 2.92
    ("1.005", "1.0", 101),    # como float es 1.00499…
])
def test_conversion_rounds_half_up_to_cents(amount, rate, cents):
    result = values.to_cents(amount, rate)
    assert result == cents
    assert type(result) is int


@pytest.mark.parametrize("amount, rate", [
    (None, "1.0"), ("doce", "1.0"), ("-5", "1.0"), ("1e20", "1.0"),
    ("10.00", None),  # moneda sin tipo de cambio
])
def test_conversion_of_an_impossible_value_is_none(amount, rate):
    assert values.to_cents(amount, rate) is None


# --- Las mismas funciones en SQL -----------------------------------------------------

@pytest.mark.parametrize("expression, expected", [
    ("madrid_day('2026-09-01T22:10:00Z')", "2026-09-02"),
    ("madrid_day('ayer')", None),
    ("madrid_day(NULL)", None),
    ("instant('2026-09-01T10:00:00Z') = instant('2026-09-01T12:00:00+02:00')", 1),
    ("instant('2026-09-01T10:00:00Z') < instant('2026-09-01T10:00:00.5Z')", 1),
    ("instant('ayer')", None),
    ("is_amount('0.00', 1)", 1),
    ("is_amount('0.00', 0)", 0),
    ("is_amount('-5', 1)", 0),
    ("is_amount(NULL, 1)", 0),
    ("show_amount('1000', 1)", "1000.00"),
    ("show_amount(NULL, 0)", ""),
    ("to_cents('57.33', '1.17')", 6708),
    ("typeof(to_cents('57.33', '1.17'))", "integer"),
    ("to_cents('57.33', NULL)", None),
])
def test_functions_are_available_in_sql(expression, expected):
    with closing(sqlite3.connect(":memory:")) as conn:
        values.register(conn)
        assert conn.execute(f"SELECT {expression}").fetchone()[0] == expected
