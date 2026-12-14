"""Private-artifact hygiene and offline replay on an unrelated, synthetic CSV schema."""

from __future__ import annotations

import gzip
import json
from decimal import Decimal
from typing import ClassVar

import pytest

from medcurate.evaluation.alignment import (
    MappingError,
    parse_response,
    profiles,
    validate,
)
from medcurate.evaluation.discover import discover
from medcurate.evaluation.normalize import common, normalize
from medcurate.evaluation.pipeline import evaluate, inspect
from medcurate.evaluation.storage import compact, load, save, strict_json
from medcurate.evaluation.tables import (
    Invalid,
    Table,
    identifier,
    load_reference,
    read_table,
)


@pytest.mark.parametrize(("raw", "expected"), [
    ("2022.07.30", "2022-07-30"), (" 2022/7/3 ", "2022-07-03"),
    ("2022-07-30 00:00:00", "2022-07-30"), ("2022-07-30T00:00:00.000", "2022-07-30"),
    ("2022-07-30 01:00:00", "2022-07-30 01:00:00"), ("2021.02.29", "2021.02.29"),
    ("2021.2-03", "2021.2-03"), (" y ", 1), ("Yes", 1), ("TRUE", 1), ("양성", 1),
    (" n", 0), ("NO", 0), ("false", 0), ("음성", 0), ("2.0", 2), (".50", Decimal("0.5")),
    ("8.20", Decimal("8.2")), ("82e-1", Decimal("8.2")), ("  ", ""), ("Unknown", "unknown"),
    ("A  B", "a  b"), ("NaN", "nan"), ("+Inf", "+inf"),
])
def test_normalization(raw, expected):
    assert common(raw) == expected


def test_precise_transform_and_id():
    assert normalize(" Grade III ", {"map": {" Grade III ": "20.00"}, "scale": "0.1"}) == 2
    assert normalize("Grade III", {"map": {"grade iii": "3"}}) == "grade iii"
    assert normalize("", {"scale": 10}) == ""
    assert normalize("82.4", {"scale": 0.1}) != common("8.2")
    assert normalize("123456789012345678901234567891", {"scale": "0.01"}) == Decimal("1234567890123456789012345678.91")
    assert common("") != common("0") != common("unknown")
    assert identifier(" 0012.00 ") == "0012"
    assert identifier("12.0") == identifier("12")
    assert identifier("Ab.0") != identifier("ab.0")


@pytest.fixture
def manifest(tmp_path):
    # Raw can have repeated IDs and duplicate unrelated headers.
    (tmp_path / "raw.csv").write_text("key,n,n\nx17,1,1\nx17,1,2\nz7,3,4\n12.0,1,2\n19,3,4\n")
    (tmp_path / "truth.csv").write_text("subject,Air temp,Class,flag,reason\n"
                                       "12.0,21.50,1,,\nx17,9.70,,0,\nz7,,,1,omit\n19,,0,0,\n")
    (tmp_path / "submitted.csv").write_text("\ufeffwho,decide,value,extra\n x17 , ,97,1\n"
                                          "12,Y,215.0,2\nz7,Y,4,3\n")
    (tmp_path / "definitions.json").write_text(compact({"variables": [
        {"name": "value", "definition": "Air temperature in deci-degrees"}, {"name": "not_submitted"}]}))
    path = tmp_path / "study.json"
    save(path, {
        "population": [{"path": "raw.csv", "id": "key"}],
        "gt": {"path": "truth.csv", "id": "subject", "covers_population": True,
               "filter": {"column": "flag", "include": ["0", ""], "exclude": ["1"]},
               "columns": [{"column": "Air temp", "key": "temperature"}, {"column": "Class"}]},
        "agent_id": ["who", "key"],
        "runs": [
            {"id": "s1", "group": "case", "path": "submitted.csv", "variables": "definitions.json"},
            {"id": "s2", "group": "case", "path": "absent.csv"},
            {"id": "s3", "group": "bad", "path": "absent.csv"},
        ],
    })
    return path


