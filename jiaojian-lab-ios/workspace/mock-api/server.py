#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JiaoJian lab mock API server (standard library only).

Implements the contract in brief/openapi.yaml: rotating short-lived tokens,
cursor pagination with snapshots and ETag/304, If-Match/412, idempotent
handover creation, deterministic fault injection (delay, status, dropped
response, mutate-after) and a request log used by the verifier oracle.

All data is synthetic (seed 13282). Nothing here is medical software.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import signal
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PROTOCOL = "jiaojian-mock-v1"
OPEN_STATUSES = ("pending", "collected")
DEFAULT_PAGE_LIMIT = 10
MAX_PAGE_LIMIT = 20


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _now() -> float:
    return time.time()


def _canonical(body) -> str:
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _pickup_etag(items) -> str:
    material = "|".join("%s:%s:%s" % (p["id"], p["version"], p["status"]) for p in items)
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]
    return '\"jj-%s\"' % digest


def _if_none_match_matches(header_value, etag) -> bool:
    if not header_value:
        return False
    values = [part.strip() for part in header_value.split(",")]
    for value in values:
        if value in ("*", etag):
            return True
    return False


def _if_match_value(header_value) -> str:
    if not header_value:
        return ""
    value = header_value.strip()
    if value.startswith("W/"):
        value = value[2:].strip()
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        value = value[1:-1]
    return value


