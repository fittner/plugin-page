"""Serverseitige Validierung der Schülerantworten.

Die Lösungen stehen ausschließlich in ``question["solution"]`` und werden nie an den Browser geschickt
(siehe :func:`public_config`).
"""

import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

import regex

from app import logic
from app.expr import ExprError, evaluate, format_number, substitute

MAX_TEXT = 5000
REGEX_TIMEOUT = 0.5
QUESTION_TYPES = ("choice", "match", "order", "text", "number", "numbers", "gaps", "value", "formula", "kmapcover")
SECRET_KEYS = ("solution", "explain", "hints")
FLAG_MAP = {"i": regex.IGNORECASE, "m": regex.MULTILINE, "s": regex.DOTALL, "x": regex.VERBOSE}

DEFAULT_CONFIG: dict[str, Any] = {
    "v": 1,
    "title": "",
    "page": {"html": "", "css": "", "js": "", "libs": []},
    "view": {"height": "auto", "minHeight": 320, "maxHeight": 0, "background": "",
             "fullscreenButton": True, "theme": "auto"},
    "feedback": {"mode": "auto", "level": "detail", "maxChecks": 0, "review": "verdict"},
    "varDefaults": {},
    "derive": [],
    "protect": {"noCopy": True, "noContextMenu": True, "noPrint": True, "watermark": False,
                "focusLog": True, "blurOnLeave": False, "antiScrape": False,
                "clearClipboardOnPrintScreen": True, "fullscreenRequired": False, "noPaste": False},
    "questions": [],
}


class ConfigError(ValueError):
    pass


@dataclass
class QResult:
    id: str
    score: float = 0.0
    state: str = "empty"
    points: float = 1.0
    detail: dict = field(default_factory=dict)
    explain: str = ""
    reveal: Any = None
    error: str = ""

    def public(self, level: str) -> dict:
        data: dict[str, Any] = {"id": self.id, "state": self.state, "score": round(self.score, 4)}
        if level in ("detail", "solution"):
            if self.detail:
                data["detail"] = self.detail
            if self.explain:
                data["explain"] = self.explain
        if level == "solution" and self.reveal is not None:
            data["reveal"] = self.reveal
        return data


# --------------------------------------------------------------------------------------------
# Konfiguration
# --------------------------------------------------------------------------------------------
def _merge(defaults: Mapping[str, Any], values: Mapping[str, Any]) -> dict:
    result = {}
    for key, default in defaults.items():
        value = values.get(key, default)
        result[key] = _merge(default, value) if isinstance(default, dict) and isinstance(value, dict) else value
    for key, value in values.items():
        result.setdefault(key, value)
    return result