GOOD = {"pairs": [{"agent": 2, "gt": 1, "transform": {"scale": "0.1"}}, {"agent": 1, "gt": 2}]}


class SyntheticMapper:
    identity: ClassVar = {"model": "synthetic", "harness": "stub", "temperature": 0}
    calls = 0

    def __call__(self, prompt):
        assert "Air temperature in deci-degrees" in prompt
        assert all(token not in prompt for token in ("x17", "z7", "reason", "not_submitted", "subject"))
        self.calls += 1
        return compact(GOOD)


def test_full_replay_and_artifacts(tmp_path, manifest):
    assert inspect(manifest) == {"population": 4, "gt_rows": 3, "gt_columns": 2,
                                 "runs": {"ok": 1, "missing_file": 2}}
    mapper = SyntheticMapper()
    dest = tmp_path / "run"
    expected = evaluate(manifest, dest, mapper=mapper, jobs=2)
    success, fail, _ = expected["runs"]
    assert success["rows"]["tp"] == success["columns"]["matched"] == 2
    assert success["rows"]["mcc"] == pytest.approx(-1 / 3)
    assert success["cells"]["both_blank"] == 1
    assert success["cells"]["observed_accuracy"] == 1
    assert success["cells"]["precision"] == 4 / 9
    assert success["cells"]["recall"] == 4 / 6
    assert success["cells"]["f1"] == pytest.approx(8 / 15)
    assert success["cells"]["gained_by_transform"] == 2
    assert fail["status"] == "invalid"
    assert fail["rows"]["specificity"] == fail["cells"]["f1"] == 0
    assert expected["groups"]["case"]["all"]["cells"]["f1"]["mean"] == pytest.approx(4 / 15)
    assert expected["groups"]["case"]["completed"]["cells"]["f1"]["mean"] == pytest.approx(8 / 15)
    assert expected["groups"]["bad"]["completed"] is None
    assert expected["groups"]["bad"]["all"]["cells"]["f1"]["sd"] is None
    assert "x17" not in compact(expected)
    errors = dest / "s1/errors.jsonl.gz"
    with gzip.open(errors) as f:
        events = [json.loads(row) for row in f]
    assert len(events) == 7
    assert {event[0] for event in events} == {"extra_column", "missing_row", "extra_row"}
    assert not (dest / "s2/mapping.json").exists()
    for file in dest.rglob("*"):
        assert file.stat().st_mode & 0o077 == 0
    assert evaluate(manifest, dest, mapper=mapper) == expected
    assert mapper.calls == 1
    assert evaluate(manifest, tmp_path / "audit", replay=dest) == expected
    assert errors.read_bytes() == (tmp_path / "audit/s1/errors.jsonl.gz").read_bytes()


def test_stale_replay_even_when_profiles_equal(tmp_path, manifest):
    dest = tmp_path / "run"
    evaluate(manifest, dest, mapper=SyntheticMapper())
    f = tmp_path / "submitted.csv"
    f.write_text(f.read_text().replace("97", "REPLACE").replace("215.0", "97").replace("REPLACE", "215.0"))
    for mode in ("same", "replay"):
        with pytest.raises(ValueError, match="input changed"):
            if mode == "same":
                evaluate(manifest, dest)
            else:
                evaluate(manifest, tmp_path / "again", replay=dest)


def test_reject_bad_judge_and_retry(tmp_path, manifest):
    class Broken(SyntheticMapper):
        def __call__(self, prompt):
            self.calls += 1
            return "I cannot do this"
    mapper = Broken()
    dest = tmp_path / "failed"
    with pytest.raises(MappingError):
        evaluate(manifest, dest, mapper=mapper, attempts=2)
    assert mapper.calls == 2 and not (dest / "summary.json").exists()
    assert (dest / "s1/rejected-2.json").is_file()
    assert not (dest / "s1/result.json").exists()
    summary = evaluate(manifest, dest, mapper=SyntheticMapper())
    assert summary["runs"][0]["status"] == "ok"
    mapping = load(dest / "s1/mapping.json")
    mapping["columns"][0]["gt"] = None
    save(dest / "s1/mapping.json", mapping)
    with pytest.raises(MappingError):
        evaluate(manifest, tmp_path / "new", replay=dest)


