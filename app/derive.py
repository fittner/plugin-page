"""Abgeleitete Variablen ("derive"): aus Datensatz-Variablen je Schüler Aufgabenwerte und Lösungen berechnen.

Beispiel (Konfiguration)::

    "derive": [
      {"name": "nbin", "fn": "bin", "args": ["n", 8], "public": true},
      {"name": "nbits", "fn": "bits", "args": ["n", 8]}
    ]

Argumente: Name einer Variable, "=ausdruck" (Rechnung), Zahl, Liste oder Text. ``public`` = der Browser darf den Wert
sehen (Standard: nein, dann nur für Lösungen). Zufall kommt aus der Variable ``seed`` (Standard 0) und dem Namen.
"""

import hashlib
import random
from typing import Any, Callable, Mapping

from app import logic
from app.expr import ExprError, evaluate

GATES2 = ["AND", "OR", "NAND", "NOR", "XOR", "XNOR"]
MAX_STEPS = 80


class DeriveError(ValueError):
    pass


class _Formula(str):
    """Der Browser erhält die ausgeschriebene Formel, die Netzliste die ursprünglichen Gatter."""

    def __new__(cls, node):
        formula = super().__new__(cls, logic.to_string(node))
        formula.node = node
        return formula

    def __getnewargs__(self):
        return (self.node,)


_GATE_FORMULA = {g: _Formula((g.lower(), ("var", "A"), ("var", "B"))) for g in GATES2}


def _netlist(formula):
    return logic.netlist(formula.node if isinstance(formula, _Formula) else str(formula))


