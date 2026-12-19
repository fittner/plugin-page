"""Jedes Beispiel muss mit vielen Datensatz-Varianten fehlerfrei erzeugt und lösbar sein."""

import random
import re
from pathlib import Path

import pytest

from app import logic
from app.derive import resolve_variables
from app.expr import substitute
from app.grading import grade_all, grade_question, parse_config, validate_config

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "resources" / "examples"
EXAMPLES = sorted(EXAMPLE_DIR.glob("*.json"))
RANGES = {"a": (50, 120), "b": (5, 49), "n": (1, 255), "m": (1, 255), "x": (256, 4095), "h1": (16, 127), "h2": (16, 127),
          "y": (16, 255), "z": (16, 255), "r": (0, 255), "g": (0, 255), "U": (1, 24), "R": (1, 100)}


def variants(config, count):
    rng = random.Random(1)
    for i in range(count):
        values = dict(config.get("varDefaults") or {})
        values["seed"] = i + 1
        for name in values:
            if name in RANGES:
                values[name] = rng.randint(*RANGES[name])
        if "a" in values and "b" in values:
            values["b"] = min(values["b"], values["a"] - 1)
        yield {k: {"value": v, "unit": ""} for k, v in values.items()}


def minimal_formula(table):
    n = len(table).bit_length() - 1
    names = [chr(65 + i) for i in range(n)]
    cover = logic.minimal_cover([i for i, v in enumerate(table) if v == 1], [i for i, v in enumerate(table) if v == "x"], n)
    terms = []
    for cube in cover:
        literals = []
        for k in range(n):
            bit = (min(cube) >> (n - 1 - k)) & 1
            if all(((m >> (n - 1 - k)) & 1) == bit for m in cube):
                literals.append(names[k] if bit else names[k] + "\u0305")
        terms.append("(" + " ∧ ".join(literals) + ")")
    return " ∨ ".join(terms) or "0"


def literal(template, env):
    return re.sub(r"^(\(0x\)\?|#\?|0\*)+", "", substitute(template, env))


def correct_answer(q, env, reveal):
    sol = q["solution"]
    if q["type"] == "text":
        return literal((sol.get("exact") or sol.get("patterns"))[0], env)
    if q["type"] == "gaps":
        return {k: literal(str(v), env) for k, v in reveal.items()}
    if q["type"] == "formula":
        return env["f4"] if "f4" in env else minimal_formula(env[sol["equivalentTo"]])
    if q["type"] == "choice":
        return reveal["correct"] if q.get("multiple") else reveal["correct"][0]
    return reveal


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_example_is_valid_and_solvable_for_many_variants(path):
    config = parse_config(path.read_text(encoding="utf-8"))
    assert validate_config(config) == []
    secrets = [d["name"] for d in config["derive"] if not d.get("public")]
    for variables in variants(config, 60 if config["derive"] else 1):
        browser, env = resolve_variables(config, variables)
        assert not [s for s in secrets if s in browser]
        for q in config["questions"]:
            reveal = grade_question(q, None, env)
            assert not reveal.error, (path.stem, q["id"], reveal.error)
            answer = correct_answer(q, env, reveal.reveal)
            if q["type"] == "text" and re.search(r"[\\()|]", answer):
                continue  # frei formulierter Regex ohne wörtliche Musterlösung
            graded = grade_question(q, answer, env)
            assert graded.state == "correct", (path.stem, q["id"], graded.state, graded.detail, variables)


@pytest.mark.parametrize("filename,qid,seed,expected", [
    ("20_wahrheitstabelle_ausfuellen.json", "tt", 7, [1, 1, 1, 0, 1, 1, 1, 1]),  # verschachtelte Überstriche
    ("24_gatterschaltung_formel.json", "f4", 177, [1, 1, 1, 1, 0, 0, 0, 0]),  # vier verschachtelte XOR-Gatter
])
def test_feedback_formula_can_be_used_as_answer(filename, qid, seed, expected):
    config = parse_config((EXAMPLE_DIR / filename).read_text(encoding="utf-8"))
    _, env = resolve_variables(config, {"seed": {"value": seed}})
    question = next(q for q in config["questions"] if q["id"] == qid)
    feedback = grade_question(question, None, env)
    assert feedback.explain.startswith("Y = ")
    formula = feedback.explain.removeprefix("Y = ")
    assert set(formula) <= set("ABC ∧∨()\u0305")
    assert logic.truth_table(formula, ["A", "B", "C"]) == expected
    answer = expected if qid == "tt" else formula
    assert grade_question(question, answer, env).state == "correct"


def test_mux_grades_saved_answers_and_reveals_overlined_input():
    config = parse_config((EXAMPLE_DIR / "23_multiplexer_demultiplexer.json").read_text(encoding="utf-8"))
    _, env = resolve_variables(config, {"seed": {"value": 7}})
    results, _, _ = grade_all(config, {"mux": ["1", "!C", "1", "1"]}, env)
    mux = next(r for r in results if r.id == "mux")
    assert mux.state == "correct"
    assert mux.reveal == ["1", "C̅", "1", "1"]
    old_ticket = dict(env, mc=["1", "!C", "1", "1"])
    results, _, _ = grade_all(config, {"mux": mux.reveal}, old_ticket)
    assert next(r for r in results if r.id == "mux").state == "correct"
