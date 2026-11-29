"""Boolesche Algebra: Formeln parsen, Wahrheitstabellen, Schaltungs-Netzlisten, Quine-McCluskey (KV-Diagramme)."""

import itertools
import re
from typing import Any, Optional

MAX_FORMULA = 240
MAX_DEPTH = 40


class LogicError(ValueError):
    pass


_TOKEN = re.compile(r"\s*(?:(NAND|NOR|XNOR|AND|OR|XOR|NOT)(?![A-Za-z0-9_])|([A-Za-z_][A-Za-z0-9_]*)|([01])(?![A-Za-z0-9_])|(.))", re.I)
_SYMBOLS = {"&": "and", "·": "and", "*": "and", "∧": "and", ".": "and",
            "|": "or", "+": "or", "∨": "or",
            "^": "xor", "⊕": "xor"}
_NOT = {"!", "¬", "~"}
_WORDS = {"and", "or", "xor", "nand", "nor", "xnor", "not"}


def _tokenize(text: str) -> list[tuple[str, str]]:
    if len(text) > MAX_FORMULA:
        raise LogicError("Formel zu lang")
    pos, tokens = 0, []
    text = text.strip()
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match or match.end() == pos:
            raise LogicError("Ungültiges Zeichen in der Formel")
        pos = match.end()
        word, ident, const, other = match.groups()
        if word:
            tokens.append(("op", word.lower()))
        elif ident:
            tokens.append(("var", ident.upper()))
        elif const:
            tokens.append(("const", const))
        elif other in _SYMBOLS:
            tokens.append(("op", _SYMBOLS[other]))
        elif other in _NOT:
            tokens.append(("op", "not"))
        elif other in ("(", ")", "'", "\u2032"):
            tokens.append(("punct", "'" if other == "\u2032" else other))
        elif other.isspace():
            continue
        else:
            raise LogicError(f"Ungültiges Zeichen '{other}' in der Formel")
    return tokens


class _Parser:
    LEVELS = (("or", "nor"), ("xor", "xnor"), ("and", "nand"))

    def __init__(self, tokens):
        self.tokens, self.i = tokens, 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.i += 1
        return token

    def parse(self):
        node = self.level(0, 0)
        if self.i != len(self.tokens):
            raise LogicError("Formel nicht vollständig lesbar")
        return node

    def level(self, index, depth):
        if depth > MAX_DEPTH:
            raise LogicError("Formel zu tief verschachtelt")
        if index == len(self.LEVELS):
            return self.unary(depth)
        node = self.level(index + 1, depth + 1)
        while self.peek()[0] == "op" and self.peek()[1] in self.LEVELS[index]:
            op = self.take()[1]
            node = (op, node, self.level(index + 1, depth + 1))
        return node

    def unary(self, depth):
        kind, value = self.peek()
        if kind == "op" and value == "not":
            self.take()
            return ("not", self.unary(depth + 1))
        node = self.atom(depth)
        while self.peek() == ("punct", "'"):
            self.take()
            node = ("not", node)
        return node

    def atom(self, depth):
        kind, value = self.take()
        if kind == "var":
            return ("var", value)
        if kind == "const":
            return ("const", int(value))
        if (kind, value) == ("punct", "("):
            node = self.level(0, depth + 1)
            if self.take() != ("punct", ")"):
                raise LogicError("Schließende Klammer fehlt")
            return node
        raise LogicError("Operand erwartet")


def parse(formula: str):
    tokens = _tokenize(str(formula))
    if not tokens:
        raise LogicError("Formel ist leer")
    return _Parser(tokens).parse()


def evaluate(node, env: dict[str, int]) -> int:
    kind = node[0]
    if kind == "var":
        if node[1] not in env:
            raise LogicError(f"Unbekannte Variable {node[1]}")
        return env[node[1]]
    if kind == "const":
        return node[1]
    if kind == "not":
        return 1 - evaluate(node[1], env)
    a, b = evaluate(node[1], env), evaluate(node[2], env)
    return {"and": a & b, "or": a | b, "xor": a ^ b, "nand": 1 - (a & b), "nor": 1 - (a | b), "xnor": 1 - (a ^ b)}[kind]


def variables_of(node) -> set[str]:
    if node[0] == "var":
        return {node[1]}
    if node[0] == "const":
        return set()
    return set().union(*(variables_of(child) for child in node[1:]))


def literal_count(node) -> int:
    if node[0] == "var":
        return 1
    if node[0] == "const":
        return 0
    return sum(literal_count(child) for child in node[1:])


