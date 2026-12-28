#!/usr/bin/env bash
# Full verification: host tier on any OS, then XCTest/XCUITest only on macOS.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"
mkdir -p verification
echo "== seed regeneration (twice) =="
{
  "$PY" tools/gen_seed.py --seed 13282 --out verification/tmp-seed-a.json
  "$PY" tools/gen_seed.py --seed 13282 --out verification/tmp-seed-b.json
  cmp verification/tmp-seed-a.json verification/tmp-seed-b.json && echo "SEED_TWICE_IDENTICAL"
  cmp workspace/mock-api/data/seed.json verification/tmp-seed-a.json && echo "SEED_MATCHES_CHECKED_IN"
  cmp workspace/JiaoJianApp/seeds.json verification/tmp-seed-a.json && echo "BUNDLED_SEED_MATCHES"
  "$PY" -c "import hashlib,sys; sys.stdout.write('SEED_SHA256='+hashlib.sha256(open('verification/tmp-seed-a.json','rb').read()).hexdigest()+chr(10))"
} | tee verification/seed.log
echo "== reference patch =="
"$PY" tools/make_patch.py | tee verification/patch.log
echo "== package checks =="
"$PY" tools/check_package.py | tee verification/package.log
echo "== provenance =="
"$PY" tools/check_provenance.py | tee verification/provenance.log
echo "== host verifier: reference =="
"$PY" verifier/host/run_verifier.py --client-module clients.ref_client --report verification/host-ref.json | tee verification/host-ref.log
echo "== host verifier: alt_b =="
"$PY" verifier/host/run_verifier.py --client-module clients.alt_b_client --report verification/host-alt_b.json | tee verification/host-alt_b.log
echo "== mutants =="
"$PY" verifier/host/run_mutants.py --report verification/mutation.json | tee verification/mutants.log
echo "== host cold start (two fresh mock processes) =="
bash scripts/cold-start.sh
if [ "$(uname -s)" != "Darwin" ]; then
  echo "NOT_MACOS: host verification completed; xcodebuild tests were NOT run on this host."
  exit 0
fi
echo "== iOS cold start (xcodebuild test) =="
bash scripts/cold-start.sh | tee verification/cold-start-tail.log
echo "VERIFY_OK"
