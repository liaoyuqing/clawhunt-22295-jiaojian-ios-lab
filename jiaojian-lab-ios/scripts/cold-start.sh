#!/usr/bin/env bash
# Cold-start reproducibility. Host part runs on any OS with python3.
# The Xcode/XCTest part only runs on macOS (xcodebuild is not available elsewhere).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"
OUT="verification/cold-start.log"
mkdir -p verification
rm -rf verification/tmp-cold
mkdir -p verification/tmp-cold
{
  echo "# Cold-start reproducibility"
  echo "uname=$(uname -s)"
  echo "python=$($PY --version 2>&1)"
  for run in a b; do
    echo "---- host verifier run $run (fresh mock process, fresh client stores) ----"
    "$PY" verifier/host/run_verifier.py --client-module clients.ref_client \
      --report "verification/tmp-cold/report-$run.json" \
      --tmp-root "verification/tmp-cold/run-$run" | tail -n 1
  done
  A="$("$PY" verifier/host/repro_digest.py verification/tmp-cold/report-a.json)"
  B="$("$PY" verifier/host/repro_digest.py verification/tmp-cold/report-b.json)"
  echo "HOST_REPRO_DIGEST_A=$A"
  echo "HOST_REPRO_DIGEST_B=$B"
  if [ "$A" = "$B" ]; then echo "REPRODUCIBLE_HOST=YES"; else echo "REPRODUCIBLE_HOST=NO"; exit 1; fi
  if [ "$(uname -s)" = "Darwin" ]; then
    DEST="${JIAOJIAN_DEST:-platform=iOS Simulator,name=iPhone 16,OS=18.2}"
    "$PY" tools/gen_seed.py --seed 13282 --out verification/tmp-cold/seed.json > /dev/null
    for run in a b; do
      echo "---- xcodebuild cold start $run (/dev/null-style clean DerivedData + fresh mock) ----"
      "$PY" workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json \
        > "verification/tmp-cold/mock-$run.log" 2>&1 &
      MOCK_PID=$!
      for _ in $(seq 1 100); do grep -q JJ_MOCK_READY "verification/tmp-cold/mock-$run.log" && break; sleep 0.2; done
      rm -rf "verification/tmp-cold/DerivedData-$run"
      set +e
      xcodebuild test -project workspace/JiaoJianLab.xcodeproj -scheme JiaoJianLab \
        -destination "$DEST" -derivedDataPath "verification/tmp-cold/DerivedData-$run" \
        CODE_SIGNING_ALLOWED=NO > "verification/tmp-cold/xcodebuild-$run.log" 2>&1
      XCODE_STATUS=$?
      set -e
      kill "$MOCK_PID" 2>/dev/null || true
      wait "$MOCK_PID" 2>/dev/null || true
      echo "xcodebuild_run_${run}_exit=$XCODE_STATUS"
      grep -E "Executed [0-9]+ tests|TEST (SUCCEEDED|FAILED)" "verification/tmp-cold/xcodebuild-$run.log" | tail -n 4 || true
      if [ "$XCODE_STATUS" -ne 0 ]; then echo "XCODE_COLD_START=FAILED"; exit 1; fi
    done
    SUMA="$(grep -E "Executed [0-9]+ tests" verification/tmp-cold/xcodebuild-a.log | sed "s/ ([0-9.]* seconds)//g" | sort)"
    SUMB="$(grep -E "Executed [0-9]+ tests" verification/tmp-cold/xcodebuild-b.log | sed "s/ ([0-9.]* seconds)//g" | sort)"
    if [ "$SUMA" = "$SUMB" ]; then echo "REPRODUCIBLE=YES"; else echo "REPRODUCIBLE=NO"; exit 1; fi
  else
    echo "MACOS_REQUIRED_FOR_XCODE=1"
    echo "XCODE_COLD_START=NOT_RUN_ON_THIS_HOST"
    echo "REPRODUCIBLE=NOT_RUN_ON_THIS_HOST"
  fi
} > "$OUT" 2>&1
cat "$OUT"