def truth_table(formula_or_node, names: list[str]) -> list[int]:
    """Ausgabespalte; die erste Variable ist das höchstwertige Bit (Zeile 0 = alle Eingänge 0)."""
    node = parse(formula_or_node) if isinstance(formula_or_node, str) else formula_or_node
    names = [str(n).upper() for n in names]
    if len(names) > 8:
        raise LogicError("Höchstens 8 Variablen erlaubt")
    rows = []
    for index in range(2 ** len(names)):
        env = {name: (index >> (len(names) - 1 - k)) & 1 for k, name in enumerate(names)}
        rows.append(evaluate(node, env))
    return rows


# ---------------------------------------------------------------------------------------------
# Darstellung
# ---------------------------------------------------------------------------------------------
_SYMBOL_OF = {"and": "&", "or": "|", "xor": "^"}


def to_string(node, top=True) -> str:
    kind = node[0]
    if kind == "var":
        return node[1]
    if kind == "const":
        return str(node[1])
    if kind == "not":
        child = node[1]
        return "!" + (to_string(child, False) if child[0] in ("var", "const", "not") else f"({to_string(child)})")
    if kind in ("nand", "nor", "xnor"):
        base = {"nand": "and", "nor": "or", "xnor": "xor"}[kind]
        return "!(" + to_string((base, node[1], node[2])) + ")"
    text = f"{to_string(node[1], False)} {_SYMBOL_OF[kind]} {to_string(node[2], False)}"
    return text if top else f"({text})"


_NEGATED = {"and": "NAND", "or": "NOR", "xor": "XNOR"}


def netlist(formula: str) -> dict[str, Any]:
    """Schaltung als Netzliste; NOT über AND/OR/XOR wird zu NAND/NOR/XNOR zusammengefasst."""
    root = parse(formula)
    nodes: list[dict[str, Any]] = []

    def build(node) -> str:
        kind = node[0]
        if kind == "var":
            return node[1]
        if kind == "const":
            return str(node[1])
        if kind == "not" and node[1][0] in _NEGATED:
            inner = node[1]
            gate_type, children = _NEGATED[inner[0]], inner[1:]
        elif kind == "not":
            gate_type, children = "NOT", node[1:]
        else:
            gate_type, children = kind.upper(), node[1:]
        inputs = [build(child) for child in children]
        gate_id = f"g{len(nodes) + 1}"
        nodes.append({"id": gate_id, "type": gate_type, "in": inputs})
        return gate_id

    out = build(root)
    return {"inputs": sorted(variables_of(root)), "nodes": nodes, "out": out}


# ---------------------------------------------------------------------------------------------
# Quine-McCluskey
# ---------------------------------------------------------------------------------------------
def _cube_cells(value: int, mask: int, n: int) -> frozenset[int]:
    return frozenset(m for m in range(2 ** n) if (m & ~mask) == (value & ~mask))


def prime_implicants(ones: list[int], dont_cares: list[int], n: int) -> list[frozenset[int]]:
    terms = {(m, 0) for m in set(ones) | set(dont_cares)}
    primes: set[tuple[int, int]] = set()
    while terms:
        merged, used = set(), set()
        for (v1, m1), (v2, m2) in itertools.combinations(terms, 2):
            diff = v1 ^ v2
            if m1 == m2 and diff and diff & (diff - 1) == 0:
                merged.add((v1 & ~diff, m1 | diff))
                used.update({(v1, m1), (v2, m2)})
        primes |= terms - used
        terms = merged
    return sorted({_cube_cells(v, m, n) for v, m in primes}, key=lambda c: (-len(c), sorted(c)))


def minimal_cover(ones: list[int], dont_cares: list[int], n: int) -> list[frozenset[int]]:
    """Kleinste Überdeckung der Einsen mit Primimplikanten (bei Gleichstand die mit den wenigsten Literalen)."""
    if not ones:
        return []
    primes = prime_implicants(ones, dont_cares, n)
    if len(primes) > 20 or n > 6:
        raise LogicError("Zu viele Primimplikanten für die Minimierung (höchstens 4 Variablen empfohlen)")
    needed = set(ones)
    best: Optional[tuple[int, int, list[frozenset[int]]]] = None
    for size in range(1, len(primes) + 1):
        for combo in itertools.combinations(primes, size):
            if needed <= set().union(*combo):
                cost = sum(n - (len(c).bit_length() - 1) for c in combo)
                if best is None or cost < best[1]:
                    best = (size, cost, list(combo))
        if best:
            break
    return best[2] if best else []


def is_subcube(cells: set[int], n: int) -> bool:
    if not cells or any(not 0 <= c < 2 ** n for c in cells):
        return False
    union = 0
    inter = 2 ** n - 1
    for c in cells:
        union |= c
        inter &= c
    mask = union ^ inter
    return len(cells) == 2 ** bin(mask).count("1") and cells == set(_cube_cells(inter, mask, n))


def cover_literals(cover: list[frozenset[int]], n: int) -> int:
    return sum(n - (len(c).bit_length() - 1) for c in cover)
