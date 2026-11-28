"""Command-line interface: `vial-parser <command> ...`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, extractors
from .eval import evaluate, expected_path, snapshot
from .pipeline import parse
from .schema import LabReport


def _cmd_parse(args: argparse.Namespace) -> int:
    report = parse(args.file, args.extractor)
    print(report.model_dump_json(indent=2 if args.pretty else None, exclude_none=args.compact))
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    scores = evaluate(Path(args.corpus))
    if not scores:
        print(f"no <name>.pdf + <name>.expected.json pairs found under {args.corpus}", file=sys.stderr)
        return 1
    width = max(len(s.name) for s in scores)
    print(f"{'document':<{width}}  found     fields    extra")
    tot_exp = tot_match = tot_fields = tot_correct = 0
    for s in scores:
        tot_exp += s.expected
        tot_match += s.matched
        tot_fields += s.field_total
        tot_correct += s.field_correct
        if s.error:
            print(f"{s.name:<{width}}  ERROR  {s.error}")
            continue
        print(
            f"{s.name:<{width}}  {s.matched:>3}/{s.expected:<3}  {s.field_accuracy:>7.1%}  {len(s.extra):>5}"
        )
        if args.verbose:
            for name in s.missing:
                print(f"    missing: {name}")
            for name in s.extra:
                print(f"    extra:   {name}")
            for m in s.mismatches:
                print(f"    wrong:   {m}")
    recall = tot_match / tot_exp if tot_exp else 0.0
    accuracy = tot_correct / tot_fields if tot_fields else 0.0
    print(f"\ntotal: {recall:.1%} of results found, {accuracy:.1%} of fields correct")
    if args.min_accuracy is not None and accuracy < args.min_accuracy:
        return 1
    return 0


def _cmd_snapshot(args: argparse.Namespace) -> int:
    pdf = Path(args.file)
    out = expected_path(pdf)
    if out.exists() and not args.force:
        print(f"{out} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    out.write_text(json.dumps(snapshot(parse(pdf)), indent=2) + "\n", "utf-8")
    print(f"wrote {out}; check every value against the PDF before relying on it")
    return 0


def _cmd_schema(_: argparse.Namespace) -> int:
    print(json.dumps(LabReport.model_json_schema(), indent=2))
    return 0


def _cmd_extractors(_: argparse.Namespace) -> int:
    for e in extractors.EXTRACTORS:
        print(f"{e.id:<16} {e.description}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vial-parser", description=__doc__)
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("parse", help="parse a report and print it as JSON")
    sp.add_argument("file")
    sp.add_argument("--extractor", help="force a specific extractor instead of auto-detecting")
    sp.add_argument("--pretty", action="store_true", help="indent the JSON")
    sp.add_argument("--compact", action="store_true", help="leave out empty fields")
    sp.set_defaults(func=_cmd_parse)

    sp = sub.add_parser("eval", help="score the parser against a corpus with expected answers")
    sp.add_argument("corpus")
    sp.add_argument("-v", "--verbose", action="store_true", help="list every missing, extra and wrong field")
    sp.add_argument("--min-accuracy", type=float, help="exit 1 if field accuracy is below this (0-1)")
    sp.set_defaults(func=_cmd_eval)

    sp = sub.add_parser("snapshot", help="draft <name>.expected.json from the parser's output")
    sp.add_argument("file")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=_cmd_snapshot)

    sp = sub.add_parser("schema", help="print the output JSON Schema")
    sp.set_defaults(func=_cmd_schema)

    sp = sub.add_parser("extractors", help="list available extractors")
    sp.set_defaults(func=_cmd_extractors)

    sp = sub.add_parser("synth", help="generate synthetic reports with expected answers (needs [synth])")
    sp.add_argument("out_dir")
    sp.add_argument("--style", action="append", help="layout style; repeat for several (default: all)")
    sp.add_argument("--count", type=int, default=10, help="reports per style (default: 10)")
    sp.add_argument("--seed", type=int, default=0, help="first seed; output is deterministic per seed")
    sp.set_defaults(func=_cmd_synth)
    return p


def _cmd_synth(args: argparse.Namespace) -> int:
    from . import synth

    for style in args.style or synth.styles():
        paths = synth.generate(args.out_dir, style, args.count, args.seed)
        print(f"{style}: wrote {len(paths)} reports to {args.out_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
