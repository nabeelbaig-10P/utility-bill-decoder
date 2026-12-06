import pytest

from billdecoder.qa.calculator import evaluate


@pytest.mark.parametrize("expr,expected", [
    ("1 + 2 * 3", 7),
    ("(1 + 2) * 3", 9),
    ("-5 + 2", -3),
    ("10 / 4", 2.5),
    ("2 ** 3", 8),
    ("round(10 / 3, 2)", 3.33),
    ("abs(-4.5)", 4.5),
    ("min(3, 1, 2)", 1),
    ("max(3, 1, 2)", 3),
    ("sum([1, 2, 3])", 6),
    ("sum((1.5, 2.5))", 4),
    ("1,234 + 1", None),
])
def test_allowed(expr, expected):
    if expected is None:
        with pytest.raises(ValueError):
            evaluate(expr)
        return
    assert evaluate(expr) == pytest.approx(expected)


@pytest.mark.parametrize("expr", [
    "x + 1", "__import__('os')", "(1).real", "'a' * 3", "len([1])", "open('f')", "eval('1')",
    "2 ** 1000", "9 ** 9 ** 9", "1 +", "", "[1, 2]", "lambda: 1", "True", "1 if 1 else 2",
    "round(1, 2, 3, 4)", "abs(x=1)", "sum(1)",
])
def test_rejected(expr):
    with pytest.raises(ValueError):
        evaluate(expr)


def test_division_by_zero_is_value_error():
    with pytest.raises(ValueError):
        evaluate("1 / 0")


def test_returns_float():
    assert isinstance(evaluate("2 + 2"), float)
