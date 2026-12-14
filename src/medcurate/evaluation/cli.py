"""CLI for manifest discovery, validation, local mapping and offline replay."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from medcurate.config import load_local_env, load_task

from .claude import LocalClaude
from .discover import discover
from .pipeline import evaluate, inspect
from .report import write_report
from .stability import compare_order
from .storage import load, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("discover", help="read completed episodes from medcurate run metadata")
    build.add_argument("--task", required=True)
    build.add_argument("--runs", required=True, type=Path)
    build.add_argument("--manifest", required=True, type=Path)
    build.add_argument("--alias", action="append", default=[], help="additional accepted patient ID header")
    build.add_argument("--legacy", action="store_true", help="include earlier curate/extract cohort.csv runs")
    check = sub.add_parser("check", help="validate inputs and print counts only")
    check.add_argument("manifest", type=Path)
    run = sub.add_parser("run", help="score with new, provided or saved alignments")
    run.add_argument("manifest", type=Path)
    run.add_argument("--out", required=True, type=Path)
    source = run.add_mutually_exclusive_group()
    source.add_argument("--port", type=int, help="loopback vLLM port for local Claude Code")
    source.add_argument("--replay", type=Path, help="existing evaluation directory, no model calls")
    run.add_argument("--model", default="qwen38", help="local served model name")
    run.add_argument("--revision", default="", help="model revision for provenance")
    run.add_argument("--timeout", type=int, default=600, help="seconds per alignment attempt")
    run.add_argument("--jobs", type=int, default=1)
    run.add_argument("--reverse-agent", action="store_true", help="sensitivity check using reversed agent profiles")
    run.add_argument("--attempts", type=int, default=3, help="maximum attempts for schema errors")
    report = sub.add_parser("report", help="render a standalone aggregate HTML report")
    report.add_argument("summary", type=Path)
    report.add_argument("--out", required=True, type=Path)
    report.add_argument("--layout", type=Path, help="optional JSON display labels and section ordering")
    audit = sub.add_parser("compare-order", help="compare saved ordinary and reverse-order results")
    audit.add_argument("primary", type=Path)
    audit.add_argument("reverse", type=Path)
    audit.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    load_local_env()
    try:
        if args.action == "discover":
            if args.manifest.exists():
                parser.error("choose a new manifest path")
            cfg = discover(load_task(args.task), args.runs, legacy=args.legacy, aliases=args.alias)
            save(args.manifest, cfg)
            print(f"{len(cfg['runs'])} episodes, {len(cfg['skipped'])} skipped items")
        elif args.action == "check":
            print(json.dumps(inspect(args.manifest), indent=2))
        elif args.action == "compare-order":
            if args.out.exists():
                parser.error("choose a new order report path")
            save(args.out, compare_order(args.primary, args.reverse))
        elif args.action == "report":
            write_report(load(args.summary), load(args.layout) if args.layout else {}, args.out)
        else:
            mapper = (LocalClaude(args.model, args.port, revision=args.revision, timeout=args.timeout)
                      if args.port is not None else None)
            summary = evaluate(args.manifest, args.out, mapper=mapper, replay=args.replay, jobs=args.jobs,
                               attempts=args.attempts, reverse=args.reverse_agent, progress=lambda *msg: print(*msg, flush=True))
            print(f"Scored {len(summary['runs'])} episodes in {len(summary['groups'])} groups.")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{type(exc).__name__}: {exc}\n")