class ApiState:
    """In-memory state guarded by one re-entrant lock."""

    def __init__(self, seed_path, log_path, ttl_ms_override=None):
        self.seed_path = os.path.abspath(seed_path)
        self.log_path = log_path
        self.ttl_ms_override = ttl_ms_override
        self.lock = threading.RLock()
        self.secret = secrets.token_hex(16)
        self.log = []
        self.log_seq = 0
        self.snapshots = {}
        self.snapshot_seq = 0
        self.reset()

    # ---------- lifecycle ----------
    def _load_seed(self):
        with open(self.seed_path, "rb") as fh:
            return json.loads(fh.read().decode("utf-8"))

    def reset(self):
        with self.lock:
            doc = self._load_seed()
            self.seed_doc = doc
            self.pickups = {}
            for pickup in doc["pickups"]:
                self.pickups[pickup["id"]] = json.loads(json.dumps(pickup, ensure_ascii=False))
            self.sites = doc["sites"]
            self.technicians = doc["technicians"]
            self.session_info = doc["session"]
            self.ttl_ms = int(self.ttl_ms_override or doc["session"].get("token_ttl_ms", 60000))
            self.refresh_code = doc["session"]["bootstrap_refresh_code"]
            self.tokens = {}
            self.receipts = []
            self.receipt_by_key = {}
            self.receipt_seq = 0
            self.snapshots = {}
            self.snapshot_seq = 0
            self.faults = []
            self.epoch = 1
            self.log = []
            self.log_seq = 0

    # ---------- fault rules ----------
    def add_faults(self, rules):
        with self.lock:
            for rule in rules or []:
                normalized = dict(rule)
                if "times" in normalized and normalized["times"] is not None:
                    normalized["times"] = int(normalized["times"])
                else:
                    normalized["times"] = None
                self.faults.append(normalized)

    def clear_faults(self):
        with self.lock:
            self.faults = []

    def take_fault(self, method, path, query):
        with self.lock:
            for index, rule in enumerate(list(self.faults)):
                if rule.get("method") not in (None, "*", method):
                    continue
                expected_path = rule.get("path")
                if expected_path and not path.startswith(expected_path):
                    continue
                match_query = rule.get("match_query") or {}
                if any(query.get(key, [None])[0] != value for key, value in match_query.items()):
                    continue
                match_body = rule.get("match_body") or {}
                if match_body:
                    continue
                if rule["times"] is not None:
                    rule["times"] -= 1
                    if rule["times"] <= 0:
                        self.faults.pop(index)
                return dict(rule)
            return None

    # ---------- tokens ----------
    def refresh_session(self, body):
        with self.lock:
            code = (body or {}).get("refresh_code")
            if not code or code != self.refresh_code:
                return 401, {"error": "refresh_code_invalid", "message": "refresh code missing, rotated or reused"}, {}
            token = "tok-" + secrets.token_hex(12)
            expires_at = _now() + self.ttl_ms / 1000.0
            self.tokens = {token: expires_at}
            self.refresh_code = "REF-" + secrets.token_hex(8)
            return 200, {
                "token": token,
                "refresh_code": self.refresh_code,
                "expires_in_ms": self.ttl_ms,
                "token_type": "Bearer",
            }, {"Token-Rotated": "true"}

    def check_auth(self, headers):
        with self.lock:
            raw = headers.get("Authorization", "")
            if not raw.startswith("Bearer "):
                return False, "token_missing"
            token = raw[len("Bearer "):].strip()
            if token not in self.tokens:
                return False, "token_replaced"
            if _now() >= self.tokens[token]:
                return False, "token_expired"
            return True, None

    # ---------- list helpers ----------
    def _filtered_ids(self, site, q):
        ids = []
        needle = (q or "").strip().lower()
        for pid in sorted(self.pickups.keys()):
            pickup = self.pickups[pid]
            if site and pickup["site_id"] != site:
                continue
            if needle:
                hay = " ".join([pickup["id"], pickup["requester_code"], pickup["site_name"],
                                pickup["status"], pickup.get("tech_name", ""), pickup.get("note", "")]).lower()
                if needle not in hay:
                    continue
            ids.append(pid)
        return ids

    def _encode_cursor(self, sid, pos):
        payload = _b64e(_canonical({"sid": sid, "pos": pos}).encode("utf-8"))
        sig = hmac.new(self.secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()[:16]
        return payload + "." + sig

    def _decode_cursor(self, cursor):
        try:
            payload, sig = cursor.split(".", 1)
            expect = hmac.new(self.secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()[:16]
            if not hmac.compare_digest(sig, expect):
                return None
            data = json.loads(_b64d(payload).decode("utf-8"))
            if "sid" not in data or "pos" not in data:
                return None
            return data
        except Exception:
            return None

    def list_pickups(self, query, headers):
        with self.lock:
            site = (query.get("site") or [None])[0] or None
            q = (query.get("q") or [None])[0] or None
            cursor = (query.get("cursor") or [None])[0] or None
            limit_raw = (query.get("limit") or [None])[0]
            try:
                limit = int(limit_raw) if limit_raw else DEFAULT_PAGE_LIMIT
            except ValueError:
                return 400, {"error": "bad_limit"}, {}, {}
            limit = max(1, min(MAX_PAGE_LIMIT, limit))

            if cursor:
                decoded = self._decode_cursor(cursor)
                if not decoded or decoded["sid"] not in self.snapshots:
                    return 410, {"error": "bad_cursor", "message": "cursor is sealed, single-use per query and expires when the server restarts"}, {}, {}
                sid = decoded["sid"]
                pos = int(decoded["pos"])
                ids_all = self.snapshots[sid]["ids"]
            else:
                ids_all = self._filtered_ids(site, q)
                pos = 0
                sid = None

            pairs = [(idx, pid) for idx, pid in enumerate(ids_all) if idx >= pos and pid in self.pickups]
            page_pairs = pairs[:limit]
            has_more = len(pairs) > limit
            page = [self.pickups[pid] for _, pid in page_pairs]
            etag = _pickup_etag(page)
            if _if_none_match_matches(headers.get("If-None-Match"), etag):
                meta = {"etag": etag, "items": None, "next_cursor": None, "not_modified": True,
                        "query": {"site": site, "q": q, "cursor": cursor, "limit": limit}}
                return 304, None, {"ETag": etag}, meta

            if sid is None:
                self.snapshot_seq += 1
                sid = "s%d" % self.snapshot_seq
                self.snapshots[sid] = {"ids": list(ids_all), "created": _now()}
                while len(self.snapshots) > 256:
                    oldest = sorted(self.snapshots.items(), key=lambda kv: kv[1]["created"])[0][0]
                    self.snapshots.pop(oldest, None)
            next_cursor = None
            if has_more and page_pairs:
                next_cursor = self._encode_cursor(sid, page_pairs[-1][0] + 1)
            payload = {
                "items": page,
                "next_cursor": next_cursor,
                "snapshot_total": len(ids_all),
                "query_echo": {"site": site, "q": q},
            }
            meta = {"etag": etag, "items": [[p["id"], p["version"], p["status"]] for p in page],
                    "next_cursor": next_cursor, "not_modified": False,
                    "query": {"site": site, "q": q, "cursor": cursor, "limit": limit}}
            return 200, payload, {"ETag": etag}, meta

    # ---------- detail / patch / handover ----------
    def get_pickup(self, pid, headers):
        with self.lock:
            pickup = self.pickups.get(pid)
            if pickup is None:
                return 404, {"error": "pickup_not_found"}, {}, {}
            etag = '\"jjp-%s-%s\"' % (pickup["version"], pickup["id"])
            return 200, {"pickup": pickup}, {"ETag": etag}, {"pickup": pickup["id"], "version": pickup["version"]}

    def patch_pickup(self, pid, headers, body):
        with self.lock:
            pickup = self.pickups.get(pid)
            if pickup is None:
                return 404, {"error": "pickup_not_found"}, {}, {}
            raw_if_match = headers.get("If-Match")
            if not raw_if_match:
                return 428, {"error": "if_match_required"}, {}, {}
            expected = _if_match_value(raw_if_match)
            if expected != str(pickup["version"]):
                return 412, {"error": "precondition_failed", "expected_version": expected,
                             "current": pickup}, {}, {"error": "precondition_failed", "version": pickup["version"]}
            if not isinstance(body, dict):
                return 400, {"error": "bad_json"}, {}, {}
            allowed = {"note"}
            unknown = set(body.keys()) - allowed
            if unknown:
                return 400, {"error": "unknown_fields", "fields": sorted(unknown)}, {}, {}
            if "note" in body:
                if not isinstance(body["note"], str) or len(body["note"]) > 500:
                    return 422, {"error": "bad_note"}, {}, {}
                pickup["note"] = body["note"]
            pickup["version"] = int(pickup["version"]) + 1
            pickup["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime())
            self.epoch += 1
            etag = '\"jjp-%s-%s\"' % (pickup["version"], pickup["id"])
            return 200, {"pickup": pickup}, {"ETag": etag}, {"pickup": pickup["id"], "version": pickup["version"]}

    def create_handover(self, headers, body):
        with self.lock:
            key = headers.get("Idempotency-Key")
            if not key or len(key) > 128:
                return 400, {"error": "idempotency_key_required"}, {}, {}
            if not isinstance(body, dict):
                return 400, {"error": "bad_json"}, {}, {}
            pid = body.get("pickup_id")
            tubes = body.get("tube_codes")
            note = body.get("note", "")
            expected_version = body.get("expected_version")
            exceptions = body.get("exceptions") or []
            if not isinstance(pid, str) or not isinstance(tubes, list) or not all(isinstance(t, str) for t in tubes):
                return 400, {"error": "bad_handover_body"}, {}, {}
            if not isinstance(note, str) or len(note) > 500:
                return 422, {"error": "bad_note"}, {}, {}
            if not isinstance(exceptions, list) or not all(
                    isinstance(item, dict) and isinstance(item.get("tube_code"), str)
                    and isinstance(item.get("reason"), str) for item in exceptions):
                return 400, {"error": "bad_exceptions"}, {}, {}
            canonical_tubes = sorted(set(tubes))
            if len(canonical_tubes) != len(tubes):
                return 422, {"error": "duplicate_tube_codes"}, {}, {}
            exception_map = {}
            for item in exceptions:
                exception_map[item["tube_code"]] = item["reason"].strip()
            canonical_exceptions = [{"tube_code": code, "reason": exception_map[code]}
                                    for code in sorted(exception_map)]
            body_hash = hashlib.sha256(_canonical({
                "pickup_id": pid, "tube_codes": canonical_tubes, "note": note,
                "expected_version": expected_version, "exceptions": canonical_exceptions,
            }).encode("utf-8")).hexdigest()
            seen = self.receipt_by_key.get(key)
            if seen is not None:
                if seen["payload_hash"] == body_hash:
                    return 200, {"receipt": seen["receipt"]}, {"Idempotent-Replay": "true"}, {
                        "receipt_id": seen["receipt"]["receipt_id"], "idempotency_key": key, "replay": True}
                return 409, {"error": "idempotency_conflict", "message": "same key with a different payload"}, {}, {
                    "idempotency_key": key, "replay": True, "error": "idempotency_conflict"}

            pickup = self.pickups.get(pid)
            if pickup is None:
                return 404, {"error": "pickup_not_found"}, {}, {}
            if pickup["status"] not in OPEN_STATUSES:
                return 409, {"error": "pickup_not_open", "current": pickup}, {}, {
                    "error": "pickup_not_open", "status": pickup["status"]}
            if expected_version is not None and str(expected_version) != str(pickup["version"]):
                return 412, {"error": "precondition_failed", "expected_version": expected_version,
                             "current": pickup}, {}, {"error": "precondition_failed", "version": pickup["version"]}
            wanted = set(pickup["tube_codes"])
            got = set(canonical_tubes)
            missing = sorted(wanted - got)
            unexpected = sorted(got - wanted)
            explanation_codes = set(exception_map)
            unexplained = [code for code in unexpected if not exception_map.get(code)]
            stray = sorted(explanation_codes - set(unexpected))
            if missing or unexplained or stray:
                return 422, {"error": "tube_set_mismatch", "missing": missing,
                             "unexpected": unexpected, "unexplained": unexplained, "stray_explanations": stray,
                             "current": pickup}, {}, {
                    "error": "tube_set_mismatch", "missing": missing,
                    "unexpected": unexpected, "unexplained": unexplained, "stray_explanations": stray}
            self.receipt_seq += 1
            receipt = {
                "receipt_id": "RCPT-%04d" % self.receipt_seq,
                "pickup_id": pid,
                "tube_codes": canonical_tubes,
                "exceptions": canonical_exceptions,
                "note": note,
                "accepted_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime()),
                "pickup_version": int(pickup["version"]) + 1,
            }
            self.receipts.append(receipt)
            self.receipt_by_key[key] = {"payload_hash": body_hash, "receipt": receipt}
            pickup["status"] = "handed_over"
            pickup["version"] = int(pickup["version"]) + 1
            pickup["note"] = note
            pickup["updated_at"] = receipt["accepted_at"]
            self.epoch += 1
            return 201, {"receipt": receipt}, {"ETag": '\"jju-%s\"' % receipt["receipt_id"]}, {
                "receipt_id": receipt["receipt_id"], "idempotency_key": key,
                "pickup_id": pid, "version": pickup["version"]}

    # ---------- admin mutations ----------
    def apply_admin_body(self, body):
        with self.lock:
            if not isinstance(body, dict):
                return 400, {"error": "bad_body"}
            applied = []
            if "set_status" in body:
                spec = body["set_status"]
                pickup = self.pickups.get(spec.get("id"))
                if pickup is None:
                    return 404, {"error": "pickup_not_found", "id": spec.get("id")}
                pickup["status"] = spec["status"]
                self.epoch += 1
                applied.append("set_status")
            if "set_version" in body:
                spec = body["set_version"]
                pickup = self.pickups.get(spec.get("id"))
                if pickup is None:
                    return 404, {"error": "pickup_not_found", "id": spec.get("id")}
                pickup["version"] = int(spec["version"])
                self.epoch += 1
                applied.append("set_version")
            if "patch_pickup" in body:
                spec = body["patch_pickup"]
                pickup = self.pickups.get(spec.get("id"))
                if pickup is None:
                    return 404, {"error": "pickup_not_found", "id": spec.get("id")}
                for field in ("note", "status", "version", "updated_at", "site_id", "site_name"):
                    if field in spec:
                        pickup[field] = spec[field]
                self.epoch += 1
                applied.append("patch_pickup")
            if "bump_version" in body:
                for pid in body["bump_version"]:
                    pickup = self.pickups.get(pid)
                    if pickup is None:
                        return 404, {"error": "pickup_not_found", "id": pid}
                    pickup["version"] = int(pickup["version"]) + 1
                self.epoch += 1
                applied.append("bump_version")
            if "add_pickup" in body:
                pickup = body["add_pickup"]
                if not isinstance(pickup, dict) or "id" not in pickup or "tube_codes" not in pickup:
                    return 400, {"error": "bad_pickup"}
                template = {
                    "site_id": "SITE-Q", "site_name": "青杉社区采样点", "tech_id": "TECH-01",
                    "tech_name": "接样员甲", "scheduled_slot": "2026-12-29T09:00:00+08:00",
                    "requester_code": "RQ-0000", "specimen_kind": "咽拭子-模拟",
                    "tube_count": len(pickup.get("tube_codes", [])), "status": "pending",
                    "version": 1, "note": "", "updated_at": "2026-12-29T07:00:00+08:00",
                }
                template.update(pickup)
                self.pickups[template["id"]] = template
                self.epoch += 1
                applied.append("add_pickup")
            if "remove_pickup" in body:
                self.pickups.pop(body["remove_pickup"], None)
                self.epoch += 1
                applied.append("remove_pickup")
            return 200, {"ok": True, "applied": applied, "epoch": self.epoch}

    # ---------- logging ----------
    def record_log(self, entry):
        with self.lock:
            self.log_seq += 1
            entry["seq"] = self.log_seq
            entry["ts"] = round(_now(), 6)
            self.log.append(entry)
            if len(self.log) > 20000:
                self.log = self.log[-10000:]
            if self.log_path:
                try:
                    with open(self.log_path, "a", encoding="utf-8") as fh:
                        fh.write(_canonical(entry) + "\n")
                except Exception:
                    pass
            return entry


class JiaoJianHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "JiaoJianMock/1.0"

    def log_message(self, fmt, *args):  # silence default stderr spam
        return

    # ----- plumbing -----
    def _read_body(self):
        length = self.headers.get("Content-Length")
        try:
            length = int(length) if length else 0
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return None, None
        try:
            return json.loads(raw.decode("utf-8")), None
        except Exception as exc:
            return None, "invalid_json:%s" % exc

    def _send(self, status, payload, headers=None, include_body=True):
        body = b""
        if include_body and payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if include_body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, str(value))
        self.send_header("Connection", "close")
        self.end_headers()
        if body:
            self.wfile.write(body)
        self.close_connection = True

    def _close_without_response(self):
        self.close_connection = True
        try:
            self.wfile.flush()
        except Exception:
            pass
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            self.connection.close()
        except Exception:
            pass

    def _admin(self, method, path, body):
        state = self.server.state
        if path == "/_admin/health" and method == "GET":
            return 200, {"ok": True, "protocol": PROTOCOL, "pickups": len(state.pickups)}
        if path == "/_admin/reset" and method == "POST":
            state.reset()
            if isinstance(body, dict) and body.get("token_ttl_ms"):
                state.ttl_ms = int(body["token_ttl_ms"])
            return 200, {"ok": True, "epoch": state.epoch}
        if path == "/_admin/config" and method == "POST":
            if isinstance(body, dict):
                if "token_ttl_ms" in body:
                    state.ttl_ms = int(body["token_ttl_ms"])
                if body.get("expire_tokens"):
                    state.tokens = {}
                if "refresh_code" in body:
                    state.refresh_code = body["refresh_code"]
            return 200, {"ok": True, "token_ttl_ms": state.ttl_ms, "refresh_code": state.refresh_code}
        if path == "/_admin/state" and method == "GET":
            with state.lock:
                return 200, {
                    "epoch": state.epoch,
                    "token_ttl_ms": state.ttl_ms,
                    "refresh_code": state.refresh_code,
                    "pickups": [state.pickups[pid] for pid in sorted(state.pickups.keys())],
                    "receipts": state.receipts,
                    "faults": state.faults,
                }
        if path == "/_admin/state" and method == "POST":
            status, payload = state.apply_admin_body(body)
            return status, payload
        if path == "/_admin/faults" and method == "POST":
            if isinstance(body, dict) and body.get("clear"):
                state.clear_faults()
            if isinstance(body, dict) and "rules" in body:
                state.add_faults(body["rules"])
            return 200, {"ok": True, "faults": state.faults}
        if path == "/_admin/log" and method == "GET":
            with state.lock:
                return 200, {"entries": list(state.log)}
        if path == "/_admin/expire" and method == "POST":
            state.tokens = {}
            return 200, {"ok": True}
        return 404, {"error": "admin_not_found"}

    # ----- v1 dispatch -----
    def _v1(self, method, path, query, headers, body):
        state = self.server.state
        if path == "/v1/session/refresh" and method == "POST":
            return state.refresh_session(body), {}
        ok, reason = state.check_auth(headers)
        if not ok:
            return (401, {"error": reason, "message": "access token rejected"}, {}), {}
        if path == "/v1/pickups" and method == "GET":
            status, payload, extra_headers, meta = state.list_pickups(query, headers)
            return (status, payload, extra_headers), meta
        if path.startswith("/v1/pickups/") and method == "GET":
            pid = path[len("/v1/pickups/"):].strip("/")
            status, payload, extra_headers, meta = state.get_pickup(pid, headers)
            return (status, payload, extra_headers), meta
        if path.startswith("/v1/pickups/") and method == "PATCH":
            pid = path[len("/v1/pickups/"):].strip("/")
            status, payload, extra_headers, meta = state.patch_pickup(pid, headers, body)
            return (status, payload, extra_headers), meta
        if path == "/v1/handovers" and method == "POST":
            status, payload, extra_headers, meta = state.create_handover(headers, body)
            return (status, payload, extra_headers), meta
        return (404, {"error": "not_found"}, {}), {}

    def _handle(self, method):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query, keep_blank_values=True)
        body, body_error = self._read_body()
        state = self.server.state
        if path.startswith("/_admin/"):
            if body_error:
                status, payload = 400, {"error": body_error}
            else:
                status, payload = self._admin(method, path, body)
            self._send(status, payload)
            return
        if body_error:
            self._send(400, {"error": body_error})
            return
        rule = state.take_fault(method, path, query)
        dropped = False
        mutate_after = None
        if rule:
            action = rule.get("action")
            if action == "status":
                injected = int(rule.get("status", 503))
                raw = rule.get("body") or {"error": "injected_status", "status": injected}
                headers = {}
                if rule.get("retry_after") is not None:
                    headers["Retry-After"] = str(rule["retry_after"])
                state.record_log({
                    "method": method, "path": path, "query": {k: v[0] for k, v in query.items()},
                    "status": injected, "fault": "status:%s" % injected, "dropped": False,
                    "request_headers": self._log_headers(headers_in=self.headers),
                    "request_body": body, "response": {"injected": True},
                })
                self._send(injected, raw, headers)
                return
            if action == "delay":
                time.sleep(max(0, int(rule.get("ms", 0))) / 1000.0)
            elif action == "drop_response":
                dropped = True
            elif action == "mutate_after":
                mutate_after = rule.get("mutation")
        (status, payload, extra_headers), meta = self._v1(method, path, query, self.headers, body)
        if mutate_after:
            state.apply_admin_body(mutate_after)
        state.record_log({
            "method": method, "path": path, "query": {k: v[0] for k, v in query.items()},
            "status": status, "fault": (rule or {}).get("action"), "dropped": dropped,
            "request_headers": self._log_headers(headers_in=self.headers),
            "request_body": body, "response": meta or {},
        })
        if dropped:
            self._close_without_response()
            return
        include_body = not (status == 304)
        self._send(status, payload, extra_headers, include_body=include_body)

    def _log_headers(self, headers_in=None):
        h = self.headers
        result = {
            "if_none_match": h.get("If-None-Match"),
            "if_match": h.get("If-Match"),
            "idempotency_key": h.get("Idempotency-Key"),
            "content_type": h.get("Content-Type"),
        }
        raw = h.get("Authorization", "")
        result["auth_present"] = raw.startswith("Bearer ")
        if raw.startswith("Bearer "):
            token = raw[len("Bearer "):].strip()
            result["token_tag"] = hashlib.sha256(token.encode("utf-8")).hexdigest()[:8]
        return result

    # ----- HTTP verbs -----
    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PATCH(self):
        self._handle("PATCH")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


class JiaoJianServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    def __init__(self, addr, state):
        self.state = state
        ThreadingHTTPServer.__init__(self, addr, JiaoJianHandler)


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    lab_root = os.path.dirname(os.path.dirname(here))
    parser = argparse.ArgumentParser(description="JiaoJian lab mock API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8137)
    parser.add_argument("--data", default=os.path.join(here, "data", "seed.json"))
    parser.add_argument("--log-file", default=None)
    parser.add_argument("--ttl-ms", type=int, default=None)
    args = parser.parse_args(argv)
    state = ApiState(args.data, args.log_file, ttl_ms_override=args.ttl_ms)
    server = JiaoJianServer((args.host, args.port), state)
    actual_port = server.server_address[1]
    sys.stdout.write("JJ_MOCK_READY host=%s port=%d pid=%d\n" % (args.host, actual_port, os.getpid()))
    sys.stdout.flush()
    def _stop(signum, frame):
        threading.Thread(target=server.shutdown, daemon=True).start()
    try:
        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
    except Exception:
        pass
    try:
        server.serve_forever(poll_interval=0.05)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
