"""Evaluate a manifest. Private outputs are independent of the generating experiment."""

from __future__ import annotations

import gzip
import json
import re
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from .alignment import (
    PROMPT,
    SYSTEM,
    MappingError,
    ground_categories,
    parse_response,
    profiles,
    validate,
)
from .scoring import aggregate, describe, invalid, score
from .storage import atomic, compact, digest, load, save
from .tables import Invalid, load_reference, read_table

SCHEMA = 2
PROMPT_HASH = digest([SYSTEM, PROMPT])


def _directory(path: Path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("use a dedicated private output directory (mode 0700)")


def _judge(data, mapper, directory: Path, attempts: int):
    initial = PROMPT + compact(data)
    prompt = initial
    for attempt in range(1, attempts + 1):
        text = mapper(prompt)
        try:
            columns = parse_response(text, data)
            return columns, {"attempts": attempt, "request_sha256": digest([SYSTEM, prompt])}
        except MappingError as exc:
            # Judge responses can contain private categories. Never print them.
            save(directory / f"rejected-{attempt}.json", {"failure": str(exc), "answer": text})
            if attempt == attempts:
                raise
            prompt = initial + f"\nValidation failed ({attempt}): {exc}. Return the entire corrected JSON object."


def _alignment(base, spec, data, directory, mapper, replay, attempts):
    source = replay / spec["id"] / "mapping.json" if replay else directory / "mapping.json"
    expected = {"profiles_sha256": digest(data), "prompt_sha256": PROMPT_HASH}
    manual = None
    if spec.get("mapping") is not None:
        manual = load(base / spec["mapping"])
        if not isinstance(manual, dict) or "columns" not in manual:
            raise MappingError("a provided mapping must contain a columns array")
        expected.update({"harness": "provided", "mapping_sha256": digest(manual)})
    elif mapper is not None:
        expected.update(mapper.identity)
    if source.is_file():
        mapping = load(source)
        if any(mapping["mapper"].get(k) != v for k, v in expected.items()):
            raise MappingError("stale alignment or mapper mismatch, use a new output directory")
        if (manual is None) != (mapping["mapper"]["harness"] != "provided"):
            raise MappingError("mapping source changed")
        if mapping["columns"] != validate(mapping["columns"], data):
            raise MappingError("invalid cached mapping")
        if digest(mapping["columns"]) != mapping["columns_sha256"]:
            raise MappingError("cached mapping changed")
        return mapping
    if replay:
        raise MappingError("replay requires saved mappings for all valid submissions")
    if manual is not None:
        columns = validate(manual["columns"], data)
    elif mapper is not None:
        columns, info = _judge(data, mapper, directory, attempts)
        expected.update(info)
    else:
        raise MappingError("no saved mapping. Supply a mapping or a local mapper port")
    return {"mapper": expected, "columns": columns, "columns_sha256": digest(columns)}


def _range_values(data):
    """Allow a saved prompt to retain a numerically equivalent min/max spelling."""
    return {side: [{**p, "range": [Decimal(v) for v in p.get("range", ())]} for p in columns]
            for side, columns in data.items()}


def _case(base, ref, reference_sha, gt_profiles, spec, out, mapper, replay, attempts, reverse):
    directory = out / spec["id"]
    _directory(directory)
    meta = {"id": spec["id"], "group": spec["group"], "meta": spec.get("meta", {})}
    try:
        table = read_table(base, spec, ref.population)
    except Invalid as exc:
        data_sha = digest([reference_sha, "invalid", str(exc)])
        result = invalid(str(exc))
    else:
        data_sha = digest([reference_sha, table.columns, list(table.rows.items()), table.labels, table.id_column])
        result = None
    previous = (replay or out) / spec["id"] / "result.json"
    original = load(previous) if previous.is_file() else None
    if original and original["input_sha256"] != data_sha:
        raise ValueError("input changed, use a new evaluation directory")
    if replay and not original:
        raise ValueError("replay requires a result for every requested repeat")
    if result is None:
        presented = profiles(table)
        if reverse:
            presented = [{**entry, "id": i} for i, entry in enumerate(reversed(presented), 1)]
        data = {"gt": gt_profiles, "agent": presented}
        if original:
            saved = load(previous.parent / "profiles.json")
            if saved != data and _range_values(saved) != _range_values(data):
                raise MappingError("column profiles changed")
            data = saved
        mapping = _alignment(base, spec, data, directory, mapper, replay, attempts)
        if original and original["mapping_sha256"] != digest(mapping):
            raise MappingError("stored mapping does not match the original result")
        effective, suppressed = ground_categories(mapping["columns"], gt_profiles)
        save(directory / "mapping.json", mapping)
        save(directory / "effective_mapping.json", {"columns": effective, "suppressed_entries": suppressed})
        save(directory / "profiles.json", data)
        with (
            atomic(directory / "errors.jsonl.gz") as raw,
            gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=3) as errors,
        ):
            def emit(record):
                errors.write((json.dumps(record, separators=(",", ":")) + "\n").encode())

            # Restore CSV order for scoring and error coordinates after a position-sensitivity check.
            by_name = {c["agent"]: c for c in effective}
            result = score(ref, table, [by_name[name] for name in table.columns], emit=emit)
        result["mapping_sha256"] = digest(mapping)
        result["mapper"] = mapping["mapper"]
        result["suppressed_entries"] = suppressed
        result["effective_sha256"] = digest(effective)
    record = {**meta, **result, "input_sha256": data_sha}
    save(directory / "result.json", record)
    return record


