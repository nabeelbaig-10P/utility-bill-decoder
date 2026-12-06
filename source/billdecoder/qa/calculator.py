"""Safe arithmetic evaluator (ast only). Numbers, + - * / **, unary minus, parentheses,
and the functions round, abs, min, max, sum. Anything else raises ValueError."""
from __future__ import annotations

import ast
import operator
from typing import Any

MAX_EXPONENT = 10
MAX_LENGTH = 300
MAX_ABS = 1e15

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow}
_FUNCS = {"round": round, "abs": abs, "min": min, "max": max, "sum": sum}


def _num(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("only numbers are allowed")
    if abs(v) > MAX_ABS:
        raise ValueError("number too large")
    return v


def _eval(node: ast.AST, in_call: bool = False) -> Any:
    if isinstance(node, ast.Constant):
        return _num(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _num(_eval(node.operand))
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _num(_eval(node.left)), _num(_eval(node.right))
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ValueError("exponent too large")
        try:
            return _num(_BIN[type(node.op)](left, right))
        except ZeroDivisionError as e:
            raise ValueError("division by zero") from e
        except OverflowError as e:
            raise ValueError("number too large") from e
    if isinstance(node, (ast.List, ast.Tuple)) and in_call:
        return [_num(_eval(e)) for e in node.elts]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        if node.keywords or len(node.args) > 8:
            raise ValueError("unsupported call")
        args = [_eval(a, True) for a in node.args]
        name = node.func.id
        try:
            if name == "round" and not (1 <= len(args) <= 2 and all(isinstance(a, (int, float)) for a in args)):
                raise ValueError("bad round arguments")
            if name == "abs" and not (len(args) == 1 and isinstance(args[0], (int, float))):
                raise ValueError("bad abs arguments")
            if name == "sum" and not (len(args) == 1 and isinstance(args[0], list)):
                raise ValueError("sum needs a list")
            if name in ("min", "max"):
                args = [x for a in args for x in (a if isinstance(a, list) else [a])]
                if not args:
                    raise ValueError("min/max need values")
            return _num(_FUNCS[name](*args) if name != "min" and name != "max" else _FUNCS[name](args))
        except (TypeError, OverflowError) as e:
            raise ValueError("bad arguments") from e
    raise ValueError(f"unsupported expression element: {type(node).__name__}")


def evaluate(expression: str) -> float:
    if not isinstance(expression, str) or not expression.strip() or len(expression) > MAX_LENGTH:
        raise ValueError("empty or too long expression")
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as e:
        raise ValueError(f"invalid expression: {e.msg}") from e
    return float(_num(_eval(tree.body)))
