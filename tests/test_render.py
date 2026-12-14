import shutil

import pytest

from medcurate.config import load_task
from medcurate.render import build_inputs, leak_terms, lint_descriptions

from conftest import SYNTH


@pytest.mark.parametrize("level", ["DB_overall", "DB_schema"])
def test_icc_task_renders_without_leftover_fields(level):
    task = load_task("icc_recurrence")
    inputs = build_inputs(task, level)
    assert "{{" not in inputs.context and "{{" not in inputs.prompt
    assert inputs.claude_md == inputs.context
    assert "/data/raw" in inputs.prompt                    # (path_to_raw_data) replaced
    assert "<!--" not in inputs.context + inputs.prompt   # maintainer notes stripped
    assert "연구별 환자 ID" in inputs.context               # contract names the ID column


def test_prompt_mode_puts_context_in_front_of_the_request():
    task = load_task("icc_recurrence")
    inputs = build_inputs(task, "DB_schema", context_mode="prompt")
    assert inputs.claude_md is None
    assert inputs.prompt.startswith("# Working environment")
    assert inputs.prompt.rstrip().endswith("추출해줘.")


def test_icc_descriptions_do_not_leak_gold_variables():
    task = load_task("icc_recurrence")
    assert {"recurrence", "cirrhosis", "microvascular", "ajcc", "ca 19-9"} <= leak_terms(task)
    assert lint_descriptions(task) == {}


def test_lint_catches_a_leak(tmp_path):
    d = tmp_path / "task"
    shutil.copytree(SYNTH, d)
    (d / "descriptions" / "DB_schema.md").write_text("Recurrence is recorded in the follow-up notes.\n")
    assert lint_descriptions(load_task(str(d))) == {"DB_schema": ["recurrence"]}


def test_unknown_description_level_is_an_error(synth_task):
    with pytest.raises(SystemExit):
        build_inputs(synth_task, "D9")


# sha256 of the curate-mode context as the first real run (job 177763) received it: splitting the template into
# parts for the other modes must not change a single byte of it.
CURATE_CONTEXT_SHA256 = {
    ("icc_recurrence", "DB_overall"): "b442868337ce0a6d6a1ff8a448f2c3667069b6817b2b9a861d8b1c14a1a75060",
    ("icc_recurrence", "DB_schema"): "771fdb78de3139a96726f0643025d69b5f35a83baace640aab8db1ad6fcb836c",
}


@pytest.mark.parametrize("key", sorted(CURATE_CONTEXT_SHA256))
def test_curate_context_is_unchanged(key):
    task, level = key
    assert build_inputs(load_task(task), level).sha256()["context"] == CURATE_CONTEXT_SHA256[key]


def test_select_mode_asks_for_variables_only():
    inputs = build_inputs(load_task("icc_recurrence"), "DB_schema", mode="select")
    c = inputs.context
    assert "{{" not in c and inputs.mode == "select"
    assert "Do not build the patient-level dataset" in c and "cohort.csv" not in c
    assert "# Variables to extract" not in c and c.rstrip().endswith("| form category |")


@pytest.mark.parametrize("given", [False, True])
def test_extract_mode_lists_every_gold_variable(given):
    task = load_task("icc_recurrence")
    c = build_inputs(task, "DB_schema", mode="extract", given_cohort=given).context
    assert "{{" not in c
    table = c.split("# Variables to extract")[1].split("# Data description")[0]
    for v in task.gold_variables():
        assert f"| {v.key} | {v.column}" in table
    assert ("/data/given/patients.csv" in c) is given
    assert ("Choose the patients" in c) is not given


def test_gold_definitions_reach_the_extract_prompt(tmp_path):
    d = tmp_path / "task"
    shutil.copytree(SYNTH, d)
    g = d / "gold_variables.toml"
    g.write_text(g.read_text().replace('key = "bmi"', 'key = "bmi"\ndefinition = "the latest before surgery"', 1))
    c = build_inputs(load_task(str(d)), "DB_schema", mode="extract").context
    assert "| bmi | BMI. the latest before surgery |" in c


def test_mode_errors(synth_task):
    with pytest.raises(SystemExit):
        build_inputs(synth_task, "DB_schema", mode="other")
    with pytest.raises(SystemExit):
        build_inputs(synth_task, "DB_schema", mode="select", given_cohort=True)