def _runs(config):
    runs = []
    seen = set()
    for item in config["runs"]:
        key = item["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,200}", key) or key in seen:
            raise ValueError("each run needs a distinct safe ID")
        seen.add(key)
        if not isinstance(item.get("group"), str) or not item["group"]:
            raise ValueError("each run needs a nonempty group")
        runs.append({"id": key, "group": item["group"], "path": item["path"],
                     "meta": item.get("meta", {}), "variables": item.get("variables"),
                     "encoding": item.get("encoding", "utf-8-sig"), "mapping": item.get("mapping"),
                     "id_column": item.get("id_column", config.get("agent_id", "patient_id"))})
    if not runs:
        raise ValueError("no episodes to score")
    return runs


def inspect(manifest: Path):
    """Preflight produces aggregate counts only. A bad reference aborts the evaluation."""
    config = load(manifest)
    ref = load_reference(manifest.parent, config)
    counts = {}
    for run in _runs(config):
        try:
            read_table(manifest.parent, run, ref.population)
        except Invalid as exc:
            status = str(exc)
        else:
            status = "ok"
        counts[status] = counts.get(status, 0) + 1
    return {"population": len(ref.population), "gt_rows": len(ref.table.rows),
            "gt_columns": len(ref.table.columns), "runs": counts}


def evaluate(manifest: Path, out: Path, *, mapper=None, replay: Path | None = None,
             jobs=1, attempts=3, progress=None, reverse=False):
    if jobs < 1 or attempts < 1:
        raise ValueError("jobs and attempts must be positive")
    if replay is not None and (mapper is not None or replay.resolve() == out.resolve()):
        raise ValueError("replay is offline and needs a separate output directory")
    config = load(manifest)
    base = manifest.parent
    specs = _runs(config)
    ref = load_reference(base, config)
    gt_profiles = profiles(ref.table)
    reference_sha = digest([sorted(ref.population), ref.table.columns, list(ref.table.rows.items()), ref.table.labels])
    _directory(out)
    stamp = {"schema": SCHEMA, "reference_sha256": reference_sha, "manifest_sha256": digest(config)}
    if reverse:
        stamp["profile_order"] = "reverse_agent"
    lock = out / "evaluation.json"
    if lock.exists():
        if load(lock) != stamp:
            raise ValueError("manifest or reference changed, choose another output directory")
    elif any(out.iterdir()):
        raise ValueError("output directory is not empty")
    save(lock, stamp)

    def run(spec):
        try:
            result = _case(base, ref, reference_sha, gt_profiles, spec, out, mapper, replay, attempts, reverse)
        except MappingError as exc:
            if progress:
                progress(spec["id"], "mapper_error", str(exc))
            return None
        if progress:
            progress(result["id"], result["status"], result.get("reason", ""))
        return result

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        records = list(pool.map(run, specs))
    if None in records:
        raise MappingError("incomplete evaluation. Fix mapper errors and resume. No mean was computed")
    summary = {**stamp, "reference": describe(ref), "groups": aggregate(records), "runs": records,
               "skipped": config.get("skipped", [])}
    save(out / "summary.json", summary)
    return summary
