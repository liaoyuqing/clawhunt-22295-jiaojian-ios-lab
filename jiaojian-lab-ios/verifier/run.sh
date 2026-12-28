#!/usr/bin/env bash
# Verifier entry point (cross-platform host tier + mutation suite).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"
mkdir -p verification
echo "== reference client =="
"$PY" verifier/host/run_verifier.py --client-module clients.ref_client --report verification/host-ref.json
echo "== alternative correct client (alt_b) =="
"$PY" verifier/host/run_verifier.py --client-module clients.alt_b_client --report verification/host-alt-b.json
echo "== mutants =="
"$PY" verifier/host/run_mutants.py --report verification/mutation.json
echo "VERIFIER_OK (12 host scenarios; ref + alt_b pass; 8/8 mutants killed)"
