import json

import pytest

from app.expr import ExprError, evaluate, substitute
from app.grading import ConfigError, grade_all, grade_question, parse_config, public_config, validate_config


def q(qtype, solution, **extra):
    return {"id": "q", "type": qtype, "solution": solution, **extra}


def score(question, answer, variables=None):
    return grade_question(question, answer, variables or {})


def test_expr_basic_and_safety():
    assert evaluate("2*a+sqrt(16)", {"a": 3}) == 10
    for evil in ("__import__('os')", "a.__class__", "2**100000", "open('x')", "[1]", "lambda: 1"):
        with pytest.raises(ExprError):
            evaluate(evil, {"a": 1})


def test_substitute_vars_and_expressions():
    assert substitute("{{a}} und {{=a*2}} {{x}}", {"a": 3.0}) == "3 und 6 {{x}}"
    assert substitute("{{a}}", {"a": "1.5"}, escape=lambda s: s.replace(".", r"\.")) == r"1\.5"


def test_choice_single_and_multi():
    single = q("choice", {"correct": ["b"]}, options=[{"id": "a"}, {"id": "b"}])
    assert score(single, "b").state == "correct"
    assert score(single, "a").state == "wrong"
    assert score(single, None).state == "empty"
    multi = q("choice", {"correct": ["a", "c"]}, multiple=True, options=[{"id": "a"}, {"id": "b"}, {"id": "c"}])
    assert score(multi, ["a", "c"]).score == 1
    assert score(multi, ["a"]).score == 0.5
    assert score(multi, ["a", "b", "c"]).score == 0.5
    assert score(multi, ["b"]).score == 0
    assert score(multi, ["a", "b"]).detail["wrong"] == ["b"]


def test_match_and_order():
    match = q("match", {"i1": "t1", "i2": "t2"})
    assert score(match, {"i1": "t1", "i2": "t2"}).score == 1
    assert score(match, {"i1": "t1", "i2": "t1"}).score == 0.5
    assert score(match, {}).state == "empty"
    order = q("order", ["a", "b", "c"])
    assert score(order, ["a", "b", "c"]).state == "correct"
    assert score(order, ["a", "c", "b"]).score == pytest.approx(1 / 3)


def test_text_regex_modes():
    sol = {"patterns": [r"\s*(8|acht)\s*bits?"], "flags": "i"}
    text = q("text", sol)
    assert score(text, "8 Bit").state == "correct"
    assert score(text, "ACHT bits").state == "correct"
    assert score(text, "80 Bit").state == "wrong"
    search = q("text", {"patterns": ["8"], "anchor": "search"})
    assert score(search, "es sind 8 Stück").state == "correct"
    reject = q("text", {"patterns": [".*"], "reject": [".*falsch.*"]})
    assert score(reject, "das ist falsch").score == 0
    both = q("text", {"patterns": ["a.*", ".*z"], "mode": "all", "partial": True})
    assert score(both, "abc").score == 0.5
    assert score(q("text", {"exact": ["Paris"], "flags": "i"}), " paris ").state == "correct"
    assert score(text, "   ").state == "empty"


def test_text_variable_in_pattern_is_escaped():
    question = q("text", {"patterns": ["{{a}}"]})
    assert score(question, "1.5", {"a": 1.5}).state == "correct"
    assert score(question, "125", {"a": 1.5}).state == "wrong"


def test_regex_timeout_does_not_hang():
    evil = q("text", {"patterns": ["(a+)+$"]})
    assert score(evil, "a" * 40 + "b").score == 0


def test_number_variants():
    assert score(q("number", {"value": 3.5, "tol": 0.1}), "3,55").state == "correct"
    assert score(q("number", {"value": 3.5, "tol": 0.1}), "3.7").state == "wrong"
    assert score(q("number", {"value": 100, "tol": 1, "tolMode": "percent"}), "100.9").state == "correct"
    assert score(q("number", {"value": 11, "base": 2}), "0b1011", {}).state == "correct"
    assert score(q("number", {"value": 11, "base": 2}), "11", {}).state == "wrong"
    assert score(q("number", {"value": 11}, base=2), "0b1011").state == "correct"
    assert score(q("number", {"value": "{{=a*b}}"}), "12", {"a": 3.0, "b": 4.0}).state == "correct"
    assert score(q("number", {"value": 5, "alternatives": [-5]}), "-5").state == "correct"
    assert score(q("number", {"value": 5}), "abc").state == "wrong"
    assert score(q("number", {"value": 5}), "").state == "empty"
    assert score(q("number", {"value": 5, "hints": True}), "9").detail["hint"] == "high"
    assert score(q("number", {"value": 5}), "nan").state == "wrong"


def test_numbers_gaps_value():
    numbers = q("numbers", {"values": {"x": 3, "y": "{{=a}}"}, "tol": 0.1})
    assert score(numbers, {"x": 3.05, "y": 2}, {"a": 2.0}).state == "correct"
    assert score(numbers, {"x": 3.05, "y": 5}, {"a": 2.0}).score == 0.5
    gaps = q("gaps", {"g1": "8", "g2": {"patterns": ["byte|Byte"]}}, text="[[g1]] [[g2]]")
    assert score(gaps, {"g1": "8", "g2": "Byte"}).state == "correct"
    assert score(gaps, {"g1": "8", "g2": ""}).score == 0.5
    value = q("value", {"equals": [1, 0, 1]})
    assert score(value, [1, 0, 1]).state == "correct"
    assert score(value, [1, 1, 1]).state == "wrong"
    assert score(q("value", {"equals": 1}), True).state == "wrong"


def test_grade_all_and_points():
    config = parse_config(json.dumps({"questions": [
        {"id": "a", "type": "number", "points": 3, "solution": {"value": 1}},
        {"id": "b", "type": "number", "points": 1, "solution": {"value": 2}},
    ]}))
    results, earned, maximum = grade_all(config, {"a": "1", "b": "9"}, {})
    assert (earned, maximum) == (3, 4)
    assert [r.state for r in results] == ["correct", "wrong"]


def test_public_config_hides_solutions():
    config = parse_config(json.dumps({"questions": [
        {"id": "a", "type": "choice", "options": [{"id": "x", "text": "X"}], "solution": {"correct": ["x"]},
         "explain": "weil"}]}))
    text = json.dumps(public_config(config))
    assert "solution" not in text and "weil" not in text and "correct" not in text


def test_validate_config_reports_problems():
    config = parse_config(json.dumps({"questions": [
        {"id": "a", "type": "text", "solution": {"patterns": ["("]}},
        {"id": "a", "type": "choice", "options": [{"id": "x"}], "solution": {"correct": ["y"]}},
        {"id": "c", "type": "gaps", "text": "[[g1]]", "solution": {}},
        {"id": "d", "type": "foo"},
    ]}))
    problems = " | ".join(validate_config(config))
    assert "ungültiger regulärer Ausdruck" in problems
    assert "mehrfach" in problems
    assert "nicht in options" in problems
    assert "Lücken" in problems
    assert "unbekannter Typ" in problems


def test_parse_config_errors():
    with pytest.raises(ConfigError):
        parse_config("{kaputt")
    with pytest.raises(ConfigError):
        parse_config("[]")
    assert parse_config("")["questions"] == []
