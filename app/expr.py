"""Sichere Auswertung einfacher mathematischer Ausdrücke und Platzhalter ({{name}}, {{=ausdruck}})."""

import ast
import math
import operator
import re
from typing import Any, Mapping

MAX_EXPR_LENGTH = 400
MAX_EXPONENT = 1000


class ExprError(ValueError):
    pass


_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCTIONS = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "atan2": math.atan2,
    "log": math.log, "log10": math.log10, "log2": math.log2, "exp": math.exp,
    "abs": abs, "round": round, "min": min, "max": max, "floor": math.floor,
    "ceil": math.ceil, "radians": math.radians, "degrees": math.degrees,
    "pow": math.pow, "hypot": math.hypot,
}
_CONSTANTS = {"pi": math.pi, "e": math.e}


def evaluate(expression: str, variables: Mapping[str, Any] | None = None) -> float:
    """Wertet einen Ausdruck mit +,-,*,/,//,%,**, Funktionen und Variablen aus."""
    text = str(expression).strip()
    if not text or len(text) > MAX_EXPR_LENGTH:
        raise ExprError("Ausdruck leer oder zu lang")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise ExprError(f"Syntaxfehler im Ausdruck: {text}") from error
    names = dict(_CONSTANTS)
    for key, value in (variables or {}).items():
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            names[str(key)] = value
    try:
        result = _eval(tree.body, names)
    except ExprError:
        raise
    except (ArithmeticError, ValueError, TypeError) as error:
        raise ExprError(f"Fehler bei der Berechnung von {text}: {error}") from error
    if isinstance(result, bool) or not isinstance(result, (int, float)):
        raise ExprError("Ausdruck liefert keine Zahl")
    return float(result)


def _eval(node: ast.AST, names: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in names:
            raise ExprError(f"Unbekannte Variable: {node.id}")
        return names[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand, names))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _eval(node.left, names), _eval(node.right, names)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ExprError("Exponent zu groß")
        return _BINARY[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS and not node.keywords:
        return _FUNCTIONS[node.func.id](*[_eval(arg, names) for arg in node.args])
    raise ExprError("Nicht erlaubtes Element im Ausdruck")


def format_number(value: float) -> str:
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return format(value, ".12g")


_PLACEHOLDER = re.compile(r"\{\{\s*(=?)\s*([^{}]+?)\s*\}\}")


def substitute(text: Any, variables: Mapping[str, Any] | None, escape=None) -> Any:
    """Ersetzt {{name}} durch den Wert einer Datensatz-Variable und {{=ausdruck}} durch das Ergebnis.

    Unbekannte Platzhalter bleiben unverändert. ``escape`` wird auf jeden eingesetzten Wert angewendet
    (z. B. re.escape für reguläre Ausdrücke).
    """
    if not isinstance(text, str) or "{{" not in text:
        return text
    variables = variables or {}

    def replace(match: re.Match) -> str:
        is_expr, body = match.group(1) == "=", match.group(2)
        try:
            if is_expr:
                value: Any = format_number(evaluate(body, variables))
            elif body in variables and variables[body] is not None:
                raw = variables[body]
                value = format_number(raw) if isinstance(raw, float) else str(raw)
            else:
                return match.group(0)
        except ExprError:
            return match.group(0)
        return escape(value) if escape else value

    return _PLACEHOLDER.sub(replace, text)
