#!/usr/bin/env bash
# Mutation suite entry point (8 deliberately incomplete implementations).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p verification
exec "${PYTHON:-python3}" verifier/host/run_mutants.py --report verification/mutation.json