@pytest.mark.parametrize(("body", "issue"), [
    ("", "missing_header"), ("who,who\n1,2\n", "duplicate_header"),
    ("who,key\n12,12\n", "ambiguous_id_column"), ("z,v\n12,1\n", "missing_id_column"),
    ("who,z\n12,1\n12.0,2\n", "duplicate_id"), ("who,z\n ,0\n", "empty_id"),
    ("who,z\nnot-in-raw,0\n", "id_outside_population"), ("who,z\n12\n", "ragged_row"),
    ('who,z\n12,"bad\n', "unreadable_file"),
])
def test_invalid_agent(body, issue, tmp_path, manifest):
    (tmp_path / "submitted.csv").write_text(body)
    assert inspect(manifest)["runs"][issue] == 1


def test_input_contract_on_reference(manifest, tmp_path):
    cfg = load(manifest)
    cfg["gt"]["filter"]["include"] = ["0"]
    with pytest.raises(Invalid, match="unknown_filter_code"):
        load_reference(tmp_path, cfg)
    cfg["gt"]["filter"]["include"] = ["0", "", "1"]
    with pytest.raises(Invalid, match="invalid_filter_codes"):
        load_reference(tmp_path, cfg)
    cfg["gt"].pop("filter")
    cfg["gt"].pop("columns")
    (tmp_path / "truth.csv").write_text("subject,other\n12,7\n")
    with pytest.raises(Invalid, match="population_mismatch"):
        load_reference(tmp_path, cfg)
    cfg["gt"].pop("covers_population")
    ref = load_reference(tmp_path, cfg)
    assert len(ref.table.rows) == 1 and len(ref.population) == 4
    assert ref.table.columns == ("other",)


def test_invalid_variables_are_advisory(manifest, tmp_path):
    config = load(manifest)
    ref = load_reference(tmp_path, config)
    (tmp_path / "definitions.json").write_text("null")
    run = {**config["runs"][0], "id_column": "who"}
    table = read_table(tmp_path, run, ref.population)
    assert table.warnings == ["variables_ignored"] and not table.labels


def test_detect_unsafe_or_duplicate_run_ids(manifest, tmp_path):
    cfg = load(manifest)
    for unsafe in ("../other", ".", "s2", "/tmp/x"):
        cfg["runs"][0]["id"] = unsafe
        save(manifest, cfg)
        with pytest.raises(ValueError, match="distinct safe ID"):
            evaluate(manifest, tmp_path / "run")


def test_discover_honors_actual_episodes_and_pending(synth_task, tmp_path):
    root = tmp_path / "runs"
    wf = root / "saved" / "workflow.json"
    record = {"episodes": ["rep00", "rep01"], "cell": {
        "task": synth_task.name, "experiment": "arbitrary", "index": 0, "repeats": 3,
        "stages": [{"id": "final", "mode": "table"}], "model": {"name": "example"},
        "harness": {"name": "sample"}, "workflow": {"name": "new"}}}
    save(wf, record)
    save(wf.parent / "stages/final/episodes/rep00/result.json", {"status": "done"})
    cfg = discover(synth_task, root)
    assert len(cfg["runs"]) == 1 and cfg["skipped"][0]["reason"] == "pending"
    record["finished"] = "yes"
    save(wf, record)
    cfg = discover(synth_task, root)
    assert len(cfg["runs"]) == 2 and not cfg["skipped"]
    assert cfg["runs"][0]["path"].endswith("stages/final/episodes/rep00/workspace/output/curated_data.csv")


