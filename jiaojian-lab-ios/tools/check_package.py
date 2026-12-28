#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static package checks for jiaojian-lab-ios. Standard library only."""
import hashlib
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
WORK = os.path.dirname(LAB)
CHECKS = []


def rel(path):
    return os.path.relpath(path, WORK).replace(os.sep, "/")


def check(condition, name, detail=""):
    CHECKS.append(name)
    if not condition:
        print("CHECK_FAIL " + name + (" " + detail if detail else ""))
        raise SystemExit(1)


def read(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def main():
    required = [
        "brief/task.md", "brief/feedback-r1.md", "brief/feedback-r2.md", "brief/feedback-r3.md",
        "brief/openapi.yaml", "brief/rubric.md",
        "workspace/JiaoJianLab.xcodeproj/project.pbxproj",
        "workspace/JiaoJianLab.xcodeproj/xcshareddata/xcschemes/JiaoJianLab.xcscheme",
        "workspace/JiaoJianApp/JiaoJianApp.swift", "workspace/JiaoJianApp/AppModel.swift",
        "workspace/JiaoJianApp/ContentView.swift", "workspace/JiaoJianApp/PickupDetailView.swift",
        "workspace/JiaoJianApp/ScanSheet.swift", "workspace/JiaoJianApp/ReceiptView.swift",
        "workspace/JiaoJianApp/Info.plist", "workspace/JiaoJianApp/seeds.json",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/Models.swift",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/APIClient.swift",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/SessionActor.swift",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/PickupRepository.swift",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/DraftStore.swift",
        "workspace/JiaoJianKit/Sources/JiaoJianKit/HandoverCoordinator.swift",
        "workspace/mock-api/server.py", "workspace/mock-api/data/seed.json",
        "solution/JiaoJianApp/AppModel.swift", "solution/JiaoJianKit/Sources/JiaoJianKit/Models.swift",
        "solution/JiaoJianKit/Sources/JiaoJianKit/APIClient.swift",
        "solution/JiaoJianKit/Sources/JiaoJianKit/SessionActor.swift",
        "solution/JiaoJianKit/Sources/JiaoJianKit/PickupRepository.swift",
        "solution/JiaoJianKit/Sources/JiaoJianKit/DraftStore.swift",
        "solution/JiaoJianKit/Sources/JiaoJianKit/HandoverCoordinator.swift",
        "solution/patch/0001-integrate-api.patch",
        "verifier/host/run_verifier.py", "verifier/host/run_mutants.py", "verifier/host/oracle.py",
        "verifier/host/repro_digest.py", "verifier/host/clients/ref_client.py",
        "verifier/host/clients/alt_b_client.py", "verifier/host/clients/CLIENT_CONTRACT.md",
        "verifier/ios/JiaoJianKitTests.swift", "verifier/ios/JiaoJianUITests.swift",
        "verifier/run.sh", "scripts/verify.sh", "scripts/cold-start.sh",
        "tools/gen_seed.py", "tools/make_patch.py",
        "PROVENANCE.md", "MANIFEST.md", "README.md",
    ]
    for mutant in ["m_first_page_only", "m_stale_search", "m_new_key_on_retry", "m_412_overwrite",
                   "m_missing_tube_submit", "m_unknown_enum_crash", "m_restart_lose_draft",
                   "m_hardcoded_rows"]:
        required.append("verifier/host/clients/mutants/" + mutant + ".py")
    missing = [p for p in required if not os.path.isfile(os.path.join(LAB, p))]
    check(not missing, "required_files_present", "missing=%r" % missing)

    # Seed: byte-stable regeneration and expected counts.
    out = os.path.join(tempfile.mkdtemp(prefix="jj-pkg-"), "seed.json")
    proc = subprocess.run([sys.executable, os.path.join(LAB, "tools", "gen_seed.py"),
                           "--seed", "13282", "--out", out], capture_output=True, text=True)
    check(proc.returncode == 0, "seed_generator_runs", proc.stderr)
    with open(out, "rb") as fh:
        fresh = fh.read()
    with open(os.path.join(LAB, "workspace", "mock-api", "data", "seed.json"), "rb") as fh:
        stored = fh.read()
    with open(os.path.join(LAB, "workspace", "JiaoJianApp", "seeds.json"), "rb") as fh:
        bundled = fh.read()
    check(fresh == stored, "seed_regeneration_byte_stable")
    check(stored == bundled, "bundled_seed_is_same_file")
    doc = json.loads(stored.decode("utf-8"))
    check(len(doc["pickups"]) == 64 and len(doc["sites"]) == 4 and len(doc["technicians"]) == 3,
          "seed_counts_64_4_3")
    tubes = [t for p in doc["pickups"] for t in p["tube_codes"]]
    check(len(tubes) == 113 and len(set(tubes)) == 113, "seed_unique_tubes_113")

    # Python compile for every shipped .py file.
    py_files = []
    for base, dirs, names in os.walk(LAB):
        dirs[:] = [d for d in dirs if d not in ("verification", "__pycache__", ".git")]
        for name in names:
            if name.endswith(".py"):
                py_files.append(os.path.join(base, name))
    for path in py_files:
        py_compile.compile(path, doraise=True)
    check(len(py_files) >= 25, "python_files_compile", "count=%d" % len(py_files))

    # Contract document completeness.
    spec = read(os.path.join(LAB, "brief", "openapi.yaml"))
    for token in ["/v1/session/refresh:", "/v1/pickups:", "/v1/pickups/{pickup_id}:", "/v1/handovers:",
                  "Idempotency-Key", "If-None-Match", "If-Match", "ETag", "Retry-After",
                  "next_cursor", "exceptions", "current", "snapshot_total"]:
        check(token in spec, "openapi_mentions_" + re.sub(r"[^a-zA-Z0-9]+", "_", token).strip("_"))

    # Xcode project structural sanity.
    pbx = read(os.path.join(LAB, "workspace", "JiaoJianLab.xcodeproj", "project.pbxproj"))
    check(pbx.count("{") == pbx.count("}") and pbx.count("(") == pbx.count(")"), "pbx_balanced")
    defined = set(re.findall(r"^\s*([0-9A-F]{24}) /\*", pbx, re.M))
    referenced = set(re.findall(r"\b([0-9A-F]{24})\b", pbx))
    check(defined and referenced <= defined, "pbx_ids_resolve", "missing=%r" % sorted(referenced - defined))
    for name in ["Models.swift", "APIClient.swift", "SessionActor.swift", "PickupRepository.swift",
                 "DraftStore.swift", "HandoverCoordinator.swift", "JiaoJianApp.swift", "AppModel.swift",
                 "ContentView.swift", "PickupDetailView.swift", "ScanSheet.swift", "ReceiptView.swift",
                 "JiaoJianKitTests.swift", "JiaoJianUITests.swift"]:
        check(name in pbx, "pbx_lists_" + name.replace(".", "_"))
    for product_type in ["application", "bundle.unit-test", "bundle.ui-testing"]:
        check("product-type." + product_type in pbx, "pbx_target_" + product_type)

    # Swift static checks: reference features present, prototype defects only in workspace.
    kit = os.path.join(LAB, "solution", "JiaoJianKit", "Sources", "JiaoJianKit")
    solution_text = ""
    for base, _, names in os.walk(os.path.join(LAB, "solution")):
        for name in names:
            if name.endswith(".swift"):
                solution_text += read(os.path.join(base, name))
    for token in ["actor SessionActor", "actor AuthorizedClient", "actor PickupRepository",
                  "actor DraftStore", "actor HandoverCoordinator", "Idempotency-Key", "If-Match",
                  "If-None-Match", "Retry-After", "nextCursor", "generation", "refreshCode",
                  "baseVersion", "If-Match", "isReadOnly", "exception_reason_required"]:
        check(token in solution_text, "solution_has_" + re.sub(r"[^a-zA-Z0-9]+", "_", token).strip("_"))
    check("LOCAL-0001" not in solution_text and "prefix(8)" not in solution_text,
          "solution_has_no_prototype_stub")
    workspace_text = ""
    for base, _, names in os.walk(os.path.join(LAB, "workspace")):
        for name in names:
            if name.endswith(".swift"):
                workspace_text += read(os.path.join(base, name))
    for token in ["prefix(8)", "LOCAL-0001", "Bundle.main.url(forResource: \"seeds\""]:
        check(token in workspace_text, "workspace_r0_defect_" + re.sub(r"[^a-zA-Z0-9]+", "_", token).strip("_"))

    # Verifier inventory.
    sys.path.insert(0, os.path.join(LAB, "verifier", "host"))
    import run_verifier
    import run_mutants
    check(len(run_verifier.SCENARIOS) == 12, "twelve_host_scenarios")
    check(len(run_mutants.MUTANTS) == 8, "eight_mutants")
    check(len(run_verifier.AC_MAP) == 12, "ac_map_complete")

    # Patch inventory.
    patch = read(os.path.join(LAB, "solution", "patch", "0001-integrate-api.patch"))
    sections = [line for line in patch.splitlines() if line.startswith("diff --git")]
    check(len(sections) == 6, "patch_changes_six_files", "count=%d" % len(sections))

    # Secret / credential scan across shipped text files.
    banned = ["cph" + "_", "gho" + "_", "ghp" + "_", "Authorization" + ": " + "Bearer"]
    hits = []
    for base, dirs, names in os.walk(LAB):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "verification")]
        for name in names:
            path = os.path.join(base, name)
            try:
                text = read(path)
            except UnicodeDecodeError:
                continue
            for token in banned:
                if token in text:
                    hits.append((rel(path), token))
    check(not hits, "no_credentials_or_bearer_literals", "%r" % hits)

    print("PACKAGE_OK checks=%d python_files=%d seed_sha256=%s" % (
        len(CHECKS), len(py_files), hashlib.sha256(stored).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
