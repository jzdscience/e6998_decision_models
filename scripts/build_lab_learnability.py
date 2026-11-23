#!/usr/bin/env python3
"""Build the portable ANLI learnability Lab bundle from tracked accepted files, then verify it.

CPU only and offline: it reads five small tracked inputs and the acceptance records that fix their
SHA-256, writes a new bundle directory and immediately reloads it and rebuilds it from the same
sources for a byte-for-byte comparison. It needs no external artifact root, GPU, network or model
weights, makes no model calls and refuses to overwrite an existing directory.

    python scripts/build_lab_learnability.py --bundle reports/decision-lab-learnability-2026-11-15
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from decision_study.common import StudyError  # noqa: E402
from decision_study.lab.learnability import build, load_bundle, verify_sources  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle", type=Path, required=True, help="New output directory (must not exist)")
    parser.add_argument("--repo-root", type=Path, default=ROOT, help="Repository holding the tracked accepted sources")
    args = parser.parse_args(argv)
    try:
        payload = build(args.repo_root, args.bundle)
        data = load_bundle(args.bundle)
        sources = verify_sources(args.bundle, args.repo_root)
    except (OSError, StudyError) as exc:
        parser.exit(2, f"build_lab_learnability: {exc}\n")
    primary = data["primary"]
    print(json.dumps({"status": "built_and_verified", "payload": str(payload),
                      "primary_difference_pp": primary["difference_pp"], "primary_ci95_pp": primary["ci95_pp"],
                      "accepted_sources": sources, "model_calls": 0}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
