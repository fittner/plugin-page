import pytest

from app import logic
from app.derive import DeriveError, resolve_variables
from app.grading import grade_question


def var(**values):
    return {k: {"value": v, "unit": ""} for k, v in values.items()}


def test_parse_and_truth_table_variants():
    assert logic.truth_table("A & B", ["A", "B"]) == [0, 0, 0, 1]
    assert logic.truth_table("a AND b", ["A", "B"]) == [0, 0, 0, 1]
    assert logic.truth_table("A·B + !A·!B", ["A", "B"]) == [1, 0, 0, 1]
    assert logic.truth_table("A ⊕ B", ["A", "B"]) == [0, 1, 1, 0]
    assert logic.truth_table("A NAND B", ["A", "B"]) == [1, 1, 1, 0]
    assert logic.truth_table("(A|B)'", ["A", "B"]) == [1, 0, 0, 0]
    assert logic.truth_table("A | B & C", ["A", "B", "C"])[0b011] == 1   # UND vor ODER
    for bad in ("", "A &", "(A", "A $ B", "A " * 200):
        with pytest.raises(logic.LogicError):
            logic.parse(bad)


def test_overlines_apply_to_whole_names_and_groups():
    text = logic.to_string(logic.parse("B2̅ ∧ B3̅"))
    assert text == "B̅2̅ ∧ B̅3̅"
    assert logic.truth_table(text, ["B2", "B3"]) == [1, 0, 0, 0]
    nand = logic.to_string(logic.parse("A NAND B"))
    assert nand == "".join(c + "\u0305" for c in "(A ∧ B)")
    assert logic.truth_table(nand, ["A", "B"]) == [1, 1, 1, 0]
    grouped = logic.overline("(A ∧ B) ∨ (B ∧ C)")
    assert logic.parse(grouped) == logic.parse("!((A & B) | (B & C))")


def test_gate_formulas_expand_xor_and_preserve_truth_tables():
    gates = ["AND", "OR", "NAND", "NOR", "XOR", "XNOR"]
    config = {"derive": [
        {"name": "fs", "fn": "gate_formulas", "args": [gates], "public": True},
        {"name": "nets", "fn": "netlists", "args": ["fs"]},
    ]}
    browser, env = resolve_variables(config, {})
    assert [[node["type"] for node in net["nodes"]] for net in env["nets"]] == [[g] for g in gates]
    formulas = dict(zip(gates, browser["fs"]["value"], strict=True))
    assert formulas["XOR"] == logic.to_string(logic.parse("A XOR B")) == "(A ∧ B̅) ∨ (A̅ ∧ B)"
    for gate, formula in formulas.items():
        assert set(formula) <= set("AB ∧∨()\u0305")
        assert logic.truth_table(formula, ["A", "B"]) == logic.truth_table(f"A {gate} B", ["A", "B"])


def test_netlist_collapses_negated_gates():
    net = logic.netlist("!(A & B) | C")
    assert [n["type"] for n in net["nodes"]] == ["NAND", "OR"] and net["inputs"] == ["A", "B", "C"]
    assert logic.netlist("!A")["nodes"][0]["type"] == "NOT"


def test_quine_mccluskey_and_subcubes():
    ones = [0, 1, 2, 5, 6, 7]
    cover = logic.minimal_cover(ones, [], 3)
    assert len(cover) == 3 and set().union(*cover) >= set(ones)
    assert logic.is_subcube({0, 1, 4, 5}, 3) and logic.is_subcube({0, 2}, 3)
    assert not logic.is_subcube({0, 3}, 3) and not logic.is_subcube({0, 1, 2}, 3)
    assert logic.minimal_cover([0, 2], [], 2) == [frozenset({0, 2})]
    assert logic.minimal_cover([1, 5], [3], 3)[0] == frozenset({1, 5})


def test_derive_is_deterministic_and_hides_secret():
    config = {"derive": [
        {"name": "nbin", "fn": "bin", "args": ["n", 8], "public": True},
        {"name": "nbits", "fn": "bits", "args": ["n", 8]},
        {"name": "s", "fn": "bin", "args": ["=n+1"]},
        {"name": "f", "fn": "randformula", "args": [["A", "B", "C"], 3], "public": True},
        {"name": "tt", "fn": "ttvals", "args": ["f", ["A", "B", "C"]]},
    ]}
    browser, env = resolve_variables(config, var(n=77.0, seed=5))
    assert browser["nbin"]["value"] == "01001101" and "nbits" not in browser and "tt" not in browser
    assert env["nbits"] == [0, 1, 0, 0, 1, 1, 0, 1] and env["s"] == "1001110"
    assert logic.truth_table(env["f"], ["A", "B", "C"]) == env["tt"]
    again = resolve_variables(config, var(n=77.0, seed=5))[1]
    other = resolve_variables(config, var(n=77.0, seed=6))[1]
    assert again["f"] == env["f"] and other["f"] != env["f"] or other["tt"] != env["tt"]