def test_untrusted_mappings():
    data = {"agent": [{"id": 1, "name": "a", "codes": ["x"]}, {"id": 2, "name": "b"}],
            "gt": [{"id": 1, "name": "label"}, {"id": 2, "name": "other"}]}
    unmatched = {"gt": 2, "agent": None}
    match = {"gt": 1, "agent": 1}
    for pair in [{**match, "agent": True}, {**match, "agent": 0}, {**match, "agent": 3},
                 {**match, "gt": 2}, {**match, "other": "ignored?"}]:
        with pytest.raises(MappingError):
            parse_response(compact({"pairs": [pair, unmatched]}), data)
    for transform in [{"formula": "x + y"}, {"scale": False}, {"scale": 0}, {"scale": "-1"}, {"scale": "NaN"},
                      {"map": {"": "1"}}, {"map": {"unknown": "0"}}, {"map": {"x": ""}}]:
        with pytest.raises(MappingError):
            parse_response(compact({"pairs": [{**match, "transform": transform}, unmatched]}), data)
    for pairs in ([match], [match, {**unmatched, "agent": 1}], [match, match]):
        with pytest.raises(MappingError):
            parse_response(compact({"pairs": pairs}), data)
    with pytest.raises(ValueError):
        strict_json('{"a":"one","a":"two"}')
    valid = parse_response(compact({"pairs": [match, unmatched]}), data)
    assert valid == [{"agent": "a", "gt": "label"}, {"agent": "b", "gt": None}]
    for columns in (valid[:1], valid + valid, [valid[0], {"agent": "b", "gt": "label"}]):
        with pytest.raises(MappingError):
            validate(columns, data)


def test_profile_omits_high_cardinality_text_and_dates():
    table = Table(("note", "day"), {f"private-id{i}": (f"private-text-{i}", "2021-01-01")
                                     for i in range(40)}, "id")
    payload = compact(profiles(table))
    assert "private-" not in payload and "2021" not in payload and "date" in payload


def test_observed_codes_override_a_conflicting_label():
    from medcurate.evaluation.alignment import ground_categories

    gt = [{"name": "direction", "label": "1=left, 2=right", "codes": ["L", "R"]}]
    raw = [{"agent": "side", "gt": "direction", "transform": {"map": {"l": "1", "R": "2", "Left": "L"}}},
           {"agent": "other", "gt": None}]
    effective, count = ground_categories(raw, gt)
    assert count == 2
    assert effective[0]["transform"]["map"] == {"Left": "L"}
    assert raw[0]["transform"]["map"]["R"] == "2"
    assert effective[1] == raw[1]
    assert ground_categories(effective, gt) == (effective, 0)


def test_reverse_profiles_and_reporting(tmp_path, manifest):
    from medcurate.evaluation.report import report_data, write_report
    from medcurate.evaluation.stability import compare_order

    class Reversed(SyntheticMapper):
        def __call__(self, prompt):
            self.calls += 1
            return compact({"pairs": [{"agent": 2, "gt": 1, "transform": {"scale": "0.1"}},
                                      {"agent": 3, "gt": 2}]})

    dest = tmp_path / "backwards"
    normal = evaluate(manifest, tmp_path / "forward", mapper=SyntheticMapper())
    result = evaluate(manifest, dest, mapper=Reversed(), reverse=True)
    assert result["groups"] == normal["groups"]
    assert result["profile_order"] == "reverse_agent"
    stability = compare_order(tmp_path / "forward", dest)
    assert stability["paired"]["n"] == 1
    assert stability["paired"]["agreement"] == 1 and stability["paired"]["same_pair"] == 2
    assert stability["groups"]["case"]["mean_absolute_difference"] == 0
    with pytest.raises(ValueError, match="original and reverse"):
        compare_order(dest, tmp_path / "forward")
    assert load(dest / "s1/profiles.json")["agent"][0]["name"] == "extra"
    assert evaluate(manifest, tmp_path / "audit", replay=dest, reverse=True) == result
    assert (dest / "s1/errors.jsonl.gz").read_bytes() == (tmp_path / "forward/s1/errors.jsonl.gz").read_bytes()
    with pytest.raises(ValueError, match="manifest or reference"):
        evaluate(manifest, dest)
    with pytest.raises(ValueError, match="each scored group"):
        report_data(normal, {"sections": [{"title": "x", "groups": ["case"]}]})
    result["runs"][0]["meta"] = {"private": "ALWAYS-HIDDEN"}
    result["runs"][0]["id_column"] = "ALWAYS-HIDDEN"
    result["runs"][0]["mapper"]["name"] = "ALWAYS-HIDDEN"
    page = tmp_path / "report.html"
    write_report(result, {"title": "</script><script>alert(1)</script>"}, page)
    text = page.read_text()
    assert "ALWAYS-HIDDEN" not in text
    assert "decide" not in text and "temperature" not in text and "x17" not in text
    assert "</script><script>alert(1)" not in text
    assert "https://" not in text and "http://" not in text
    with pytest.raises(ValueError, match="choose a new HTML"):
        write_report(result, {}, page)


