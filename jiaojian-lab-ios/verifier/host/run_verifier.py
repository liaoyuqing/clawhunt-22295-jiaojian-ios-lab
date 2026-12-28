#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-platform host verifier for the JiaoJian lab.

Starts the real mock API (workspace/mock-api/server.py) as a subprocess and
grades a client core through the public contract only. The oracle in
oracle.py recomputes visible rows, scan sets and receipts from server truth
and the HTTP request log, never from client internals.

Usage:
  python verifier/host/run_verifier.py --client-module clients.ref_client
  python verifier/host/run_verifier.py --client-module clients.alt_b_client --report verification/host-alt_b.json
"""
import argparse
import hashlib
import importlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

HOST_DIR = os.path.dirname(os.path.abspath(__file__))
LAB_ROOT = os.path.dirname(os.path.dirname(HOST_DIR))
SERVER_SCRIPT = os.path.join(LAB_ROOT, "workspace", "mock-api", "server.py")
SEED_PATH = os.path.join(LAB_ROOT, "workspace", "mock-api", "data", "seed.json")
SEED_GEN = os.path.join(LAB_ROOT, "tools", "gen_seed.py")
OPEN = ("pending", "collected")

if HOST_DIR not in sys.path:
    sys.path.insert(0, HOST_DIR)

import oracle  # noqa: E402
from chttp import http_json  # noqa: E402


class CheckFailure(AssertionError):
    pass


def ensure(condition, message):
    if not condition:
        raise CheckFailure(message)


def load_client_class(module_name):
    if HOST_DIR not in sys.path:
        sys.path.insert(0, HOST_DIR)
    module = importlib.import_module(module_name)
    return module.Client


class MockServer:
    def __init__(self, python_exe, server_script, seed_path, log_path):
        self.log_path = log_path
        self.stderr_tail = []
        self.proc = subprocess.Popen(
            [python_exe, server_script, "--port", "0", "--data", seed_path, "--log-file", log_path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        self._stdout_q = queue.Queue()
        self.port = None
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()

    def _pump_stdout(self):
        try:
            for line in self.proc.stdout:
                self._stdout_q.put(line)
        except Exception:
            pass

    def _pump_stderr(self):
        try:
            for line in self.proc.stderr:
                self.stderr_tail.append(line.rstrip())
                if len(self.stderr_tail) > 50:
                    self.stderr_tail.pop(0)
        except Exception:
            pass

    def wait_ready(self, timeout=20.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = self._stdout_q.get(timeout=0.2)
            except queue.Empty:
                if self.proc.poll() is not None:
                    raise RuntimeError("mock server exited early rc=%r stderr=%r" % (self.proc.returncode, self.stderr_tail))
                continue
            if "JJ_MOCK_READY" in line:
                for token in line.split():
                    if token.startswith("port="):
                        self.port = int(token.split("=", 1)[1])
                if self.port:
                    return self.port
        raise RuntimeError("mock server did not become ready; stderr=%r" % (self.stderr_tail,))

    def stop(self):
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


class Ctx:
    def __init__(self, base_url, seed_doc, tmp_root, client_cls, python_exe):
        self.base_url = base_url
        self.seed = seed_doc
        self.tmp_root = tmp_root
        self.client_cls = client_cls
        self.python_exe = python_exe
        self.bootstrap = seed_doc["session"]["bootstrap_refresh_code"]

    def admin(self, method, path, body=None):
        r = http_json(self.base_url, method, "/_admin/" + path, body=body)
        ensure(r.status == 200, "admin %s %s failed: status=%r data=%r error=%r" % (method, path, r.status, r.data, r.error))
        return r.data

    def reset(self, ttl_ms=60000):
        self.admin("POST", "reset", {"token_ttl_ms": ttl_ms})

    def state(self):
        return self.admin("GET", "state")

    def log(self):
        return self.admin("GET", "log")["entries"]

    def set_faults(self, rules):
        return self.admin("POST", "faults", {"rules": rules})

    def pickup(self, pickup_id):
        for pickup in self.state()["pickups"]:
            if pickup["id"] == pickup_id:
                return pickup
        return None

    def new_store(self, name):
        path = os.path.join(self.tmp_root, "stores", name)
        os.makedirs(path, exist_ok=True)
        return path

    def make_client(self, store_dir):
        return self.client_cls(self.base_url, store_dir, self.bootstrap)

    def choose_pickup(self, min_tubes=1, exclude=()):
        state = self.state()
        pool = [p for p in state["pickups"] if p["status"] in OPEN
                and len(p["tube_codes"]) >= min_tubes and p["id"] not in exclude]
        pool.sort(key=lambda p: p["id"])
        ensure(bool(pool), "no suitable open pickup with >= %d tubes" % min_tubes)
        return pool[0]


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------

def s01_seed_contract(ctx):
    ctx.reset()
    regenerated = []
    for index in range(2):
        out_path = os.path.join(ctx.tmp_root, "seed_check_%d.json" % index)
        proc = subprocess.run([ctx.python_exe, SEED_GEN, "--seed", "13282", "--out", out_path],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        ensure(proc.returncode == 0, "gen_seed failed: %r" % proc.stderr)
        with open(out_path, "rb") as fh:
            regenerated.append(fh.read())
    with open(SEED_PATH, "rb") as fh:
        checked_in = fh.read()
    ensure(regenerated[0] == regenerated[1], "seed generation is not byte-stable")
    ensure(regenerated[0] == checked_in, "checked-in seed differs from --seed 13282 regeneration")
    doc = ctx.seed
    ensure(len(doc["sites"]) == 4, "expected 4 sites")
    ensure(len(doc["technicians"]) == 3, "expected 3 technicians")
    ensure(len(doc["pickups"]) == 64, "expected 64 pickups")
    tubes = [tube for pickup in doc["pickups"] for tube in pickup["tube_codes"]]
    ensure(len(tubes) == 113 and len(set(tubes)) == 113, "expected 113 unique tube codes, got %d/%d" % (len(tubes), len(set(tubes))))
    counts = {}
    for pickup in doc["pickups"]:
        counts[pickup["status"]] = counts.get(pickup["status"], 0) + 1
    ensure(counts == {"pending": 56, "collected": 5, "handed_over": 3}, "unexpected seed status counts: %r" % counts)
    health = ctx.admin("GET", "health")
    ensure(health.get("ok") is True, "admin health failed")
    return {"pickups": 64, "tubes": 113, "sites": 4, "technicians": 3,
            "status_counts": counts, "seed_sha256": hashlib.sha256(checked_in).hexdigest()}


def s02_pagination_cursor_snapshot(ctx):
    ctx.reset()
    initial_ids = [p["id"] for p in ctx.state()["pickups"]]
    ctx.set_faults([{
        "action": "mutate_after", "method": "GET", "path": "/v1/pickups", "times": 1,
        "mutation": {"add_pickup": {"id": "PK-0000", "site_id": "SITE-Q",
                                   "site_name": "青杉社区采样点", "tube_codes": ["TG-Q-0000-A"],
                                   "tube_count": 1, "status": "pending"},
                     "remove_pickup": "PK-0030"},
    }])
    client = ctx.make_client(ctx.new_store("s02"))
    rows = client.list_pickups()
    expected_first = sorted(pid for pid in initial_ids if pid != "PK-0030")
    ensure(len(rows) == 63, "first snapshot must yield 63 rows after PK-0030 is deleted mid-pagination, got %d" % len(rows))
    ensure(sorted(r["id"] for r in rows) == expected_first, "first snapshot ids differ from seed truth minus the deleted row")
    state = ctx.state()
    ensure(len(state["pickups"]) == 64, "mutation after page one should add one and remove one pickup")
    rows2 = client.list_pickups()
    ensure(len(rows2) == 64, "fresh list after mutations must yield 64 rows, got %d" % len(rows2))
    ensure(sorted(r["id"] for r in rows2) == oracle.visible_ids(state), "second list differs from oracle")
    entries = ctx.log()
    lists = oracle.list_requests(entries)
    cursors = [e["query"].get("cursor") for e in lists if e["query"].get("cursor")]
    ensure(len(cursors) >= 5, "expected cursor pagination (>=5 cursor requests), got %d" % len(cursors))
    ensure(all("offset" not in e.get("query", {}) for e in lists), "client must not use offset pagination")
    return {"first_call_rows": 63, "second_call_rows": 64, "cursor_requests": len(cursors),
            "inserted": "PK-0000", "removed_mid_pagination": "PK-0030"}


def s03_etag_revalidation(ctx):
    ctx.reset()
    client = ctx.make_client(ctx.new_store("s03"))
    rows1 = client.list_pickups()
    ensure(len(rows1) == 64, "first list should yield 64 rows")
    rows2 = client.list_pickups()
    ensure(len(rows2) == 64, "second list should yield 64 rows")
    entries = ctx.log()
    conditional = [e for e in entries if e["method"] == "GET" and e["path"] == "/v1/pickups"
                   and e["request_headers"].get("if_none_match")]
    ensure(len(conditional) >= 1, "second list must send If-None-Match")
    not_modified = [e for e in conditional if e["status"] == 304]
    ensure(len(not_modified) >= 1, "second list must get at least one 304 response")
    ctx.admin("POST", "state", {"bump_version": ["PK-0001"]})
    rows3 = client.list_pickups()
    ensure(len(rows3) == 64, "list after mutation should still cover 64 rows")
    changed = [r for r in rows3 if r["id"] == "PK-0001"]
    ensure(len(changed) == 1 and changed[0]["version"] == 2, "client did not fetch changed pickup version 2")
    state = ctx.state()
    ensure(sorted(r["id"] for r in rows3) == oracle.visible_ids(state), "list after mutation differs from oracle")
    return {"conditional_requests": len(conditional), "not_modified": len(not_modified),
            "invalidated_by": "PK-0001 version 2"}


def s04_search_generation_guard(ctx):
    ctx.reset()
    ctx.set_faults([{
        "action": "delay", "method": "GET", "path": "/v1/pickups",
        "match_query": {"q": "PK-003"}, "ms": 800, "times": 1,
    }])
    client = ctx.make_client(ctx.new_store("s04"))
    old_outcome = {}
    def old_search():
        try:
            old_outcome["rows"] = client.list_pickups(q="PK-003")
        except Exception as exc:
            old_outcome["error"] = repr(exc)
    thread = threading.Thread(target=old_search)
    thread.start()
    time.sleep(0.2)
    new_rows = client.list_pickups(q="PK-005")
    thread.join(10)
    ensure(not thread.is_alive(), "old search did not finish")
    ensure("error" not in old_outcome, "old search raised: %r" % old_outcome.get("error"))
    final = client.visible_rows()
    state = ctx.state()
    expected = oracle.visible_ids(state, q="PK-005")
    ensure(sorted(r["id"] for r in final) == expected,
           "stale search overwrote the newer query: visible=%r expected=%r" % ([r["id"] for r in final], expected))
    ensure(len(expected) == 10, "query PK-005 should match 10 rows")
    return {"visible_ids": [r["id"] for r in final], "goal_query": "PK-005"}


def s05_token_single_flight(ctx):
    ctx.reset(ttl_ms=60000)
    client = ctx.make_client(ctx.new_store("s05"))
    client.list_pickups()
    marker = len(ctx.log())
    ctx.admin("POST", "expire")  # server invalidates the current access token deterministically
    results = []
    errors = []
    guard = threading.Lock()
    def worker():
        try:
            rows = client.list_pickups(site="SITE-Q")
            with guard:
                results.append(len(rows))
        except Exception as exc:
            with guard:
                errors.append("%s: %s" % (type(exc).__name__, exc))
    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    ensure(not any(t.is_alive() for t in threads), "workers did not finish")
    ensure(not errors, "concurrent list errors: %r" % errors)
    ensure(results == [16] * 8, "each SITE-Q list must return 16 rows, got %r" % results)
    entries = ctx.log()[marker:]
    ok_refresh = oracle.refresh_ok(entries)
    rejected_refresh = oracle.refresh_rejected(entries)
    all_refresh = [e for e in entries if e.get("method") == "POST" and e.get("path") == "/v1/session/refresh"]
    ensure(len(all_refresh) == 1, "single-flight refresh must be attempted exactly once, got %d attempts" % len(all_refresh))
    ensure(len(ok_refresh) == 1, "single-flight refresh must succeed exactly once, got %d" % len(ok_refresh))
    ensure(len(rejected_refresh) == 0, "refresh code was reused by concurrent callers: %d rejections" % len(rejected_refresh))
    unauthorized = [e for e in entries if e.get("status") == 401]
    ensure(len(unauthorized) >= 1, "scenario did not exercise a rejected access token")
    return {"workers": 8, "refresh_attempts": len(all_refresh), "refresh_ok": len(ok_refresh),
            "refresh_rejected": len(rejected_refresh), "rejected_token_responses": len(unauthorized)}


def s06_scan_validation_and_manual_entry(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=2)
    pid = pickup["id"]
    tubes = sorted(pickup["tube_codes"])
    extra = "TG-X-999"
    client = ctx.make_client(ctx.new_store("s06"))
    client.list_pickups()
    client.open_pickup(pid)
    def post_count():
        return len(oracle.handover_posts(ctx.log(), pid))
    ensure(client.submit()["status"] == "blocked", "submit before any scan must be blocked")
    ensure(post_count() == 0, "blocked submit must not call POST /v1/handovers")
    added = client.scan(tubes[0])
    ensure(added.get("accepted") and added.get("reason") == "added", "first expected scan must be accepted")
    duplicate = client.scan(tubes[0])
    ensure(not duplicate.get("accepted") and duplicate.get("reason") == "duplicate", "duplicate scan must be rejected")
    ensure(client.submit()["status"] == "blocked" and post_count() == 0, "missing tubes must block submit")
    unexpected = client.scan(extra)
    ensure(unexpected.get("accepted") and unexpected.get("reason") == "unexpected", "unexpected tube must be flagged")
    ensure(client.submit()["status"] == "blocked" and post_count() == 0, "unexplained tube must block submit")
    client.set_exception_reason(extra, "条码污损，已人工复核")
    ensure(client.submit()["status"] == "blocked" and post_count() == 0, "still missing expected tubes")
    for tube in tubes[1:-1]:
        outcome = client.scan(tube)
        ensure(outcome.get("accepted") and outcome.get("reason") == "added", "expected scan failed for %s" % tube)
    manual = client.add_manual_tube(tubes[-1])
    ensure(manual.get("accepted") and manual.get("reason") == "added", "manual tube entry regression failed")
    client.set_note("逐管核对完成（含异常管说明）")
    result = client.submit()
    ensure(result.get("status") in ("created", "replayed"), "complete handover should succeed, got %r" % result)
    receipt = result.get("receipt") or {}
    ensure(sorted(receipt.get("tube_codes", [])) == sorted(tubes + [extra]), "receipt tube set mismatch")
    reasons = {item["tube_code"]: item["reason"] for item in receipt.get("exceptions", [])}
    ensure(reasons.get(extra) == "条码污损，已人工复核", "receipt must carry the exception reason")
    ensure(receipt.get("note") == "逐管核对完成（含异常管说明）", "receipt note mismatch")
    posts = oracle.handover_posts(ctx.log(), pid)
    ensure(len(posts) == 1, "exactly one handover POST expected, got %d" % len(posts))
    ensure(bool(posts[0]["request_headers"].get("idempotency_key")), "handover POST had no Idempotency-Key")
    state = ctx.state()
    ensure([p["status"] for p in state["pickups"] if p["id"] == pid] == ["handed_over"], "pickup not handed_over")
    ensure(oracle.receipts_from_log(ctx.log()) == [receipt["receipt_id"]], "oracle receipt mismatch")
    return {"pickup": pid, "tubes": tubes, "exception": extra, "handover_posts": len(posts),
            "receipt": receipt["receipt_id"]}


def s07_idempotent_drop_response(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=1)
    pid = pickup["id"]
    tubes = sorted(pickup["tube_codes"])
    client = ctx.make_client(ctx.new_store("s07"))
    client.list_pickups()
    client.open_pickup(pid)
    for tube in tubes:
        client.scan(tube)
    client.set_note("弱网交接：备注保留")
    ctx.set_faults([{"action": "drop_response", "method": "POST", "path": "/v1/handovers", "times": 1}])
    result = client.submit(max_attempts=3)
    ensure(result.get("status") in ("created", "replayed"), "submit after dropped response failed: %r" % result)
    posts = oracle.handover_posts(ctx.log(), pid)
    ensure(len(posts) == 2, "expected exactly 2 handover attempts, got %d" % len(posts))
    keys = {e["request_headers"].get("idempotency_key") for e in posts}
    ensure(len(keys) == 1 and None not in keys and "" not in keys, "retry changed the Idempotency-Key: %r" % keys)
    ensure(posts[0]["status"] == 201 and posts[0]["dropped"] is True, "first attempt should be a dropped 201")
    ensure(posts[1]["status"] == 200, "second attempt should be a replay 200")
    ensure((posts[1]["response"] or {}).get("replay") is True, "server did not mark the second attempt as replay")
    receipt = client.receipt_for(pid)
    ensure(bool(receipt), "client did not persist the replayed receipt")
    state = ctx.state()
    ensure(len(state["receipts"]) == 1, "exactly one receipt must exist, got %d" % len(state["receipts"]))
    ensure(oracle.receipts_from_log(ctx.log()) == [receipt["receipt_id"]], "log oracle receipt mismatch")
    return {"pickup": pid, "handover_posts": 2, "receipt": receipt["receipt_id"], "same_key": True}


def s08_retry_after_429_503(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=1)
    pid = pickup["id"]
    tubes = sorted(pickup["tube_codes"])
    client = ctx.make_client(ctx.new_store("s08"))
    client.list_pickups()
    client.open_pickup(pid)
    for tube in tubes:
        client.scan(tube)
    ctx.set_faults([
        {"action": "status", "method": "POST", "path": "/v1/handovers", "status": 429, "retry_after": 1, "times": 1},
        {"action": "status", "method": "POST", "path": "/v1/handovers", "status": 503, "times": 1},
    ])
    result = client.submit(max_attempts=4)
    ensure(result.get("status") in ("created", "replayed"), "submit after 429/503 failed: %r" % result)
    posts = oracle.handover_posts(ctx.log(), pid)
    statuses = [e["status"] for e in posts]
    ensure(statuses == [429, 503, 201], "expected attempts [429, 503, 201], got %r" % statuses)
    waited = posts[2]["ts"] - posts[0]["ts"]
    ensure(waited >= 0.95, "client did not honor Retry-After=1 before retrying (gap %.3fs)" % waited)
    keys = {e["request_headers"].get("idempotency_key") for e in posts}
    ensure(len(keys) == 1, "429/503 retries changed the Idempotency-Key")
    ensure(len(ctx.state()["receipts"]) == 1, "expected exactly one receipt")
    return {"pickup": pid, "attempt_statuses": statuses, "retry_after_honored": waited >= 0.95}


def s09_conflict_412_preserves_draft(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=1)
    pid = pickup["id"]
    original_note = pickup.get("note", "")
    original_version = pickup["version"]
    local_note = "本地草稿：柜门略松，已拍照。"
    client = ctx.make_client(ctx.new_store("s09"))
    client.list_pickups()
    client.open_pickup(pid)
    client.set_note(local_note)
    ctx.admin("POST", "state", {"bump_version": [pid]})
    first = client.patch_note()
    ensure(first.get("status") == "conflict", "expected 412 conflict, got %r" % first)
    server_pickup = ctx.pickup(pid)
    ensure(server_pickup["note"] == original_note, "412 must not overwrite the server note")
    ensure(server_pickup["version"] == original_version + 1, "server version should now be %d" % (original_version + 1))
    draft = client.draft_for(pid)
    ensure(draft and draft.get("note") == local_note, "client lost the local draft note on 412: %r" % (draft or {}).get("note"))
    current = client.current_pickup()
    ensure(current and current.get("version") == original_version + 1, "client did not adopt the server version after 412")
    second = client.patch_note()
    ensure(second.get("status") == "ok", "retry after 412 should succeed, got %r" % second)
    server_pickup = ctx.pickup(pid)
    ensure(server_pickup["note"] == local_note, "retry did not persist the preserved draft note")
    ensure(server_pickup["version"] == original_version + 2, "server version should now be %d" % (original_version + 2))
    patches = oracle.patch_requests(ctx.log(), pid)
    ensure([e["status"] for e in patches] == [412, 200], "expected PATCH statuses [412, 200], got %r" % [e["status"] for e in patches])
    ensure(patches[0]["request_headers"].get("if_match") != patches[1]["request_headers"].get("if_match"),
           "retry did not refresh If-Match")
    return {"pickup": pid, "patch_statuses": [412, 200], "draft_preserved": True,
            "versions": [original_version, original_version + 1, original_version + 2]}


def s10_restart_resume_and_key_reuse(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=2)
    pid = pickup["id"]
    tubes = sorted(pickup["tube_codes"])
    store = ctx.new_store("s10")
    early_note = "重启前的备注草稿"
    extra = "TG-X-910"
    c1 = ctx.make_client(store)
    c1.list_pickups()
    c1.open_pickup(pid)
    c1.scan(tubes[0])
    c1.scan(extra)
    c1.set_exception_reason(extra, "标签模糊，重启后仍要保留原因")
    c1.set_note(early_note)
    ensure(c1.submit()["status"] == "blocked", "partial scan must be blocked")
    c2 = ctx.make_client(store)
    c2.list_pickups()
    c2.open_pickup(pid)
    draft = c2.draft_for(pid)
    ensure(draft and draft.get("scanned") == [tubes[0], extra], "scanned draft did not survive restart: %r" % (draft or {}).get("scanned"))
    ensure(draft.get("note") == early_note, "note draft did not survive restart: %r" % (draft or {}).get("note"))
    ensure((draft.get("reasons") or {}).get(extra) == "标签模糊，重启后仍要保留原因",
           "exception reason did not survive restart: %r" % (draft or {}).get("reasons"))
    for tube in tubes[1:]:
        c2.scan(tube)
    c2.set_note("重启后续提：同一幂等键")
    ctx.set_faults([
        {"action": "drop_response", "method": "POST", "path": "/v1/handovers", "times": 1},
        {"action": "status", "method": "POST", "path": "/v1/handovers", "status": 503, "times": 2},
    ])
    first_outcome = c2.submit(max_attempts=3)
    ensure(first_outcome.get("status") == "error" and first_outcome.get("error") == "retries_exhausted",
           "fault phase should end in retries_exhausted, got %r" % first_outcome)
    phase1_posts = oracle.handover_posts(ctx.log(), pid)
    ensure(len(phase1_posts) == 3, "fault phase should make 3 attempts, got %d" % len(phase1_posts))
    ensure(phase1_posts[0]["dropped"] is True and phase1_posts[0]["status"] == 201, "first attempt should be dropped 201")
    phase1_keys = {e["request_headers"].get("idempotency_key") for e in phase1_posts}
    ensure(len(phase1_keys) == 1, "fault phase changed Idempotency-Key between retries")
    ensure(len(ctx.state()["receipts"]) == 1, "server should already hold one receipt after the dropped 201")
    c3 = ctx.make_client(store)
    c3.list_pickups()
    c3.open_pickup(pid)
    final_outcome = c3.submit(max_attempts=2)
    ensure(final_outcome.get("status") == "replayed", "restart submit should replay, got %r" % final_outcome)
    all_posts = oracle.handover_posts(ctx.log(), pid)
    ensure(len(all_posts) == 4, "expected 4 total handover attempts, got %d" % len(all_posts))
    all_keys = {e["request_headers"].get("idempotency_key") for e in all_posts}
    ensure(len(all_keys) == 1 and None not in all_keys, "Idempotency-Key was not reused across restart: %r" % all_keys)
    ensure([e["status"] for e in all_posts] == [201, 503, 503, 200], "unexpected attempt statuses: %r" % [e["status"] for e in all_posts])
    state = ctx.state()
    ensure(len(state["receipts"]) == 1, "restart replay must not create a second receipt")
    receipt = c3.receipt_for(pid)
    ensure(bool(receipt) and receipt["receipt_id"] == state["receipts"][0]["receipt_id"], "receipt not persisted after restart")
    return {"pickup": pid, "attempt_statuses": [201, 503, 503, 200], "receipts": 1,
            "same_key_across_restarts": True, "draft_restored": True}


def s11_unknown_enum_forward_compat(ctx):
    ctx.reset()
    pickup = ctx.choose_pickup(min_tubes=1)
    pid = pickup["id"]
    ctx.admin("POST", "state", {"set_status": {"id": pid, "status": "hold_v2"}})
    client = ctx.make_client(ctx.new_store("s11"))
    rows = client.list_pickups()
    ensure(len(rows) == 64, "unknown enum must not drop rows, got %d" % len(rows))
    row = [r for r in rows if r["id"] == pid][0]
    ensure(row["status"] == "hold_v2", "unknown status must be preserved verbatim")
    visible = client.visible_rows()
    visible_row = [r for r in visible if r["id"] == pid][0]
    ensure(visible_row.get("read_only") is True, "unknown status must be exposed as read-only")
    client.open_pickup(pid)
    scan_outcome = client.scan(pickup["tube_codes"][0])
    ensure(scan_outcome.get("accepted") is False and scan_outcome.get("reason") == "read_only",
           "scan on unknown status must be rejected as read-only, got %r" % scan_outcome)
    ensure(client.submit()["status"] == "blocked", "submit on unknown status must be blocked")
    ensure(len(oracle.handover_posts(ctx.log(), pid)) == 0, "no handover POST allowed for unknown status")
    other = ctx.choose_pickup(min_tubes=1, exclude=(pid,))
    client.open_pickup(other["id"])
    for tube in sorted(other["tube_codes"]):
        client.scan(tube)
    result = client.submit()
    ensure(result.get("status") in ("created", "replayed"), "healthy pickup after unknown enum must still submit")
    return {"unknown_pickup": pid, "rows_returned": 64, "healthy_pickup": other["id"], "receipt": result["receipt"]["receipt_id"]}


def s12_server_change_not_hardcoded(ctx):
    ctx.reset()
    ctx.admin("POST", "state", {"patch_pickup": {"id": "PK-0008", "status": "collected", "note": "另一终端更新：已复核。"}})
    ctx.admin("POST", "state", {"bump_version": ["PK-0008"]})
    ctx.admin("POST", "state", {"add_pickup": {"id": "PK-9001", "site_id": "SITE-W", "site_name": "梧里社区采样点",
                                                  "tube_codes": ["TG-W-901-A"], "tube_count": 1, "status": "pending"}})
    client = ctx.make_client(ctx.new_store("s12"))
    rows = client.list_pickups()
    ensure(len(rows) == 65, "list must reflect server truth (65 rows), got %d" % len(rows))
    state = ctx.state()
    ensure(sorted(r["id"] for r in rows) == oracle.visible_ids(state), "visible ids differ from oracle")
    changed = [r for r in rows if r["id"] == "PK-0008"][0]
    ensure(changed["status"] == "collected" and changed["version"] == 2 and changed["note"] == "另一终端更新：已复核。",
           "client served stale/hardcoded pickup fields")
    added = [r for r in rows if r["id"] == "PK-9001"]
    ensure(len(added) == 1, "client did not see the pickup added on the server")
    lists = oracle.list_requests(ctx.log())
    ensure(len([e for e in lists if e["status"] == 200]) >= 1, "client made no successful GET /v1/pickups")
    return {"rows": 65, "changed_pickup": "PK-0008", "added_pickup": "PK-9001"}


SCENARIOS = [
    ("s01_seed_contract", s01_seed_contract),
    ("s02_pagination_cursor_snapshot", s02_pagination_cursor_snapshot),
    ("s03_etag_revalidation", s03_etag_revalidation),
    ("s04_search_generation_guard", s04_search_generation_guard),
    ("s05_token_single_flight", s05_token_single_flight),
    ("s06_scan_validation_and_manual_entry", s06_scan_validation_and_manual_entry),
    ("s07_idempotent_drop_response", s07_idempotent_drop_response),
    ("s08_retry_after_429_503", s08_retry_after_429_503),
    ("s09_conflict_412_preserves_draft", s09_conflict_412_preserves_draft),
    ("s10_restart_resume_and_key_reuse", s10_restart_resume_and_key_reuse),
    ("s11_unknown_enum_forward_compat", s11_unknown_enum_forward_compat),
    ("s12_server_change_not_hardcoded", s12_server_change_not_hardcoded),
]

AC_MAP = {
    "s01_seed_contract": ["AC1", "AC2", "AC5"],
    "s02_pagination_cursor_snapshot": ["AC1", "AC2"],
    "s03_etag_revalidation": ["AC1", "AC3"],
    "s04_search_generation_guard": ["AC1", "AC3", "AC4"],
    "s05_token_single_flight": ["AC1", "AC3"],
    "s06_scan_validation_and_manual_entry": ["AC1", "AC3"],
    "s07_idempotent_drop_response": ["AC1", "AC3"],
    "s08_retry_after_429_503": ["AC1", "AC3"],
    "s09_conflict_412_preserves_draft": ["AC1", "AC3"],
    "s10_restart_resume_and_key_reuse": ["AC1", "AC3", "AC4"],
    "s11_unknown_enum_forward_compat": ["AC1", "AC3"],
    "s12_server_change_not_hardcoded": ["AC1", "AC3", "AC4"],
}


def run_suite(server, client_cls, client_name, tmp_root, log_prefix="", verbose=True):
    base_url = "http://127.0.0.1:%d" % server.port
    with open(SEED_PATH, "rb") as fh:
        seed_doc = json.loads(fh.read().decode("utf-8"))
    ctx = Ctx(base_url, seed_doc, tmp_root, client_cls, sys.executable)
    results = []
    for name, fn in SCENARIOS:
        started = time.time()
        try:
            ctx.reset()
            facts = fn(ctx)
            entry = {"name": name, "ok": True, "seconds": round(time.time() - started, 3), "facts": facts or {}}
        except Exception as exc:
            entry = {"name": name, "ok": False, "seconds": round(time.time() - started, 3),
                     "error": "%s: %s" % (type(exc).__name__, exc),
                     "trace": traceback.format_exc()}
        entry["acceptance"] = AC_MAP.get(name, [])
        results.append(entry)
        if verbose:
            if entry["ok"]:
                print("PASS %s (%.3fs)" % (name, entry["seconds"]))
            else:
                print("FAIL %s (%.3fs): %s" % (name, entry["seconds"], entry["error"]))
    passed = len([r for r in results if r["ok"]])
    summary = "VERIFIER_OK" if passed == len(results) else "VERIFIER_FAIL"
    if verbose:
        print("%s %d/%d client=%s" % (summary, passed, len(results), client_name))
    return {
        "client": client_name,
        "summary": summary,
        "passed": passed,
        "total": len(results),
        "scenarios": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the JiaoJian host verifier against one client core.")
    parser.add_argument("--client-module", default="clients.ref_client")
    parser.add_argument("--report", default=None)
    parser.add_argument("--tmp-root", default=None)
    args = parser.parse_args(argv)
    client_cls = load_client_class(args.client_module)
    tmp_root = args.tmp_root or tempfile.mkdtemp(prefix="jiaojian-verifier-")
    os.makedirs(tmp_root, exist_ok=True)
    log_path = os.path.join(tmp_root, "mock-requests.jsonl")
    server = MockServer(sys.executable, SERVER_SCRIPT, SEED_PATH, log_path)
    try:
        server.wait_ready()
        report = run_suite(server, client_cls, args.client_module, tmp_root)
    finally:
        server.stop()
    report["mock_server"] = {"script": os.path.relpath(SERVER_SCRIPT, LAB_ROOT),
                              "seed": os.path.relpath(SEED_PATH, LAB_ROOT),
                              "python": sys.version.split()[0]}
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