def test_derive_errors():
    with pytest.raises(DeriveError):
        resolve_variables({"derive": [{"name": "x", "fn": "nope"}]}, {})
    with pytest.raises(DeriveError):
        resolve_variables({"derive": [{"name": "x", "fn": "bin", "args": ["missing_var", 8]}]}, {})
    with pytest.raises(DeriveError):
        resolve_variables({"derive": [{"name": "x", "fn": "twos", "args": [200, 8]}]}, {})


def test_twos_hex_helpers():
    config = {"derive": [{"name": "t", "fn": "twos", "args": ["=0-b", 8]}, {"name": "h", "fn": "hex", "args": ["n"]},
                          {"name": "r", "fn": "rand_int", "args": [1, 6]}]}
    _, env = resolve_variables(config, var(b=45, n=255))
    assert env["t"] == "11010011" and env["h"] == "FF" and 1 <= env["r"] <= 6


def test_multi_sample_derivations_work_for_many_seeds():
    config = {"derive": [
        {"name": "gt", "fn": "gates2", "args": [4]}, {"name": "p1", "fn": "perm", "args": [4]}, {"name": "p2", "fn": "perm", "args": [4]},
        {"name": "fs", "fn": "gate_formulas", "args": ["gt"]}, {"name": "tts", "fn": "gate_tts", "args": ["gt"]},
        {"name": "i1", "fn": "invperm", "args": ["p1"]}, {"name": "i2", "fn": "invperm", "args": ["p2"]},
        {"name": "sol", "fn": "match3", "args": ["i1", "i2"]},
        {"name": "fp", "fn": "apply", "args": ["fs", "p1"]}, {"name": "tp", "fn": "apply", "args": ["tts", "p2"]},
        {"name": "nv", "fn": "rand_int", "args": [3, 4]}, {"name": "names", "fn": "names", "args": ["nv"]},
        {"name": "tt", "fn": "randtt", "args": [3, 2, 6]}, {"name": "mc", "fn": "mincount", "args": ["tt"]},
        {"name": "fx", "fn": "randformulas", "args": [3, ["A", "B", "C"], 3]},
    ]}
    for seed in range(1, 60):
        _, env = resolve_variables(config, var(seed=seed))
        for sym, answer in env["sol"].items():
            assert env["fp"][answer["f"]] == env["fs"][int(sym)] and env["tp"][answer["t"]] == env["tts"][int(sym)]
        assert len({tuple(logic.truth_table(f, ["A", "B", "C"])) for f in env["fx"]}) == 3


def test_value_equals_var_and_fraction():
    q = {"id": "q", "type": "value", "solution": {"equalsVar": "tt", "fraction": True}}
    assert grade_question(q, [1, 0, 1, 1], {"tt": [1, 0, 1, 1]}).state == "correct"
    assert grade_question(q, [1, 1, 1, 1], {"tt": [1, 0, 1, 1]}).score == 0.75
    assert grade_question(q, {"0": {"f": 1}}, {"tt": {"0": {"f": 1}, "1": {"f": 2}}}).score == 0.5
    assert grade_question(q, None, {"tt": [1]}).state == "empty"


def test_formula_equivalence_and_minimal_length():
    q = {"id": "q", "type": "formula", "solution": {"equivalentTo": "tt", "vars": ["A", "B", "C"], "maxLiterals": "lits"}}
    tt = logic.truth_table("A ∧ B ∨ C", ["A", "B", "C"])
    variables = {"tt": tt, "lits": 3}
    assert grade_question(q, "C ∨ A ∧ B", variables).state == "correct"
    assert grade_question(q, "C + A·B", variables).state == "correct"  # gespeicherte Antwort
    assert grade_question(q, "(A ∨ C) ∧ (B ∨ C)", variables).score == 0.5       # gleich, aber nicht minimal
    assert grade_question(q, "A ∧ B", variables).state == "wrong"
    assert grade_question(q, "A ∧ D", variables).detail["invalid"]
    dc = {"tt": [0, 0, 0, "x", 1, 1, 1, 1]}
    assert grade_question({"id": "q", "type": "formula", "solution": {"equivalentTo": "tt"}}, "A", dc).state == "correct"


def test_kmapcover_scoring():
    q = {"id": "q", "type": "kmapcover", "solution": {"tt": "tt"}}
    tt = [1, 1, 0, 0, 1, 1, 1, 1]  # minterms 0,1,4,5,6,7
    variables = {"tt": tt}
    best = grade_question(q, [[0, 1, 4, 5], [4, 5, 6, 7]], variables)
    assert best.state == "correct" and best.reveal
    assert grade_question(q, [[0, 1], [4, 5], [6, 7]], variables).score == 0.5       # überdeckt alles, aber nicht minimal
    assert grade_question(q, [[0, 1, 2, 3]], variables).detail["invalid"] == [0]   # enthält Nullen
    assert grade_question(q, [[0, 1, 4, 5]], variables).score == pytest.approx(4 / 6)   # richtig, aber unvollständig
    assert grade_question(q, [], variables).state == "empty"
