#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stable digest of a host-verifier report (timings excluded)."""
import hashlib
import json
import sys


def main():
    with open(sys.argv[1], "rb") as fh:
        report = json.loads(fh.read().decode("utf-8"))
    stable = {
        "client": report.get("client"),
        "passed": report.get("passed"),
        "total": report.get("total"),
        "scenarios": [
            {"name": s.get("name"), "ok": s.get("ok"), "facts": s.get("facts")}
            for s in report.get("scenarios", [])
        ],
    }
    blob = json.dumps(stable, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    print(hashlib.sha256(blob).hexdigest())
    return 0 if report.get("passed") == report.get("total") else 1


if __name__ == "__main__":
    raise SystemExit(main())
