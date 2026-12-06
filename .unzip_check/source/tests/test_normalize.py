"""Unit tests for billdecoder.normalize (pure functions, offline)."""
import pytest

from billdecoder.normalize import (
    clean_tariff,
    parse_amount,
    parse_date,
    parse_load_kw,
    parse_month,
    parse_number,
)

AMOUNTS = [
    ("Rs. 19,964", 19964),
    ("38209CR", -38209),
    ("54770CR", -54770),
    ("Rs 1,017", 1017),
    ("PKR 2,500", 2500),
    ("1,500/-", 1500),
    ("Rs. 1,500/-", 1500),
    ("3,430.24", 3430.24),
    ("2577.00", 2577.0),
    ("-0.53", -0.53),
    ("Rs. -91,877.02", -91877.02),
    ("(1,200)", -1200),
    ("(1,200.50)", -1200.5),
    ("1,200-", -1200),
    ("- 500", -500),
    ("500 CR", -500),
    ("12.5CR", -12.5),
    ("۱۲۳۴", 1234),
    ("٣٠٠٫٥٠", 300.5),
    ("Rs. ۱,۰۰۰", 1000),
    ("٤٥٦", 456),
    ("  250  ", 250),
    ("0", 0),
    ("0.00", 0.0),
    ("-", None),
    ("", None),
    ("   ", None),
    ("N/A", None),
    ("n/a", None),
    (None, None),
    ("39411 / 2", None),
    ("abc", None),
    ("Rs.", None),
    ("1.2.3", None),
]


@pytest.mark.parametrize("raw,expected", AMOUNTS)
def test_parse_amount(raw, expected):
    got = parse_amount(raw)
    assert got == expected
    if expected is not None:
        assert type(got) is type(expected)


def test_parse_amount_never_rounds():
    assert parse_amount("1,234.567") == 1234.567


NUMBERS = [
    ("1,017", 1017),
    ("760.44", 760.44),
    ("0", 0),
    ("۴۵۰", 450),
    ("12,345.0", 12345.0),
    ("-", None),
    (None, None),
    ("N/A", None),
]


@pytest.mark.parametrize("raw,expected", NUMBERS)
def test_parse_number(raw, expected):
    got = parse_number(raw)
    assert got == expected
    if expected is not None:
        assert type(got) is type(expected)


LOADS = [
    ("3 kW", 3),
    ("3.0KW", 3.0),
    ("5", 5),
    ("Sanc Load 10", 10),
    ("1.5 KW", 1.5),
    ("", None),
    (None, None),
    ("kW", None),
]


@pytest.mark.parametrize("raw,expected", LOADS)
def test_parse_load_kw(raw, expected):
    got = parse_load_kw(raw)
    assert got == expected
    if expected is not None:
        assert type(got) is type(expected)


DATES = [
    ("22-SEP-26", "2026-09-22"),
    ("22 Sep 2026", "2026-09-22"),
    ("22/09/2026", "2026-09-22"),
    ("22.09.26", "2026-09-22"),
    ("2026-09-22", "2026-09-22"),
    ("22nd Sep 2026", "2026-09-22"),
    ("07-Apr-2026", "2026-04-07"),
    ("17 JUL 26", "2026-07-17"),
    ("21st Apr 2026", "2026-04-21"),
    ("1st Jan 2026", "2026-01-01"),
    ("3rd March 2026", "2026-03-03"),
    ("05/06/2026", "2026-06-05"),
    ("5/6/26", "2026-06-05"),
    ("29-02-2028", "2028-02-29"),
    ("31 Feb 2026", None),
    ("29/02/2026", None),
    ("32/01/2026", None),
    ("13/13/2026", None),
    ("", None),
    (None, None),
    ("-", None),
    ("garbage", None),
]


@pytest.mark.parametrize("raw,expected", DATES)
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


MONTHS = [
    ("MAR 2026", "2026-03"),
    ("SEP 26", "2026-09"),
    ("Sep-2026", "2026-09"),
    ("09/2026", "2026-09"),
    ("Apr-26", "2026-04"),
    ("JUL 2026", "2026-07"),
    ("Sep25", "2025-09"),
    ("03/26", "2026-03"),
    ("December 2026", "2026-12"),
    ("13/2026", None),
    ("", None),
    (None, None),
    ("xyz", None),
]


@pytest.mark.parametrize("raw,expected", MONTHS)
def test_parse_month(raw, expected):
    assert parse_month(raw) == expected


TARIFFS = [
    ("A-1a(01)", "A-1a(01)"),
    ("A1-R", "A1-R"),
    ("  A-1a(01) \n", "A-1a(01)"),
    ("a-1A", "a-1A"),
    ("", None),
    ("   ", None),
    (None, None),
]


@pytest.mark.parametrize("raw,expected", TARIFFS)
def test_clean_tariff(raw, expected):
    assert clean_tariff(raw) == expected
