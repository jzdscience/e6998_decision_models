"""Build, check or serve recorded evidence without starting model services."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_BUNDLE = PROJECT / "reports/decision-lab-2026-11-04"
DEFAULT_V1 = PROJECT / "reports/decision-lab-2026-11-02"
DEFAULT_FOLLOWUPS = PROJECT / "reports/decision-lab-followups-2026-11-10"
DEFAULT_LEARNABILITY = PROJECT / "reports/decision-lab-learnability-2026-11-15"
DEFAULT_BUDGET = PROJECT / "reports/decision-lab-budget-serving-2026-11-18"


def _learnability_summary(data: dict, sources: dict) -> dict:
    primary, matrix = data["primary"], data["matrix"]
    return {"populations": {name: pop["n"] for name, pop in data["populations"].items()},
            "configurations": len(data["configurations"]),
            "result_cells": sum(len(pop["cells"]) * len(data["design"]["modes"]) for pop in data["populations"].values()),
            "primary": {"population": primary["population"], "fallback": primary["fallback"], "fitting_labels": primary["labels"],
                        "difference_pp": primary["difference_pp"], "ci95_pp": primary["ci95_pp"]},
            "direct_matrix_cells": {"llm": len(matrix["llm_systems"]) * len(matrix["datasets"]),
                                    "cpu": len(matrix["cpu_systems"]) * len(matrix["datasets"])},
            "accepted_sources_rechecked": len(sources)}


def _budget_summary(data: dict, sources: dict) -> dict:
    budget = [data["accounting"]["budget"][str(rate)]["attempts_per_offer"] for rate in data["design"]["rates"]]
    totals, audit = data["totals"], data["audit"]
    return {"cells": totals["cells"], "offers": totals["offers"], "client_rejected": totals["client_rejected"],
            "errors": totals["errors"], "deadlines": totals["deadlines"], "conditions": data["design"]["conditions"],
            "rates_per_second": data["design"]["rates"], "slos_ms": data["design"]["slos_ms"],
            "budget_9b_attempts_per_offer": [min(s["min"] for s in budget), max(s["max"] for s in budget)],
            "independent_audit": {"status": audit["status"], "gates": audit["gates"], "checks": audit["checks"]},
            "accepted_sources_rechecked": len(sources)}


def _refit_summary(refit: dict) -> dict:
    return {"status": refit["status"], "embedding_matrices": refit["arrays"], "configurations": refit["configurations"],
            "candidate_pairs": refit["candidate_pairs"], "distinct_fitting_problems": refit["unique_problems"],
            "primary_difference_pp": refit["primary_difference_pp"], "primary_ci95_pp": refit["primary_ci95_pp"],
            "max_abs_coefficient_difference": max(refit["max_abs_coefficient_difference"].values()),
            "embeddings_regenerated_from_model_weights": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Create a new portable V2/V3 bundle from audited external evidence")
    build.add_argument("--evidence-root", type=Path, required=True)
    build.add_argument("--bundle", type=Path, required=True)
    build_followups = sub.add_parser("build-followups",
                                     help="Create a new portable follow-up bundle from accepted summaries and the 9B archive")
    build_followups.add_argument("--evidence-root", type=Path, required=True)
    build_followups.add_argument("--bundle", type=Path, required=True)
    build_followups.add_argument("--repo-root", type=Path, default=PROJECT)
    build_learnability = sub.add_parser("build-learnability",
                                        help="Create a new portable ANLI learnability and direct-accuracy bundle from tracked accepted files")
    build_learnability.add_argument("--bundle", type=Path, required=True)
    build_learnability.add_argument("--repo-root", type=Path, default=PROJECT)
    build_budget = sub.add_parser("build-budget-serving",
                                  help="Create a new portable budget-serving and Study 4 refit-status bundle from tracked accepted files")
    build_budget.add_argument("--bundle", type=Path, required=True)
    build_budget.add_argument("--repo-root", type=Path, default=PROJECT)
    check = sub.add_parser("check", help="Validate the portable V1/V2/V3, follow-up, learnability and budget-serving evidence")
    serve = sub.add_parser("serve", help="Launch the CPU viewer on localhost")
    for command in (check, serve):
        command.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
        command.add_argument("--v1-bundle", type=Path, default=DEFAULT_V1)
        command.add_argument("--followup-bundle", type=Path, default=DEFAULT_FOLLOWUPS)
        command.add_argument("--learnability-bundle", type=Path, default=DEFAULT_LEARNABILITY)
        command.add_argument("--budget-bundle", type=Path, default=DEFAULT_BUDGET)
    check.add_argument("--repo-root", type=Path, default=PROJECT,
                       help="Repository whose tracked accepted sources must rebuild the learnability and budget-serving "
                            "bundles byte for byte")
    serve.add_argument("--port", type=int, default=7860)
    serve.add_argument("--no-serving-animation", action="store_true",
                       help="Leave out the Serving animation tab built from the tracked serving reports")
    args = parser.parse_args(argv)
    if args.command == "serve" and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        if args.command == "build":
            from .evidence import build as build_bundle
            print(build_bundle(args.evidence_root, args.bundle))
        elif args.command == "build-followups":
            from .followups import build as build_followup_bundle
            print(build_followup_bundle(args.evidence_root, args.bundle, args.repo_root))
        elif args.command == "build-learnability":
            from .learnability import build as build_learnability_bundle
            print(build_learnability_bundle(args.repo_root, args.bundle))
        elif args.command == "build-budget-serving":
            from .serving_budget import build as build_budget_bundle
            print(build_budget_bundle(args.repo_root, args.bundle))
        elif args.command == "check":
            from .evidence import load_bundle
            from .followups import load_bundle as load_followups
            from .learnability import load_bundle as load_learnability, verify_sources
            from .serving_budget import load_bundle as load_budget, verify_sources as verify_budget_sources
            from ..v2.lab.bundle import load_bundle as load_v1
            current = load_bundle(args.bundle)
            original = load_v1(args.v1_bundle)
            followups = load_followups(args.followup_bundle)
            learnability = load_learnability(args.learnability_bundle)
            sources = verify_sources(args.learnability_bundle, args.repo_root)
            budget = load_budget(args.budget_bundle)
            budget_sources = verify_budget_sources(args.budget_bundle, args.repo_root)
            serving = followups["serving9b"]
            print(json.dumps({"status": "verified", "experiments": ["v1", *current["experiments"]],
                              "v1_saved_inputs": len(original["samples"]),
                              "followups": {"serving9b_cells": len(serving["cells"]),
                                            "serving9b_offers": serving["totals"]["offered"],
                                            "clinc_service_groups": len(followups["clinc_service"]["rows"]),
                                            "cpu_baseline_models": len(followups["cpu_baselines"]["rows"]),
                                            "cases": len(followups["cases"])},
                              "learnability": _learnability_summary(learnability, sources),
                              "budget_serving": _budget_summary(budget, budget_sources),
                              "study4_refit": _refit_summary(budget["refit"]),
                              "model_calls": 0}, indent=2))
        else:
            from .app import launch
            launch(args.bundle, args.v1_bundle, port=args.port, followup_bundle_dir=args.followup_bundle,
                   learnability_bundle_dir=args.learnability_bundle, budget_bundle_dir=args.budget_bundle,
                   serving_animation_root=None if args.no_serving_animation else PROJECT)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"Decision Lab: {exc}\n")
    return 0
