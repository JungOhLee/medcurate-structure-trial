import pytest

from medcurate.scoring.cohort import check_gold_header, include_all_reference, load_gold_cohort, score_cohort

from conftest import write_outputs


def test_gold_cohort(synth_task):
    gold = load_gold_cohort(synth_task)
    assert gold.included == {"SYN001", "SYN002", "SYN003"}
    assert gold.excluded == {"SYN004"}
    assert (gold.n_rows, gold.n_unrecognized) == (4, 0)


def test_gold_header_check(synth_task):
    h = check_gold_header(synth_task)
    assert h["missing_columns"] == [] and h["unused_columns"] == ["Exclusion_Reason"]


def test_cohort_f1(tmp_path, synth_task):
    # pred: SYN001, SYN002 (TP), SYN004 (gold-excluded FP), SYN009 (FP not in gold); FN: SYN003
    write_outputs(tmp_path, ["bmi"], [["SYN001", 1], ["SYN002", 1], ["SYN004", 1], [" SYN009 ", 1]])
    score, ids = score_cohort(tmp_path, synth_task, load_gold_cohort(synth_task))
    assert (score["tp"], score["fp"], score["fn"]) == (2, 2, 1)
    assert (score["fp_gold_excluded"], score["fp_not_in_gold"]) == (1, 1)
    assert score["precision"] == pytest.approx(0.5)
    assert score["recall"] == pytest.approx(2 / 3)
    assert score["f1"] == pytest.approx(4 / 7)
    assert ids["fn"] == ["SYN003"]
    # 2x2 over the gold table: kept SYN004 is the only gold-excluded patient, so TN = 0
    assert (score["tn"], score["n_gold_excluded"]) == (0, 1)
    assert score["specificity"] == pytest.approx(0.0)
    assert score["balanced_accuracy"] == pytest.approx((2 / 3 + 0) / 2)


def test_confusion_matrix_rewards_dropping_gold_excluded(tmp_path, synth_task):
    gold = load_gold_cohort(synth_task)
    write_outputs(tmp_path, ["bmi"], [["SYN001", 1], ["SYN002", 1], ["SYN003", 1]])   # drops SYN004
    score, ids = score_cohort(tmp_path, synth_task, gold)
    assert (score["tp"], score["fp"], score["fn"], score["tn"]) == (3, 0, 0, 1)
    assert score["specificity"] == pytest.approx(1.0) and score["mcc"] == pytest.approx(1.0)
    assert ids["tn"] == ["SYN004"]
    ref = include_all_reference(gold)                 # keep all four: P 3/4, R 1, specificity 0, MCC 0
    assert (ref["precision"], ref["recall"], ref["specificity"], ref["mcc"]) == pytest.approx((0.75, 1.0, 0.0, 0.0))
    assert ref["f1"] == pytest.approx(6 / 7)


def test_missing_cohort_scores_zero(tmp_path, synth_task):
    write_outputs(tmp_path, ["bmi"], None)
    score, _ = score_cohort(tmp_path, synth_task, load_gold_cohort(synth_task))
    assert score["status"].startswith("cohort_") and score["specificity"] == 0.0 and score["mcc"] == 0.0


def test_integer_ids_written_as_floats_still_match(tmp_path, synth_task, monkeypatch):
    gold = tmp_path / "gold.csv"
    gold.write_text("ID,Exclusion\n101,0\n102,0.0\n103,1\n")
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", str(gold))
    write_outputs(tmp_path / "out", ["bmi"], [["101.0", 1], ["102", 1]])
    score, _ = score_cohort(tmp_path / "out", synth_task, load_gold_cohort(synth_task))
    assert score["f1"] == pytest.approx(1.0)


def test_unrecognized_gold_flag_stops_scoring(tmp_path, synth_task, monkeypatch):
    gold = tmp_path / "gold.csv"
    gold.write_text("ID,Exclusion\nA,0\nB,yes\n")
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", str(gold))
    with pytest.raises(SystemExit):
        load_gold_cohort(synth_task)
    assert load_gold_cohort(synth_task, allow_unrecognized=True).n_unrecognized == 1


def test_empty_flag_can_mean_included(tmp_path, synth_task, monkeypatch):
    import dataclasses
    gold = tmp_path / "gold.csv"
    gold.write_text("ID,Exclusion\nA,0\nB,\nC,1\n")
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", str(gold))
    with pytest.raises(SystemExit):                                   # empty is not a recognized flag by default
        load_gold_cohort(synth_task)
    task = dataclasses.replace(synth_task, gold=dataclasses.replace(synth_task.gold, include_values=("0", "")))
    g = load_gold_cohort(task)
    assert (g.included, g.excluded, g.n_unrecognized) == ({"A", "B"}, {"C"}, 0)


def test_missing_cohort_scores_zero(tmp_path, synth_task):
    write_outputs(tmp_path, ["bmi"], None)
    score, _ = score_cohort(tmp_path, synth_task, load_gold_cohort(synth_task))
    assert score["status"] == "cohort_missing" and score["f1"] == 0 and score["fn"] == 3


def test_curated_table_patients_are_scored(tmp_path, synth_task):
    from medcurate.scoring.cohort import score_curated
    gold = load_gold_cohort(synth_task)
    score, _ = score_curated(tmp_path, synth_task, gold)
    assert score["status"] == "curated_missing" and score["recall"] == 0.0
    # the agent named its ID column its own way and wrote two rows for one patient
    (tmp_path / "curated_data.csv").write_text("pid,bmi\nSYN001,23.1\nSYN002,21.4\nSYN002,21.5\nSYN004,22.0\n")
    score, _ = score_curated(tmp_path, synth_task, gold)
    assert (score["id_column"], score["id_column_named"]) == ("pid", False)
    assert (score["n_pred"], score["tp"], score["fp_gold_excluded"], score["fn"], score["tn"]) == (3, 2, 1, 1, 0)
    (tmp_path / "curated_data.csv").write_text("연구별 환자 ID,pid\nSYN001,SYN004\n")
    assert score_curated(tmp_path, synth_task, gold)[0]["id_column"] == "연구별 환자 ID"   # the task's name wins
    (tmp_path / "curated_data.csv").write_text("bmi,height\n23.1,170\n")
    score, _ = score_curated(tmp_path, synth_task, gold)
    assert score["status"] == "curated_no_patient_id_column" and score["f1"] == 0.0