def parse_config(raw: Any) -> dict:
    """Wandelt den Konfigurationsstring (JSON) in ein Dict mit Standardwerten um."""
    import json
    if isinstance(raw, (str, bytes)):
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        if len(text) > 600_000:
            raise ConfigError("Konfiguration zu groß")
        if not text.strip():
            return _merge(DEFAULT_CONFIG, {})
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as error:
            raise ConfigError(f"Konfiguration ist kein gültiges JSON: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError("Konfiguration muss ein JSON-Objekt sein")
    config = _merge(DEFAULT_CONFIG, raw)
    questions = config.get("questions")
    if not isinstance(questions, list) or len(questions) > 200:
        raise ConfigError("questions muss eine Liste mit höchstens 200 Einträgen sein")
    config["questions"] = [q for q in questions if isinstance(q, dict)]
    for index, question in enumerate(config["questions"], 1):
        question.setdefault("id", f"q{index}")
        question["id"] = str(question["id"])
        question.setdefault("type", "text")
        question.setdefault("points", 1)
    return config


def public_config(config: Mapping[str, Any]) -> dict:
    """Konfiguration ohne Lösungen für den Browser."""
    result = {key: value for key, value in config.items() if key not in ("questions", "derive")}
    result["questions"] = [{k: v for k, v in q.items() if k not in SECRET_KEYS} for q in config.get("questions", [])]
    return result


def validate_config(config: Mapping[str, Any]) -> list[str]:
    """Findet Fehler, die der Lehrer beim Erstellen sehen soll."""
    problems: list[str] = []
    seen: set[str] = set()
    for question in config.get("questions", []):
        qid = question.get("id", "?")
        if qid in seen:
            problems.append(f"{qid}: ID kommt mehrfach vor")
        seen.add(qid)
        qtype = question.get("type")
        if qtype not in QUESTION_TYPES:
            problems.append(f"{qid}: unbekannter Typ '{qtype}'")
            continue
        sol = question.get("solution")
        if not isinstance(sol, (dict, list)) and not (qtype == "number" and sol is not None):
            problems.append(f"{qid}: Lösung (solution) fehlt")
            continue
        try:
            _check_question_structure(question, problems)
        except Exception as error:  # noqa: BLE001 - Meldungen für den Autor
            problems.append(f"{qid}: {error}")
    return problems


def _check_question_structure(question: Mapping[str, Any], problems: list[str]) -> None:
    qid, qtype, sol = question["id"], question["type"], question.get("solution")
    if qtype == "choice":
        ids = {str(o.get("id", i)) for i, o in enumerate(question.get("options", []))}
        correct = sol.get("correct") if isinstance(sol, dict) else None
        if not correct:
            problems.append(f"{qid}: keine richtige Option definiert")
        elif not {str(c) for c in correct} <= ids:
            problems.append(f"{qid}: richtige Option nicht in options")
    elif qtype == "match":
        items = {str(i.get("id")) for i in question.get("items", [])}
        targets = {str(t.get("id")) for t in question.get("targets", [])}
        for item, target in (sol or {}).items():
            if item not in items or (target is not None and str(target) not in targets):
                problems.append(f"{qid}: Zuordnung {item} -> {target} passt nicht zu items/targets")
    elif qtype == "order":
        ids = {str(i.get("id")) for i in question.get("items", [])}
        if {str(s) for s in sol} != ids:
            problems.append(f"{qid}: Lösung muss genau alle Element-IDs enthalten")
    elif qtype == "text":
        _check_text_solution(qid, sol, problems)
    elif qtype == "gaps":
        markers = set(re.findall(r"\[\[(\w+)\]\]", str(question.get("text", ""))))
        if markers != set(sol or {}):
            problems.append(f"{qid}: Lücken im Text {sorted(markers)} und Lösungen {sorted(sol or {})} passen nicht zusammen")
        for gap, gap_sol in (sol or {}).items():
            _check_text_solution(f"{qid}.{gap}", _gap_solution(gap_sol), problems)
    elif qtype == "number":
        _check_number_solution(qid, sol, problems)
    elif qtype == "numbers":
        for key, value in (sol.get("values") or {}).items():
            _check_number_solution(f"{qid}.{key}", {"value": value}, problems)
    elif qtype == "formula" and not sol.get("equivalentTo"):
        problems.append(f"{qid}: equivalentTo (Name der Wahrheitstabellen-Variable) fehlt")
    elif qtype == "kmapcover" and not sol.get("tt"):
        problems.append(f"{qid}: tt (Name der Wahrheitstabellen-Variable) fehlt")
    elif qtype == "value" and not any(k in sol for k in ("equals", "equalsVar", "oneOf", "oneOfVars")):
        problems.append(f"{qid}: equals, equalsVar oder oneOf fehlt")


def _check_number_solution(qid: str, sol: Any, problems: list[str]) -> None:
    if isinstance(sol, (int, float, str)):
        sol = {"value": sol}
    values = list((sol or {}).get("alternatives") or [])
    if "value" in (sol or {}):
        values.append(sol["value"])
    if not values:
        problems.append(f"{qid}: Lösungswert (value) fehlt")
    for value in values:
        if isinstance(value, str) and not re.fullmatch(r"\s*[-+]?\d+(\.\d+)?([eE][-+]?\d+)?\s*", value):
            if "{{" not in value and not re.search(r"[A-Za-z_]", value):
                problems.append(f"{qid}: Ausdruck '{value}' ungültig")


def _check_text_solution(qid: str, sol: Any, problems: list[str]) -> None:
    sol = sol if isinstance(sol, dict) else {}
    patterns = list(sol.get("patterns") or []) + list(sol.get("reject") or [])
    if not patterns and not sol.get("exact"):
        problems.append(f"{qid}: weder patterns noch exact definiert")
    for pattern in patterns:
        try:
            regex.compile(substitute(str(pattern), {}, escape=regex.escape).replace("{{", "0").replace("}}", ""),
                          _flags(sol))
        except regex.error as error:
            problems.append(f"{qid}: ungültiger regulärer Ausdruck '{pattern}': {error}")


# --------------------------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------------------------
def _flags(sol: Mapping[str, Any]) -> int:
    flags = 0
    for char in str(sol.get("flags", "")):
        flags |= FLAG_MAP.get(char, 0)
    return flags


def parse_number(value: Any, base: int = 10) -> float:
    if isinstance(value, bool):
        raise ValueError("keine Zahl")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip().replace("\u2212", "-").replace(" ", "").replace("'", "")
        if not text:
            raise ValueError("leer")
        if base != 10:
            text = re.sub(r"^([-+]?)0[bBoOxX]", r"\1", text).replace("_", "")
            number = float(int(text, base))
        else:
            if "," in text:
                text = text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
            number = float(text)
    if not math.isfinite(number):
        raise ValueError("keine endliche Zahl")
    return number


def _tolerance_ok(actual: float, expected: float, tol: float, mode: str) -> bool:
    if mode == "percent":
        tol, mode = tol / 100.0, "rel"
    allowed = abs(expected) * tol if mode == "rel" else tol
    return abs(actual - expected) <= allowed + 1e-9 * max(1.0, abs(expected))


def _expected_values(sol: Mapping[str, Any], variables: Mapping[str, Any]) -> list[float]:
    raw = list(sol.get("alternatives") or [])
    if "value" in sol:
        raw.insert(0, sol["value"])
    result = []
    for item in raw:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            result.append(float(item))
        else:
            text = substitute(str(item), variables)
            try:
                result.append(parse_number(text))
            except ValueError:
                result.append(evaluate(text, variables))
    return result


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _state(score: float, empty: bool) -> str:
    if empty:
        return "empty"
    return "correct" if score >= 0.999 else ("partial" if score > 0 else "wrong")


def _gap_solution(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, (list, tuple)):
        return {"exact": [str(v) for v in value]}
    return {"exact": [str(value)]}


# --------------------------------------------------------------------------------------------
# Fragetypen
# --------------------------------------------------------------------------------------------
def _grade_choice(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    options = [str(o.get("id", i)) for i, o in enumerate(q.get("options", []))]
    correct = {str(c) for c in sol.get("correct", [])}
    chosen = [str(a) for a in (answer if isinstance(answer, list) else [answer])
              if a is not None and a != "" and str(a) in options]
    chosen_set = set(chosen)
    reveal = {"correct": sorted(correct)}
    if not chosen_set:
        return 0.0, {}, reveal, True
    right, wrong = len(chosen_set & correct), sorted(chosen_set - correct)
    multiple = q.get("multiple", len(correct) > 1)
    if not multiple or sol.get("scoring") == "all":
        score = 1.0 if chosen_set == correct else 0.0
    else:
        score = max(0.0, (right - len(wrong)) / len(correct)) if correct else 0.0
    return score, {"wrong": wrong, "missing": len(correct - chosen_set)}, reveal, False


def _grade_match(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    answer = answer if isinstance(answer, dict) else {}
    placed = {str(k): str(v) for k, v in answer.items() if v not in (None, "")}
    expected = {str(k): (None if v is None else str(v)) for k, v in sol.items()}
    if not placed:
        return 0.0, {}, dict(expected), True
    result = {item: (placed.get(item) == target) for item, target in expected.items() if item in placed or target is None}
    correct = sum(1 for item, target in expected.items() if placed.get(item) == target)
    return correct / len(expected) if expected else 0.0, {"items": result}, dict(expected), False


def _grade_order(q: Mapping, sol: Any, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    expected = [str(s) for s in sol]
    given = [str(a) for a in answer] if isinstance(answer, list) else []
    if not given:
        return 0.0, {}, expected, True
    positions = [i < len(given) and given[i] == expected[i] for i in range(len(expected))]
    exact = given == expected
    score = 1.0 if exact else (0.0 if q.get("scoring") == "all" else sum(positions) / len(expected))
    return score, {"positions": positions}, expected, False


def _text_match(sol: Mapping, text: str, variables: Mapping, multiline: bool) -> tuple[float, Optional[str]]:
    flags = _flags(sol)
    ignore_case = bool(flags & regex.IGNORECASE)
    collapse = sol.get("collapseSpaces", not multiline)
    text = unicodedata.normalize("NFC", text)[:MAX_TEXT]
    if sol.get("trim", True):
        text = text.strip()
    if collapse:
        text = re.sub(r"\s+", " ", text)
    anchor = sol.get("anchor", "full")
    matcher = regex.fullmatch if anchor == "full" else regex.search

    def hit(pattern: str) -> bool:
        try:
            return matcher(substitute(pattern, variables, escape=regex.escape), text, flags, timeout=REGEX_TIMEOUT) is not None
        except (regex.error, TimeoutError):
            return False

    for pattern in sol.get("reject") or []:
        if hit(str(pattern)):
            return 0.0, "reject"
    exact = [unicodedata.normalize("NFC", substitute(str(e), variables)) for e in sol.get("exact") or []]
    exact_hit = any((text.casefold() == e.strip().casefold()) if ignore_case else (text == e.strip()) for e in exact)
    patterns = [str(p) for p in sol.get("patterns") or []]
    results = [hit(p) for p in patterns]
    if sol.get("mode", "any") == "all" and patterns:
        score = sum(results) / len(results)
        if not sol.get("partial", False):
            score = 1.0 if all(results) else 0.0
        return (1.0 if exact_hit else score), None
    return (1.0 if exact_hit or any(results) else 0.0), None


def _grade_text(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    text = "" if answer is None else str(answer)
    reveal = sol.get("reveal") or ((sol.get("exact") or [None])[0]) or ((sol.get("patterns") or [""])[0])
    if not text.strip():
        return 0.0, {}, reveal, True
    score, _ = _text_match(sol, text, variables, bool(q.get("multiline")))
    return score, {}, reveal, False


def _grade_gaps(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    answer = answer if isinstance(answer, dict) else {}
    results: dict[str, bool] = {}
    total = 0.0
    for gap, gap_sol in sol.items():
        value = str(answer.get(gap, "") or "")
        score = 0.0 if not value.strip() else _text_match(_gap_solution(gap_sol), value, variables, False)[0]
        results[gap] = score >= 0.999
        total += score
    reveal = {gap: (_gap_solution(s).get("exact") or _gap_solution(s).get("patterns") or [""])[0] for gap, s in sol.items()}
    empty = not any(str(v).strip() for v in answer.values())
    return (total / len(sol) if sol else 0.0), {"gaps": results}, reveal, empty


def _to_base(value: float, base: int) -> str:
    if base == 10 or value != int(value):
        return format_number(value)
    number, digits, sign = abs(int(value)), "", "-" if value < 0 else ""
    while True:
        number, rest = divmod(number, base)
        digits = "0123456789ABCDEF"[rest] + digits
        if not number:
            return sign + digits


def _grade_number(q: Mapping, sol: Any, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    sol = {"value": sol} if isinstance(sol, (int, float, str)) else sol
    expected = _expected_values(sol, variables)
    base = int(sol.get("base", q.get("base", 10)))
    reveal = _to_base(expected[0], base) if expected else None
    if _is_empty(answer):
        return 0.0, {}, reveal, True
    try:
        actual = parse_number(answer, base)
    except ValueError:
        return 0.0, {"invalid": True}, reveal, False
    tol, mode = float(sol.get("tol", 0)), sol.get("tolMode", "abs")
    if any(_tolerance_ok(actual, e, tol, mode) for e in expected):
        return 1.0, {}, reveal, False
    detail: dict[str, Any] = {}
    if sol.get("hints") and expected:
        detail["hint"] = "high" if actual > expected[0] else "low"
    return 0.0, detail, reveal, False


def _grade_numbers(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    values = sol.get("values") or {}
    keys = list(values.keys()) if isinstance(values, dict) else list(range(len(values)))
    items = values if isinstance(values, dict) else dict(enumerate(values))
    tol, mode = float(sol.get("tol", 0)), sol.get("tolMode", "abs")
    given = answer if isinstance(answer, (dict, list)) else {}
    get = (lambda k: given.get(k) if isinstance(given, dict) else (given[k] if isinstance(k, int) and k < len(given) else None))
    results: dict[str, bool] = {}
    reveal: dict[str, str] = {}
    for key in keys:
        expected = _expected_values({"value": items[key]}, variables)[0]
        reveal[str(key)] = format_number(expected)
        try:
            results[str(key)] = _tolerance_ok(parse_number(get(key), int(sol.get("base", 10))), expected, tol, mode)
        except (ValueError, TypeError):
            results[str(key)] = False
    empty = all(_is_empty(get(k)) for k in keys)
    score = sum(results.values()) / len(results) if results else 0.0
    if sol.get("scoring") == "all":
        score = 1.0 if score >= 0.999 else 0.0
    return score, {"keys": results}, reveal, empty


def _deep_equal(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol + 1e-12
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_deep_equal(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_deep_equal(x, y, tol) for x, y in zip(a, b))
    return a == b


def _fraction_equal(answer: Any, expected: Any, tol: float) -> float:
    if isinstance(answer, list) and isinstance(expected, list) and len(answer) == len(expected) and expected:
        return sum(_deep_equal(a, e, tol) for a, e in zip(answer, expected)) / len(expected)
    if isinstance(answer, dict) and isinstance(expected, dict) and expected:
        return sum(k in answer and _deep_equal(answer[k], e, tol) for k, e in expected.items()) / len(expected)
    return 1.0 if _deep_equal(answer, expected, tol) else 0.0


def _grade_value(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    tol = float(sol.get("tol", 0))
    candidates = list(sol.get("oneOf") or [])
    candidates += [variables[name] for name in sol.get("oneOfVars") or [] if name in variables]
    if "equalsVar" in sol:
        if sol["equalsVar"] not in variables:
            raise KeyError(f"Variable {sol['equalsVar']} fehlt")
        candidates.insert(0, variables[sol["equalsVar"]])
    elif "equals" in sol:
        candidates.insert(0, sol["equals"])
    reveal = candidates[0] if candidates else None
    if answer is None:
        return 0.0, {}, reveal, True
    if sol.get("fraction"):
        best = max(candidates, key=lambda c: _fraction_equal(answer, c, tol))
        detail: dict[str, Any] = {}
        if isinstance(answer, list) and isinstance(best, list) and len(answer) == len(best):
            detail["flags"] = [_deep_equal(a, e, tol) for a, e in zip(answer, best)]
        elif isinstance(answer, dict) and isinstance(best, dict):
            detail["flags"] = {k: (k in answer and _deep_equal(answer[k], e, tol)) for k, e in best.items()}
        return _fraction_equal(answer, best, tol), detail, reveal, False
    return (1.0 if any(_deep_equal(answer, c, tol) for c in candidates) else 0.0), {}, reveal, False


def _table_of(sol: Mapping, variables: Mapping, key: str) -> list:
    source = sol.get(key)
    table = variables.get(source) if isinstance(source, str) else source
    if not isinstance(table, list):
        raise KeyError(f"Wahrheitstabelle '{source}' fehlt")
    return table


def _var_names(sol: Mapping, table: list) -> list[str]:
    n = len(table).bit_length() - 1
    return [str(v).upper() for v in sol.get("vars") or [chr(65 + i) for i in range(n)]]


def _limit(value: Any, variables: Mapping) -> Optional[float]:
    value = variables.get(value, value) if isinstance(value, str) else value
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _grade_formula(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    table = _table_of(sol, variables, "equivalentTo")
    names = _var_names(sol, table)
    text = "" if answer is None else str(answer)
    if not text.strip():
        return 0.0, {}, sol.get("reveal"), True
    try:
        node = logic.parse(text)
        extra = logic.variables_of(node) - set(names)
        if extra:
            raise logic.LogicError("Unbekannte Variable: " + ", ".join(sorted(extra)))
        student = logic.truth_table(node, names)
    except logic.LogicError as error:
        return 0.0, {"invalid": str(error)}, sol.get("reveal"), False
    wrong = [i for i, (e, s) in enumerate(zip(table, student)) if e != "x" and e != s]
    if wrong:
        return 0.0, {"rows": wrong} if sol.get("showRows") else {}, sol.get("reveal"), False
    limit = _limit(sol.get("maxLiterals"), variables)
    if limit is not None and logic.literal_count(node) > limit:
        return 0.5, {"tooLong": True}, sol.get("reveal"), False
    return 1.0, {}, sol.get("reveal"), False


def _grade_kmapcover(q: Mapping, sol: Mapping, answer: Any, variables: Mapping) -> tuple[float, dict, Any, bool]:
    table = _table_of(sol, variables, "tt")
    n = len(table).bit_length() - 1
    ones = [i for i, v in enumerate(table) if v == 1]
    allowed = {i for i, v in enumerate(table) if v in (1, "x")}
    cover = logic.minimal_cover(ones, [i for i, v in enumerate(table) if v == "x"], n)
    reveal = [sorted(c) for c in cover]
    groups = [set(int(c) for c in g) for g in answer if isinstance(g, list) and g] if isinstance(answer, list) else []
    if not groups:
        return 0.0, {}, reveal, True
    primes = set(logic.prime_implicants(ones, [i for i, v in enumerate(table) if v == "x"], n))
    bad = [i for i, g in enumerate(groups) if not (g <= allowed and logic.is_subcube(g, n))]
    if bad:
        return 0.0, {"invalid": bad}, reveal, False
    covered = set().union(*groups) & set(ones)
    fraction = len(covered) / len(ones) if ones else 1.0
    optimal = all(frozenset(g) in primes for g in groups) and len(groups) <= len(cover)
    detail = {"covered": len(covered), "ones": len(ones), "optimal": optimal}
    return (fraction if optimal else fraction * 0.5), detail, reveal, False


_GRADERS = {
    "choice": _grade_choice, "match": _grade_match, "order": _grade_order, "text": _grade_text,
    "number": _grade_number, "numbers": _grade_numbers, "gaps": _grade_gaps, "value": _grade_value,
    "formula": _grade_formula, "kmapcover": _grade_kmapcover,
}


def grade_question(question: Mapping[str, Any], answer: Any, variables: Mapping[str, Any]) -> QResult:
    qid, qtype = str(question.get("id")), question.get("type")
    try:
        points = float(question.get("points", 1))
    except (TypeError, ValueError):
        points = 1.0
    result = QResult(id=qid, points=max(points, 0.0))
    grader = _GRADERS.get(qtype)
    sol = question.get("solution")
    if grader is None or sol is None:
        result.error = f"Frage {qid}: Typ oder Lösung ungültig"
        return result
    try:
        score, detail, reveal, empty = grader(question, sol, answer, variables)
    except (ExprError, ValueError, TypeError, KeyError, AttributeError) as error:
        result.error = f"Frage {qid}: Lösung fehlerhaft ({error})"
        return result
    result.score, result.detail, result.reveal = max(0.0, min(1.0, score)), detail, reveal
    result.state = _state(result.score, empty)
    result.explain = substitute(str(question.get("explain", "")), variables)
    return result


def _mux_values(values):
    """Frühere MUX-Antworten und noch gültige Prüftickets können invertierte Eingänge mit ! enthalten."""
    if not isinstance(values, list):
        return values
    return [logic.overline(v[1:]) if isinstance(v, str) and v.startswith("!") else v for v in values]


def grade_all(config: Mapping[str, Any], answers: Any, variables: Mapping[str, Any]) -> tuple[list[QResult], float, float]:
    answers = answers if isinstance(answers, dict) else {}
    mux_vars = {str(step["name"]) for step in config.get("derive") or [] if step.get("fn") == "mux_cofactors"}
    if mux_vars:
        variables = {**variables, **{k: _mux_values(variables[k]) for k in mux_vars if k in variables}}
    results = []
    for q in config.get("questions", []):
        answer = answers.get(q["id"])
        solution = q.get("solution")
        if q.get("type") == "value" and isinstance(solution, dict) and str(solution.get("equalsVar")) in mux_vars:
            answer = _mux_values(answer)
        results.append(grade_question(q, answer, variables))
    earned = sum(r.score * r.points for r in results)
    maximum = sum(r.points for r in results)
    return results, earned, maximum
