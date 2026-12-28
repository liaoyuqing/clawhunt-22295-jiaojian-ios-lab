#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the host verifier against 8 deliberately incomplete implementations.
Each mutant must FAIL at least one scenario. Exit 0 only when all are killed."""
import argparse
import json
import os
import sys
import tempfile

import run_verifier as rv

MUTANTS = [
    ("m_first_page_only", "only fetches the first page; ignores cursor"),
    ("m_stale_search", "stale search response overwrites the newer query"),
    ("m_new_key_on_retry", "retry generates a new Idempotency-Key"),
    ("m_412_overwrite", "412 overwrites or clears the local draft note"),
    ("m_missing_tube_submit", "submits even when expected tubes are missing"),
    ("m_unknown_enum_crash", "unknown status enum crashes list rendering"),
    ("m_restart_lose_draft", "restart loses draft / idempotency key / receipt"),
    ("m_hardcoded_rows", "serves hardcoded seed rows instead of server data"),
]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default=None)
    args = parser.parse_args(argv)
    tmp_root = tempfile.mkdtemp(prefix="jiaojian-mutants-")
    log_path = os.path.join(tmp_root, "mock-requests.jsonl")
    server = rv.MockServer(sys.executable, rv.SERVER_SCRIPT, rv.SEED_PATH, log_path)
    results = []
    try:
        server.wait_ready()
        for name, description in MUTANTS:
            module_name = "clients.mutants." + name
            client_cls = rv.load_client_class(module_name)
            report = rv.run_suite(server, client_cls, module_name,
                                   os.path.join(tmp_root, name), verbose=False)
            failing = [s["name"] for s in report["scenarios"] if not s["ok"]]
            killed = len(failing) > 0
            results.append({"mutant": name, "description": description,
                            "killed": killed, "failing_scenarios": failing,
                            "passed": report["passed"], "total": report["total"]})
            print("%s %s failing=%s" % ("KILLED" if killed else "SURVIVED", name, ",".join(failing) or "none"))
    finally:
        server.stop()
    killed_count = len([r for r in results if r["killed"]])
    summary = "MUTANTS_KILLED" if killed_count == len(results) else "MUTANTS_SURVIVED"
    print("%s %d/%d" % (summary, killed_count, len(results)))
    payload = {"summary": summary, "killed": killed_count, "total": len(results), "mutants": results}
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return 0 if killed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
