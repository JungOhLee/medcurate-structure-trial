"""Paired comparison of saved mappings, without exposing headers, profiles or patient rows."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from statistics import mean

from .storage import digest, load


def _by_target(root: Path, result):
    columns = load(root / result["id"] / "effective_mapping.json")["columns"]
    if digest(columns) != result["effective_sha256"]:
        raise ValueError("effective mapping changed")
    return {pair["gt"]: pair for pair in columns if pair["gt"] is not None}


def _compare(a, b, fields):
    counts = Counter()
    for key in fields:
        left, right = a.get(key), b.get(key)
        if left is None and right is None:
            counts["both_unmatched"] += 1
        elif left is None or right is None:
            counts["one_unmatched"] += 1
        elif left["agent"] != right["agent"]:
            counts["different_pair"] += 1
        else:
            counts["same_pair"] += 1
            if left.get("transform") != right.get("transform"):
                counts["changed_transform"] += 1
    return counts


def compare_order(primary: Path, reverse: Path) -> dict:
    """The reverse evaluation may be a subset. Pair by episode ID and verify exact inputs and mapper."""
    first, second = (load(folder / "summary.json") for folder in (primary, reverse))
    if (first.get("profile_order") is not None or second.get("profile_order") != "reverse_agent"
            or first["reference_sha256"] != second["reference_sha256"] or first["schema"] != second["schema"]):
        raise ValueError("need original and reverse-order evaluations of the same reference and schema")
    by_id = {r["id"]: r for r in first["runs"]}
    fields = [c["key"] for c in first["reference"]["by_column"]]
    observations = []
    for r in second["runs"]:
        original = by_id.get(r["id"])
        if not original or original["input_sha256"] != r["input_sha256"]:
            raise ValueError("input mismatch in order check")
        if r["status"] != "ok" or original["status"] != "ok":
            continue
        attrs = ("model", "version", "revision", "harness", "prompt_sha256", "temperature", "max_output_tokens")
        if (original["mapper"]["harness"] == "provided"
                or any(original["mapper"].get(k) != r["mapper"].get(k) for k in attrs)):
            raise ValueError("order check requires the same model and prompt")
        counts = _compare(_by_target(primary, original), _by_target(reverse, r), fields)
        observations.append((r["id"], original["group"], counts, original["cells"]["f1"], r["cells"]["f1"]))
    if not observations:
        raise ValueError("no valid pairs for the order check")

    def describe(cases):
        total = sum((row[2] for row in cases), Counter())
        differences = [abs(v - u) for _, _, _, u, v in cases]
        return {
            "n": len(cases), "gt_decisions": len(fields) * len(cases),
            **{k: total[k] for k in ("same_pair", "both_unmatched", "one_unmatched",
                                      "different_pair", "changed_transform")},
            "agreement": (total["same_pair"] + total["both_unmatched"]) / (len(fields) * len(cases)),
            "original_f1": mean(row[3] for row in cases), "reversed_f1": mean(row[4] for row in cases),
            "mean_absolute_difference": mean(differences), "max_absolute_difference": max(differences),
        }

    return {"paired": describe(observations),
            "groups": {key: describe([row for row in observations if row[1] == key])
                       for key in sorted({row[1] for row in observations})}}
