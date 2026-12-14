import csv
import json

import pytest

from medcurate.cli import main
from medcurate.scoring.report import score_run, to_markdown

HEADER = ("연구별 환자 ID", "bmi_kg_m2", "smoking")


def fake_run(make_run):
    return make_run({
        "rep00": (["bmi_kg_m2", "smoking"], [["SYN001", 1, 0], ["SYN002", 1, 0], ["SYN003", 1, 0]], HEADER),
        "rep01": (["bmi_kg_m2", "smoking"], [["SYN001", 1, 0], ["SYN004", 1, 0]], HEADER),
    })


def write_mapping(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def test_score_run_with_judge_and_human(make_run, synth_task):
    run = fake_run(make_run)
    judge_rows = [{"episode": e, "agent_variable": v, "gold_keys": k, "rationale": ""}
                  for e in ("rep00", "rep01") for v, k in (("bmi_kg_m2", "bmi"), ("smoking", "none"))]
    write_mapping(run / "m1" / "judge.csv", ["episode", "agent_variable", "gold_keys", "rationale"], judge_rows)
    human_rows = [{"episode": e, "agent_variable": v, "human_gold_keys": k}
                  for e in ("rep00", "rep01") for v, k in (("bmi_kg_m2", "bmi"), ("smoking", "recurrence"))]
    write_mapping(run / "m1" / "human.csv", ["episode", "agent_variable", "human_gold_keys"], human_rows)

    s = score_run(run, synth_task)
    assert s["gold"]["n_final_cohort"] == 3
    assert [e["m2"]["f1"] for e in s["episodes"]] == pytest.approx([1.0, 0.4])   # rep01: P 1/2, R 1/3
    assert s["m1"]["judge"]["precision"]["mean"] == pytest.approx(0.5)
    assert s["m1"]["judge"]["recall"]["mean"] == pytest.approx(1 / 3)
    assert s["m1"]["human"]["recall"]["mean"] == pytest.approx(2 / 3)
    assert s["m1"]["human"]["episodes_covering"] == {"bmi": 2, "tumor_size": 0, "recurrence": 2}
    assert s["m1_judge_vs_human"]["exact_agreement"] == pytest.approx(0.5)
    md = to_markdown(s)
    assert "M1 variables (human)" in md and "SYN0" not in md      # no patient IDs in the report


def test_cli_score_and_sheet_merge(make_run, capsys):
    run = fake_run(make_run)
    main(["m1-sheet", str(run)])
    sheet = run / "m1" / "human.csv"
    rows = list(csv.DictReader(open(sheet)))
    assert len(rows) == 4 and all(r["human_gold_keys"] == "" for r in rows)
    rows[0]["human_gold_keys"] = "bmi"
    write_mapping(sheet, list(rows[0].keys()), rows)
    main(["m1-sheet", str(run)])                                   # rebuilding keeps annotations
    assert list(csv.DictReader(open(sheet)))[0]["human_gold_keys"] == "bmi"
    main(["score", str(run)])
    summary = json.loads((run / "summary.json").read_text())
    assert summary["m1"]["human"]["n_unjudged"] == 3
    assert "M2 cohort" in capsys.readouterr().out


def test_untouched_human_sheet_is_not_scored(make_run):
    from medcurate.config import load_task
    from conftest import SYNTH
    run = fake_run(make_run)
    main(["m1-sheet", str(run)])                                   # every human_gold_keys cell empty
    assert score_run(run, load_task(str(SYNTH)))["m1"] == {}


def test_select_run_scores_m1_only(make_run, synth_task):
    run = make_run({"rep00": (["bmi_kg_m2", "smoking"], None, HEADER)}, mode="select")
    write_mapping(run / "m1" / "judge.csv", ["episode", "agent_variable", "gold_keys", "rationale"],
                  [{"episode": "rep00", "agent_variable": "bmi_kg_m2", "gold_keys": "bmi", "rationale": ""},
                   {"episode": "rep00", "agent_variable": "smoking", "gold_keys": "none", "rationale": ""}])
    s = score_run(run, synth_task)
    assert s["mode"] == "select" and s["m2"] is None and s["episodes"][0]["m2"] is None
    assert s["m1"]["judge"]["precision"]["mean"] == pytest.approx(0.5)
    md = to_markdown(s)
    assert "M2 cohort" not in md and "mode select" in md


def test_extract_run_scores_m2_and_fill(make_run, synth_task):
    header = ("연구별 환자 ID", "bmi", "tumor_size")                       # recurrence column missing
    rows = [["SYN001", 23, ""], ["SYN002", 21, 30], ["SYN003", "", ""], ["SYN004", 22, ""]]
    run = make_run({"rep00": (["bmi", "tumor_size"], rows, header)}, mode="extract", given_cohort=False)
    s = score_run(run, synth_task)
    assert s["m1"] == {} and s["episodes"][0]["m2"]["tp"] == 3
    x = s["extraction"]
    assert x["present"]["mean"] == pytest.approx(2 / 3)
    assert x["per_variable"]["bmi"]["fill"]["mean"] == pytest.approx(3 / 4)
    assert x["per_variable"]["tumor_size"]["fill"]["mean"] == pytest.approx(1 / 4)
    assert x["per_variable"]["recurrence"]["episodes_with_column"] == 0
    md = to_markdown(s)
    assert "Extraction fill per listed variable" in md and "SYN0" not in md


def test_extract_run_has_nothing_to_judge(make_run):
    run = make_run({"rep00": (["bmi"], [["SYN001", 1]], ("연구별 환자 ID", "bmi"))}, mode="extract")
    for cmd in (["judge", str(run), "--base-url", "http://127.0.0.1:1/v1", "--model", "m"], ["m1-sheet", str(run)]):
        with pytest.raises(SystemExit):
            main(cmd)


def test_old_runs_without_a_mode_are_curate_runs(make_run, synth_task):
    run = fake_run(make_run)                                       # run_config.json has no "mode"
    s = score_run(run, synth_task)
    assert s["mode"] == "curate" and s["m2"]["f1"]["n"] == 2
