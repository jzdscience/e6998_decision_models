#!/usr/bin/env bash
# CPU-only cpu-matrix-v1 entry point; uses the pinned .venv-cheap-baselines interpreter with one thread.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$REPO_ROOT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export TOKENIZERS_PARALLELISM=false RAYON_NUM_THREADS=1
cd "$REPO_ROOT"
exec "$REPO_ROOT/.venv-cheap-baselines/bin/python" -m decision_study.cpu_matrix "$@"