def test_provided_mapping_does_not_call_judge(manifest, tmp_path):
    cfg = load(manifest)
    cfg["runs"][0]["mapping"] = "review.json"
    save(manifest, cfg)
    save(tmp_path / "review.json", {"columns": [
        {"agent": "value", "gt": "temperature", "transform": {"scale": "0.1"}},
        {"agent": "decide", "gt": "Class"}, {"agent": "extra", "gt": None}]})
    result = evaluate(manifest, tmp_path / "provided")
    assert result["runs"][0]["mapper"]["harness"] == "provided"
    assert result["runs"][0]["cells"]["f1"] == pytest.approx(8 / 15)


def test_range_fingerprint_is_stable_under_equivalent_decimal_spellings():
    from medcurate.evaluation.pipeline import _range_values

    t = Table(("x",), {"a": ("0.0",), "b": ("0",), "c": ("1.00",), "d": ("1.0",)}, "id")
    part = profiles(t)
    assert part == profiles(Table(t.columns, dict(reversed(t.rows.items())), t.id_column))
    assert _range_values({"gt": part}) == _range_values({"gt": [{**part[0], "range": ["0.00", "1"]}]})
    assert _range_values({"gt": part}) != _range_values({"gt": [{**part[0], "range": ["0.01", "1"]}]})


def test_changed_mapper_cannot_reuse_saved_results(tmp_path, manifest):
    dest = tmp_path / "initial"
    mapper = SyntheticMapper()
    evaluate(manifest, dest, mapper=mapper)
    mapper.identity = {"model": "another", "harness": "stub", "temperature": 0}
    with pytest.raises(MappingError):
        evaluate(manifest, dest, mapper=mapper)
    assert mapper.calls == 1


def test_a_failed_attempt_can_recover_in_same_run(tmp_path, manifest):
    class Flaky(SyntheticMapper):
        def __call__(self, prompt):
            self.calls += 1
            if self.calls == 1:
                return compact({"pairs": []})
            assert "Validation failed" in prompt
            return compact(GOOD)

    mapper = Flaky()
    result = evaluate(manifest, tmp_path / "recovered", mapper=mapper)
    assert result["runs"][0]["status"] == "ok" and result["runs"][0]["mapper"]["attempts"] == 2
    assert mapper.calls == 2


@pytest.mark.parametrize("body", [None, [], {}, {"columns": "invalid"}])
def test_bad_provided_mapping_never_falls_back_to_inference(tmp_path, manifest, body):
    cfg = load(manifest)
    cfg["runs"][0]["mapping"] = "review.json"
    save(manifest, cfg)
    save(tmp_path / "review.json", body)
    mapper = SyntheticMapper()
    with pytest.raises(MappingError):
        evaluate(manifest, tmp_path / "provided", mapper=mapper)
    assert mapper.calls == 0
    assert not (tmp_path / "provided/summary.json").exists()


def test_invalid_json_in_auxiliary_file_only_warns(tmp_path, manifest):
    (tmp_path / "definitions.json").write_text('[{"name":"value","definition":NaN}]')
    cfg = load(manifest)
    ref = load_reference(tmp_path, cfg)
    table = read_table(tmp_path, {**cfg["runs"][0], "id_column": "who"}, ref.population)
    assert not table.labels and table.warnings == ["variables_ignored"]
