import pytest

from medcurate.scoring.variables import (agent_variable_specs, agent_variables, agreement, parse_keys,
                                         score_variables, spec_columns)

from conftest import spec, write_outputs

VALID = {"bmi", "tumor_size", "recurrence"}


def test_parse_keys():
    assert parse_keys("", VALID, "x") is None
    assert parse_keys("none", VALID, "x") == frozenset()
    assert parse_keys("bmi; recurrence", VALID, "x") == {"bmi", "recurrence"}
    with pytest.raises(SystemExit):
        parse_keys("bmi;age", VALID, "x")


def test_score_variables(synth_task):
    gold = synth_task.gold_variables()
    names = ["bmi_kg_m2", "bmi_category", "recurrence_and_size", "smoking", "new_var"]
    mapping = {("rep00", "bmi_kg_m2"): frozenset({"bmi"}),
               ("rep00", "bmi_category"): frozenset({"bmi"}),                      # many-to-one
               ("rep00", "recurrence_and_size"): frozenset({"recurrence", "tumor_size"}),  # one-to-many
               ("rep00", "smoking"): frozenset()}                                   # new_var: unjudged
    s = score_variables("rep00", names, mapping, gold)
    assert (s["n_matched"], s["n_unjudged"], s["n_covered"]) == (3, 1, 3)
    assert s["precision"] == pytest.approx(3 / 4)     # new_var is unjudged: left out
    assert s["recall"] == pytest.approx(1.0)
    assert s["group_recall"] == {"demographics": 1.0, "pathology": 1.0, "outcome": 1.0}


def test_variables_fall_back_to_cohort_header(tmp_path, synth_task):
    write_outputs(tmp_path, None, [["SYN001", 1, 2]], header=("연구별 환자 ID", "bmi", "size"))
    assert agent_variables(tmp_path, synth_task.contract) == (["bmi", "size"], "cohort_header_fallback")


def test_agreement():
    a = {("e", "x"): frozenset({"bmi"}), ("e", "y"): frozenset(), ("e", "z"): frozenset({"recurrence"}),
         ("e", "w"): None}
    b = {("e", "x"): frozenset({"bmi"}), ("e", "y"): frozenset({"bmi"}), ("e", "z"): frozenset({"tumor_size"}),
         ("e", "w"): frozenset()}
    r = agreement(a, b)
    assert r["n_items"] == 3                       # w is unjudged in a
    assert r["exact_agreement"] == pytest.approx(1 / 3)
    assert r["binary_agreement"] == pytest.approx(2 / 3)


def test_specs_for_the_judge_and_the_sheet(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi", note="self-reported"), spec("bmi"), "size"], [["SYN001", 1, 2]],
                  header=("연구별 환자 ID", "bmi", "size"))
    variables, source = agent_variable_specs(tmp_path, synth_task.contract)
    assert source == "variables_json" and [v.name for v in variables] == ["bmi", "size"]   # first entry wins
    cells = spec_columns(variables[0])
    assert cells["agent_definition"] == "bmi def" and cells["agent_other"] == "note: self-reported"
    assert spec_columns(variables[1]) == {"agent_definition": "", "agent_source": "", "agent_method": "",
                                          "agent_values": "", "agent_other": ""}
