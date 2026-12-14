from medcurate.contract import check_outputs, load_variables

from conftest import spec, write_outputs


def test_valid_outputs(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi")], [["SYN001", 23.1], ["SYN002", 21.4]])
    chk = check_outputs(tmp_path, synth_task.contract)
    assert chk.status == "ok"
    assert (chk.n_variables, chk.n_cohort_rows, chk.n_variables_incomplete) == (1, 2, 0)


def test_missing_log_and_variables(tmp_path, synth_task):
    write_outputs(tmp_path, None, [["SYN001", 1]], log=None)
    assert check_outputs(tmp_path, synth_task.contract).status == "invalid_variables+log"


def test_mismatch_and_duplicates_are_warnings(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi"), spec("age")], [["SYN001", 1], ["SYN001", 2], ["", 3]])
    chk = check_outputs(tmp_path, synth_task.contract)
    assert chk.status == "ok_with_warnings"
    assert chk.variables_not_in_cohort == ["age"]
    assert (chk.n_duplicate_ids, chk.n_empty_ids) == (1, 1)


def test_missing_descriptions_are_a_warning(tmp_path, synth_task):
    write_outputs(tmp_path, ["bmi"], [["SYN001", 1]])                       # bare names: still readable
    chk = check_outputs(tmp_path, synth_task.contract)
    assert chk.status == "ok_with_warnings" and chk.variables_ok
    assert chk.n_variables_incomplete == 1
    assert chk.missing_spec_fields == {"definition": 1, "source": 1, "method": 1, "values": 1}
    write_outputs(tmp_path, [spec("bmi", method="  ", values=None)], [["SYN001", 1]])
    assert check_outputs(tmp_path, synth_task.contract).missing_spec_fields == {"method": 1, "values": 1}


def test_tolerated_variable_formats(tmp_path, synth_task):
    write_outputs(tmp_path, {"variables": [spec("bmi")]}, [["SYN001", 1]])
    assert check_outputs(tmp_path, synth_task.contract).status == "ok"
    write_outputs(tmp_path, [{"definition": "no name"}], [["SYN001", 1]])
    assert check_outputs(tmp_path, synth_task.contract).status == "invalid_variables"


def test_description_values_are_kept_as_text(tmp_path):
    (tmp_path / "v.json").write_text('[{"name": " x ", "values": {"1": "yes", "0": "no"}, "unit_note": "none"}]')
    [v], problem = load_variables(tmp_path / "v.json")
    assert problem is None and v.name == "x"
    assert v.spec == {"values": '{"1": "yes", "0": "no"}', "unit_note": "none"}
    assert v.missing() == ["definition", "source", "method"]


def test_cohort_without_id_column(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi")], [["SYN001", 1]], header=("patient", "bmi"))
    chk = check_outputs(tmp_path, synth_task.contract)
    assert chk.status == "invalid_cohort"


def test_cp949_cohort_is_read(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi")], None)
    (tmp_path / "cohort.csv").write_bytes("연구별 환자 ID,bmi\nSYN001,1\n".encode("cp949"))
    assert check_outputs(tmp_path, synth_task.contract).status == "ok"


def test_select_mode_needs_no_cohort(tmp_path, synth_task):
    write_outputs(tmp_path, [spec("bmi")], None)
    assert check_outputs(tmp_path, synth_task.contract).status == "invalid_cohort"
    chk = check_outputs(tmp_path, synth_task.contract, mode="select")
    assert chk.status == "ok" and chk.mode == "select"


def test_extract_mode_checks_the_listed_columns(tmp_path, synth_task):
    header = ("연구별 환자 ID", "bmi", "other")
    write_outputs(tmp_path, [spec("bmi"), spec("other")], [["SYN001", 1, 2]], header=header)
    chk = check_outputs(tmp_path, synth_task.contract, mode="extract", expected=["bmi", "tumor_size"])
    assert chk.status == "ok_with_warnings"
    assert (chk.expected_missing, chk.unexpected_columns) == (["tumor_size"], ["other"])
