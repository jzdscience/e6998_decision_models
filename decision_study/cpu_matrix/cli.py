"""Command line for cpu-matrix-v1. Every stage re-verifies its inputs; nothing is overwritten."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import zipfile

from ..cheap_baselines.encoder import EncoderError
from ..common import StudyError
from . import study
from .protocol import MatrixError


def _inputs(parser):
    parser.add_argument("--v2-dir", type=Path, required=True, help="pinned V2 prepared directory (data/ only is read)")
    parser.add_argument("--v3-dir", type=Path, required=True, help="pinned V3 prepared directory (data/ only is read)")
    parser.add_argument("--matrix-bundle", type=Path, required=True, help="accepted direct-matrix formal ZIP")
    parser.add_argument("--model-dir", type=Path, required=True, help="pinned all-MiniLM-L6-v2 files")
    parser.add_argument("--protocol", type=Path, default=None, help="protocol JSON (default configs/cpu_matrix_protocol.json)")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m decision_study.cpu_matrix", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="pin sources, parse fields, select nested budgets, audit leakage")
    prepare.add_argument("--output-dir", type=Path, required=True)
    _inputs(prepare)
    for name, text in (("preflight", "label-free token/chunk coverage and a hand-authored encoder smoke"),
                       ("encode", "one shared chunked MiniLM encoding of every unique field text"),
                       ("fit", "fit the eight classifiers, write 36,800 predictions, then freeze"),
                       ("evaluate", "after the freeze: access receipt, pinned gold, 12 cells and 36 intervals"),
                       ("audit", "replay, deterministic refit, encoder spot check and re-score"),
                       ("bundle", "export the audited evidence as a ZIP"),
                       ("status", "list which stages exist (no verification)")):
        stage = sub.add_parser(name, help=text)
        stage.add_argument("--output-dir", type=Path, required=True)
    run = sub.add_parser("run", help="all stages in order under one lock")
    run.add_argument("--output-dir", type=Path, required=True)
    _inputs(run)
    run.add_argument("--stop-after", choices=study.STAGE_ORDER, default="bundle")
    args = parser.parse_args(argv)
    try:
        if args.command in ("prepare", "run"):
            inputs = {"v2_dir": args.v2_dir, "v3_dir": args.v3_dir, "matrix_bundle": args.matrix_bundle,
                      "model_dir": args.model_dir, "protocol_path": args.protocol}
            if args.command == "prepare":
                result = study.prepare(args.output_dir, **inputs)
            else:
                result = study.run(args.output_dir, stop_after=args.stop_after, **inputs)
        elif args.command == "status":
            result = study.status(args.output_dir)
        else:
            result = getattr(study, args.command)(args.output_dir)
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True, default=str))
    except (MatrixError, StudyError, EncoderError, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print(f"BLOCKED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0
