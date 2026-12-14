"""Examples use invented records only."""

from __future__ import annotations

import pytest

from medcurate.evaluation.alignment import profiles, validate
from medcurate.evaluation.scoring import describe, score
from medcurate.evaluation.tables import Reference, read_table


def test_stage_definition_example(tmp_path):
    """Section C of the design, including the unmatched columns, two wrong patients and three errors."""
    (tmp_path / "gold.csv").write_text("""patient_id,surgery_date,age,sex,hbv,preop_afp,tumor_size,tumor_number,mvi,es_grade,recurrence_2y,recurrence_date,last_followup_date
P01,2021-03-15,58,1,1,8.2,3.1,1,0,II,0,,2024-05-20
P02,2021-06-02,64,1,1,152.3,5.4,1,1,III,1,2022-01-10,2023-11-02
P03,2021-08-19,71,0,0,,2.2,1,0,II,0,,2024-02-01
P07,2022-02-14,62,1,1,1210.0,7.8,2,1,IV,1,2022-07-30,2024-10-01
P08,2021-11-30,76,0,0,4.5,2.9,1,0,I,0,2024-03-18,2024-12-10
""")
    (tmp_path / "agent.csv").write_text("""patient_id,surgery_date,age,sex,hbsag_positive,hcv_ab_positive,afp_preop,hospital_code,tumor_size_mm,microvascular_invasion,tumor_grade,recurrence,last_visit_date
P01,2021-03-15,58,1,1,0,8.20,H01,31,0,2,1,2024-05-20
P02,2021-06-02,64,1,1,0,152.3,H01,54,1,III,1,2023-11-02
P05,2021-07-12,67,1,0,0,3.1,H01,38,0,,0,2024-03-04
P06,2022-09-05,49,0,1,0,6.7,H01,25,0,II,0,2023-12-20
P08,2021-11-30,77,0,0,0,4.5,H01,29,0,I,1,2024-12-10
""")
    universe = frozenset(f"P{i:02}" for i in range(1, 9))
    gold = read_table(tmp_path, {"path": "gold.csv"}, universe, gold=True)
    agent = read_table(tmp_path, {"path": "agent.csv"}, universe)
    alignment = ["surgery_date", "age", "sex", "hbv", None, "preop_afp", None, "tumor_size", "mvi",
                 "es_grade", "recurrence_2y", "last_followup_date"]
    mapping = [{"agent": name, "gt": gt} for name, gt in zip(agent.columns, alignment, strict=True)]
    mapping[7]["transform"] = {"scale": 0.1}
    mapping[9]["transform"] = {"map": {"2": "II"}}
    columns = validate(mapping, {"gt": profiles(gold), "agent": profiles(agent)})
    errors = []
    ref = Reference(gold, universe)
    result = score(ref, agent, columns, emit=errors.append)
    assert result["columns"]["f1"] == pytest.approx(10 / 12)
    assert result["rows"]["mcc"] == pytest.approx(-1 / 15)
    assert result["rows"]["specificity"] == 1 / 3
    assert result["rows"]["f1"] == 0.6
    assert describe(ref)["include_all"]["f1"] == pytest.approx(10 / 13)
    cells = result["cells"]
    assert cells["f1"] == cells["precision"] == cells["recall"] == 0.45
    assert (cells["correct"], cells["overlap"], cells["wrong"], cells["value_accuracy"]) == (27, 30, 3, 0.9)
    assert (cells["missing_rows"], cells["missing_columns"]) == (24, 6)
    assert (cells["extra_rows"], cells["extra_columns"]) == (24, 6)
    assert len(errors) == 63
    assert sum(e[0] == "wrong_value" for e in errors) == 3


def test_cell_accounting_on_partial_overlaps():
    from itertools import product

    from medcurate.evaluation.tables import Table

    universe = frozenset("ABCD")
    gold = Table(("x", "y"), {"A": ("1", ""), "B": ("no", "2"), "C": ("3", "X")}, "id")
    reference = Reference(gold, universe)
    for n, mask in product(range(3), range(16)):
        predictions = Table(("X", "Y", "extra"),
                            {k: ("yes", "", "0") for i, k in enumerate("DCBA") if mask & (1 << i)}, "pid")
        mapping = [{"agent": name, "gt": gold.columns[i] if i < n else None}
                   for i, name in enumerate(predictions.columns)]
        errors = []
        result = score(reference, predictions, mapping, emit=errors.append)
        counts = result["cells"]
        common = len(predictions.rows.keys() & gold.rows.keys())
        assert counts["correct"] == (n if "A" in predictions.rows else 0)
        assert counts["overlap"] == common * n
        assert counts["gt"] == counts["overlap"] + counts["missing_columns"] + counts["missing_rows"]
        assert counts["agent"] == counts["overlap"] + counts["extra_columns"] + counts["extra_rows"]
        assert len(errors) == len(set(errors)) == counts["gt"] + counts["agent"] - counts["overlap"] - counts["correct"]
        for key in ("recall", "precision"):
            assert counts[key] == pytest.approx(result["rows"][key] * result["columns"][key] * counts["value_accuracy"])


def test_empty_and_zero_are_different():
    from medcurate.evaluation.tables import Table

    gold = Table(("answer",), {"A": ("",), "B": ("0",), "C": ("",), "D": ("N",)}, "id")
    submitted = Table(("flag",), {"A": ("no",), "B": ("",), "C": (" ",), "D": ("false",)}, "id")
    result = score(Reference(gold, frozenset("ABCD")), submitted, [{"agent": "flag", "gt": "answer"}])
    cells = result["cells"]
    assert cells["both_blank"] == cells["both_filled_correct"] == cells["gt_blank"] == cells["agent_blank"] == 1
    assert cells["correct"] == 2 and cells["wrong"] == 2 and cells["observed"] == 2
    assert cells["observed_accuracy"] == cells["filled_f1"] == cells["f1"] == 0.5