def _int(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(round(value))
    try:
        return int(round(float(str(value).replace(",", "."))))
    except ValueError as error:
        raise DeriveError(f"'{value}' ist keine Zahl") from error


def _capped(value: Any, limit: int, what: str) -> int:
    number = _int(value)
    if not 0 <= number <= limit:
        raise DeriveError(f"{what} muss zwischen 0 und {limit} liegen")
    return number


def _digits(value: int, base: int) -> str:
    if value == 0:
        return "0"
    chars, text, number = "0123456789ABCDEF", "", abs(value)
    while number:
        text = chars[number % base] + text
        number //= base
    return ("-" if value < 0 else "") + text


def _tobase(rng, v, base, width=0):
    text = _digits(_int(v), _int(base))
    sign, digits = ("-", text[1:]) if text.startswith("-") else ("", text)
    return sign + digits.zfill(_capped(width, 128, "Breite"))


def _bits(rng, v, w):
    width = _capped(w, 128, "Breite")
    return [int(c) for c in format(_int(v) & (2 ** width - 1), f"0{width}b")]


def _twos(rng, v, width):
    width, value = _capped(width, 128, "Breite"), _int(v)
    if width == 0 or not -(2 ** (width - 1)) <= value < 2 ** (width - 1):
        raise DeriveError(f"{value} passt nicht in {width} Bit (Zweierkomplement)")
    return format(value & (2 ** width - 1), f"0{width}b")


def _names(rng, n):
    return [chr(ord("A") + i) for i in range(_capped(n, 26, "Anzahl"))]


def _randtt(rng, n, lo, hi):
    n = _capped(n, 6, "Variablenanzahl")
    size = 2 ** n
    lo, hi = max(1, _int(lo)), min(size - 1, _int(hi))
    for _ in range(200):
        tt = [rng.randint(0, 1) for _ in range(size)]
        if lo <= sum(tt) <= hi:
            return tt
    return [1] + [0] * (size - 1)


def _randtt_dc(rng, n, ones, dcs):
    size = 2 ** _capped(n, 6, "Variablenanzahl")
    cells = list(range(size))
    rng.shuffle(cells)
    tt: list[Any] = [0] * size
    ones, dcs = min(_int(ones), size), _int(dcs)
    for c in cells[:ones]:
        tt[c] = 1
    for c in cells[ones:ones + dcs]:
        tt[c] = "x"
    return tt


def _random_tree(rng, names, gates):
    leaves = [("var", v) for v in names]
    rng.shuffle(leaves)
    while len(leaves) < gates + 1:
        leaves.append(("var", rng.choice(names)))
    leaves = leaves[:max(gates + 1, len(names))]
    leaves = [("not", leaf) if rng.random() < 0.25 else leaf for leaf in leaves]
    while len(leaves) > 1:
        a, b = leaves.pop(rng.randrange(len(leaves))), leaves.pop(rng.randrange(len(leaves)))
        op = rng.choice(["and", "and", "or", "or", "xor", "nand", "nor"])
        leaves.append((op, a, b))
    return leaves[0]


def _randformula(rng, names, gates, avoid=()):
    names = [str(n) for n in names]
    for _ in range(300):
        node = _random_tree(rng, names, _int(gates))
        tt = logic.truth_table(node, names)
        if 0 < sum(tt) < len(tt) and logic.variables_of(node) == set(names) and tuple(tt) not in avoid:
            try:
                text = _Formula(node)
                logic.parse(text)  # Auch ausgeschrieben muss die Formel als Antwort zulässig sein.
            except logic.LogicError:
                continue
            return text
    raise DeriveError("Keine passende Formel gefunden")


def _randformulas(rng, k, names, gates):
    seen, result = [], []
    for _ in range(_int(k)):
        text = _randformula(rng, names, gates, tuple(seen))
        seen.append(tuple(logic.truth_table(text, names)))
        result.append(text)
    return result


def _gate_tt(name):
    return logic.truth_table(_GATE_FORMULA[str(name)], ["A", "B"])


def _mux_cofactors(rng, tt, names, nsel):
    """Dateneingänge eines Multiplexers je Auswahl-Kombination (0, 1, X oder X̅ für die letzte Variable X)."""
    names, nsel = [str(n) for n in names], _int(nsel)
    if len(names) != nsel + 1:
        raise DeriveError("mux_cofactors: genau eine Variable mehr als Auswahlleitungen")
    last, result = names[-1], []
    for sel in range(2 ** nsel):
        pair = (tt[2 * sel], tt[2 * sel + 1])
        result.append({(0, 0): "0", (1, 1): "1", (0, 1): last, (1, 0): logic.overline(last)}[pair])
    return result


def _match3(rng, inv1, inv2):
    return {str(i): {"f": a, "t": b} for i, (a, b) in enumerate(zip(inv1, inv2))}


def _invperm(rng, p):
    inverse = [0] * len(p)
    for position, value in enumerate(p):
        inverse[value] = position
    return inverse


def _tt_cells(tt, kind):
    return [i for i, v in enumerate(tt) if v == kind]


def _nvars(tt):
    n = len(tt).bit_length() - 1
    if 2 ** n != len(tt):
        raise DeriveError("Wahrheitstabelle hat keine 2^n Zeilen")
    return n


FUNCS: dict[str, Callable[..., Any]] = {
    "id": lambda rng, x: x,
    "rand_int": lambda rng, lo, hi: rng.randint(_int(lo), _int(hi)),
    "rand_choice": lambda rng, items: rng.choice(list(items)),
    "rand_sample": lambda rng, items, k: rng.sample(list(items), _int(k)),
    "perm": lambda rng, n: rng.sample(range(_capped(n, 64, "Anzahl")), _int(n)),
    "shuffle": lambda rng, items: rng.sample(list(items), len(items)),
    "bits": _bits,
    "bin": lambda rng, v, w=0: _tobase(rng, v, 2, w),
    "hex": lambda rng, v, d=0: _tobase(rng, v, 16, d),
    "oct": lambda rng, v, d=0: _tobase(rng, v, 8, d),
    "tobase": _tobase,
    "twos": _twos,
    "frombase": lambda rng, text, base: int(str(text), _int(base)),
    "popcount": lambda rng, v: bin(_int(v)).count("1"),
    "upper": lambda rng, s: str(s).upper(),
    "lower": lambda rng, s: str(s).lower(),
    "concat": lambda rng, *parts: "".join(str(p) for p in parts),
    "join": lambda rng, items, sep="": str(sep).join(str(i) for i in items),
    "len": lambda rng, items: len(items),
    "index": lambda rng, items, i: items[_int(i)],
    "reverse": lambda rng, items: list(reversed(items)),
    "apply": lambda rng, items, p: [items[_int(i)] for i in p],
    "invperm": _invperm,
    "where": lambda rng, items, item: list(items).index(item),
    "names": _names,
    "randtt": _randtt,
    "randtt_dc": _randtt_dc,
    "ttvals": lambda rng, formula, names: logic.truth_table(str(formula), names),
    "randformula": lambda rng, names, gates: _randformula(rng, names, gates),
    "randformulas": _randformulas,
    "netlist": lambda rng, formula: _netlist(formula),
    "netlists": lambda rng, formulas: [_netlist(f) for f in formulas],
    "gates2": lambda rng, k: rng.sample(GATES2, _int(k)),
    "gate_formulas": lambda rng, gates: [_GATE_FORMULA[g] for g in gates],
    "gate_tts": lambda rng, gates: [_gate_tt(g) for g in gates],
    "match3": _match3,
    "ones": lambda rng, tt: _tt_cells(tt, 1),
    "dcs": lambda rng, tt: _tt_cells(tt, "x"),
    "mincount": lambda rng, tt: len(logic.minimal_cover(_tt_cells(tt, 1), _tt_cells(tt, "x"), _nvars(tt))),
    "minlits": lambda rng, tt: logic.cover_literals(logic.minimal_cover(_tt_cells(tt, 1), _tt_cells(tt, "x"), _nvars(tt)), _nvars(tt)),
    "mux_cofactors": _mux_cofactors,
    "labelmap": lambda rng, p, w: {f"O{k + 1}": format(_int(a), f"0{_int(w)}b") for k, a in enumerate(p)},
}


def _numeric_env(env: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in env.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def _arg(value: Any, env: Mapping[str, Any]) -> Any:
    if isinstance(value, str):
        if value.startswith("="):
            try:
                number = evaluate(value[1:], _numeric_env(env))
            except ExprError as error:
                raise DeriveError(str(error)) from error
            return int(number) if number.is_integer() else number
        if value in env:
            return env[value]
    return value


def _rng(env: Mapping[str, Any], name: str) -> random.Random:
    digest = hashlib.sha256(f"{env.get('seed', 0)}:{name}".encode()).hexdigest()
    return random.Random(int(digest, 16))


def resolve_variables(config: Mapping[str, Any], variables: Mapping[str, Mapping[str, Any]]) -> tuple[dict, dict]:
    """Liefert (Variablen für den Browser, alle Werte für die Bewertung)."""
    env: dict[str, Any] = {name: entry.get("value") for name, entry in variables.items()}
    browser = {name: dict(entry) for name, entry in variables.items()}
    steps = config.get("derive") or []
    if not isinstance(steps, list) or len(steps) > MAX_STEPS:
        raise DeriveError("derive muss eine Liste mit höchstens 80 Einträgen sein")
    for step in steps:
        name, fn = str(step.get("name", "")), step.get("fn")
        if not name or fn not in FUNCS:
            raise DeriveError(f"derive: unbekannte Funktion '{fn}' für '{name}'")
        try:
            args = [_arg(a, env) for a in step.get("args", [])]
            value = FUNCS[fn](_rng(env, name), *args)
        except DeriveError as error:
            raise DeriveError(f"derive '{name}': {error}") from error
        except (logic.LogicError, ExprError, ValueError, TypeError, IndexError, KeyError, ZeroDivisionError, OverflowError) as error:
            raise DeriveError(f"derive '{name}' ({fn}): {error}") from error
        env[name] = value
        if step.get("public"):
            browser[name] = {"value": value, "unit": ""}
    return browser, env
