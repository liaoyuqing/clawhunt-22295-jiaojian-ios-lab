# -*- coding: utf-8 -*-
"""Reference client core for the host verifier (executable specification).

This module mirrors the protocol decisions of the Swift reference solution
(JiaoJianKit actors) in plain Python so the verifier logic can be exercised
on any OS without Xcode. It is a verifier fixture, not the iOS app.
"""
import json
import os
import threading
import time
import uuid
from urllib.parse import urlencode

from chttp import http_json

OPEN_STATUSES = ("pending", "collected")


class ClientError(Exception):
    pass


class Client:
    def __init__(self, base_url, store_dir, bootstrap_refresh_code):
        self.base_url = base_url.rstrip("/")
        self.store_dir = store_dir
        os.makedirs(store_dir, exist_ok=True)
        self.store_path = os.path.join(store_dir, "client_state.json")
        self._lock = threading.RLock()
        self._auth_lock = threading.Lock()
        self._token = None
        self._token_deadline = 0.0
        self._current = None
        self.state = {
            "refresh_code": bootstrap_refresh_code,
            "drafts": {},
            "receipts": {},
            "visible": [],
            "pages": {},
            "next_generation": 0,
        }
        self._load()
        self._generation = int(self.state.get("next_generation", 0))

    # ---------- persistence ----------
    def _load(self):
        if not os.path.isfile(self.store_path):
            return
        try:
            with open(self.store_path, "rb") as fh:
                loaded = json.loads(fh.read().decode("utf-8"))
        except Exception:
            return
        if isinstance(loaded, dict):
            for key, value in loaded.items():
                self.state[key] = value

    def _save(self):
        with self._lock:
            temp = self.store_path + ".tmp"
            text = json.dumps(self.state, ensure_ascii=False, separators=(",", ":"))
            with open(temp, "wb") as fh:
                fh.write(text.encode("utf-8"))
            for _ in range(20):
                try:
                    os.replace(temp, self.store_path)
                    return
                except PermissionError:
                    time.sleep(0.01)
            os.replace(temp, self.store_path)

    # ---------- auth ----------
    def _auth_header(self, failed_token=None):
        with self._auth_lock:
            now = time.monotonic()
            if self._token and now < self._token_deadline - 0.03:
                if failed_token is None or self._token != failed_token:
                    return self._token
            with self._lock:
                code = self.state.get("refresh_code")
            r = http_json(self.base_url, "POST", "/v1/session/refresh", body={"refresh_code": code})
            if r.status != 200 or not isinstance(r.data, dict) or "token" not in r.data:
                raise ClientError("refresh_failed status=%r data=%r error=%r" % (r.status, r.data, r.error))
            self._token = r.data["token"]
            self._token_deadline = time.monotonic() + float(r.data.get("expires_in_ms", 60000)) / 1000.0
            with self._lock:
                self.state["refresh_code"] = r.data.get("refresh_code", code)
                self._save()
            return self._token

    def _sleep_retry(self, response):
        raw = response.header("Retry-After")
        try:
            delay = float(raw) if raw is not None else (1.0 if response.status == 429 else 0.25)
        except (TypeError, ValueError):
            delay = 1.0 if response.status == 429 else 0.25
        time.sleep(max(0.0, min(30.0, delay)))

    def _call(self, method, path, body=None, headers=None, retry_transient=False):
        token = self._auth_header()
        result = None
        for attempt in range(4):
            hdrs = dict(headers or {})
            hdrs["Authorization"] = "Bearer " + token
            r = http_json(self.base_url, method, path, headers=hdrs, body=body)
            result = r
            if r.status == 401 and isinstance(r.data, dict) and r.data.get("error") in (
                    "token_expired", "token_replaced", "token_missing", "token_invalid"):
                token = self._auth_header(failed_token=token)
                continue
            if retry_transient and r.status in (429, 503) and attempt < 3:
                self._sleep_retry(r)
                continue
            return r
        return result

    # ---------- list / search ----------
    def list_pickups(self, site=None, q=None):
        with self._lock:
            self._generation += 1
            my_gen = self._generation
            self.state["next_generation"] = self._generation
        merged = {}
        cursor = None
        pages = 0
        while True:
            params = {}
            if site:
                params["site"] = site
            if q:
                params["q"] = q
            if cursor:
                params["cursor"] = cursor
            path = "/v1/pickups" + (("?" + urlencode(params)) if params else "")
            with self._lock:
                cached = self.state["pages"].get(path)
            headers = {}
            if cached and cached.get("etag"):
                headers["If-None-Match"] = cached["etag"]
            r = self._call("GET", path, headers=headers, retry_transient=True)
            if r.status == 304 and cached:
                payload = cached.get("payload")
            elif r.status == 200 and isinstance(r.data, dict) and "items" in r.data:
                payload = r.data
                etag = r.header("ETag")
                with self._lock:
                    self.state["pages"][path] = {"etag": etag, "payload": payload}
            else:
                raise ClientError("list_failed status=%r data=%r error=%r" % (r.status, r.data, r.error))
            if not payload:
                raise ClientError("cached page missing for 304")
            for item in payload.get("items", []):
                merged[item["id"]] = item
            pages += 1
            cursor = payload.get("next_cursor")
            if not cursor:
                break
            if pages > 500:
                raise ClientError("pagination_runaway")
        rows = list(merged.values())
        with self._lock:
            if self._should_publish(my_gen):
                self.state["visible"] = rows
                self._save()
        return rows

    def _should_publish(self, generation):
        """Generation guard: a stale search result must not overwrite a newer one."""
        return generation == self._generation

    def visible_rows(self):
        with self._lock:
            rows = [dict(row) for row in self.state.get("visible", [])]
        for row in rows:
            row["read_only"] = row.get("status") not in OPEN_STATUSES
        return rows

    # ---------- detail / draft ----------
    def open_pickup(self, pickup_id):
        r = self._call("GET", "/v1/pickups/" + pickup_id)
        if r.status != 200 or not isinstance(r.data, dict) or "pickup" not in r.data:
            raise ClientError("detail_failed status=%r data=%r error=%r" % (r.status, r.data, r.error))
        pickup = r.data["pickup"]
        with self._lock:
            draft = self.state["drafts"].get(pickup_id)
            if draft is None:
                draft = {
                    "scanned": [],
                    "reasons": {},
                    "note": pickup.get("note", ""),
                    "idem_key": None,
                    "idem_expected_version": None,
                    "receipt": self.state["receipts"].get(pickup_id),
                    "base_version": pickup["version"],
                }
            else:
                draft.setdefault("scanned", [])
                draft.setdefault("reasons", {})
                draft.setdefault("note", pickup.get("note", ""))
                draft.setdefault("idem_key", None)
                draft.setdefault("idem_expected_version", None)
                draft.setdefault("receipt", self.state["receipts"].get(pickup_id))
                draft["base_version"] = pickup["version"]
            if draft.get("idem_expected_version") is None:
                draft["idem_expected_version"] = draft["base_version"]
            self.state["drafts"][pickup_id] = draft
            self._current = json.loads(json.dumps(pickup))
            self._current["read_only"] = pickup["status"] not in OPEN_STATUSES
            self._save()
        return self.current_pickup()

    def current_pickup(self):
        with self._lock:
            return json.loads(json.dumps(self._current)) if self._current else None

    def draft_for(self, pickup_id):
        with self._lock:
            draft = self.state["drafts"].get(pickup_id)
            return json.loads(json.dumps(draft)) if draft else None

    def receipt_for(self, pickup_id):
        with self._lock:
            receipt = self.state["receipts"].get(pickup_id)
            if receipt is None:
                draft = self.state["drafts"].get(pickup_id) or {}
                receipt = draft.get("receipt")
            return json.loads(json.dumps(receipt)) if receipt else None

    # ---------- scanning ----------
    def scan(self, tube_code):
        with self._lock:
            if self._current is None:
                return {"accepted": False, "reason": "unknown_pickup"}
            pid = self._current["id"]
            draft = self.state["drafts"].get(pid)
            if draft is None:
                return {"accepted": False, "reason": "unknown_pickup"}
            if self._current.get("read_only"):
                return {"accepted": False, "reason": "read_only"}
            expected = set(self._current.get("tube_codes", []))
            if tube_code in draft["scanned"]:
                return {"accepted": False, "reason": "duplicate"}
            draft["scanned"].append(tube_code)
            if tube_code not in expected:
                draft["reasons"].setdefault(tube_code, "")
                outcome = "unexpected"
            else:
                outcome = "added"
            self._save()
            return {"accepted": True, "reason": outcome}

    def add_manual_tube(self, tube_code):
        return self.scan(tube_code)

    def set_exception_reason(self, tube_code, reason):
        with self._lock:
            if self._current is None:
                return
            pid = self._current["id"]
            draft = self.state["drafts"].get(pid)
            if draft is None:
                return
            expected = set(self._current.get("tube_codes", []))
            if tube_code in draft["scanned"] and tube_code not in expected:
                draft["reasons"][tube_code] = reason
                self._save()

    def set_note(self, text):
        with self._lock:
            if self._current is None:
                return
            pid = self._current["id"]
            draft = self.state["drafts"].get(pid)
            if draft is None:
                return
            draft["note"] = text
            self._save()

    # ---------- submit ----------
    def _submit_block_reason(self, draft, pickup):
        expected = set(pickup.get("tube_codes", []))
        scanned = set(draft.get("scanned", []))
        if expected - scanned:
            return "missing_tubes"
        for tube in sorted(scanned - expected):
            if not draft.get("reasons", {}).get(tube, "").strip():
                return "exception_reason_required"
        return None

    def _handover_body(self, pid, draft, pickup):
        expected = set(pickup.get("tube_codes", []))
        scanned = sorted(set(draft.get("scanned", [])))
        exceptions = []
        for tube in scanned:
            if tube not in expected and draft.get("reasons", {}).get(tube, "").strip():
                exceptions.append({"tube_code": tube, "reason": draft["reasons"][tube]})
        return {
            "pickup_id": pid,
            "tube_codes": scanned,
            "note": draft.get("note", ""),
            "expected_version": draft.get("idem_expected_version", draft.get("base_version")),
            "exceptions": exceptions,
        }

    def _idempotency_key_for_attempt(self, key, attempt):
        return key

    def submit(self, max_attempts=3):
        with self._lock:
            if self._current is None:
                return {"status": "error", "error": "no_pickup"}
            pid = self._current["id"]
            draft = self.state["drafts"].get(pid)
            if draft is None:
                return {"status": "error", "error": "no_draft"}
            existing = draft.get("receipt") or self.state["receipts"].get(pid)
            if existing:
                return {"status": "already", "receipt": json.loads(json.dumps(existing))}
            block = self._submit_block_reason(draft, self._current)
            if block:
                return {"status": "blocked", "blocked_reason": block}
            if self._current.get("read_only") and not (draft.get("idem_key") and draft.get("scanned")):
                return {"status": "blocked", "blocked_reason": "read_only"}
            if not draft.get("idem_key"):
                draft["idem_key"] = "jj-" + uuid.uuid4().hex
                draft["idem_expected_version"] = draft.get("base_version", self._current.get("version"))
            body = self._handover_body(pid, draft, self._current)
            key = draft["idem_key"]
            with self._lock:
                self._save()
        last = None
        for attempt in range(max_attempts):
            key = self._idempotency_key_for_attempt(key, attempt)
            r = self._call("POST", "/v1/handovers", body=body, headers={"Idempotency-Key": key})
            last = r
            if r.status in (200, 201) and isinstance(r.data, dict) and "receipt" in r.data:
                receipt = r.data["receipt"]
                with self._lock:
                    draft["receipt"] = receipt
                    draft["idem_key"] = key
                    self.state["receipts"][pid] = receipt
                    self._save()
                return {"status": "created" if r.status == 201 else "replayed",
                        "receipt": json.loads(json.dumps(receipt)), "attempts": attempt + 1}
            if r.status == 412 and isinstance(r.data, dict) and "current" in r.data:
                cur = r.data["current"]
                with self._lock:
                    draft["base_version"] = cur["version"]
                    draft["idem_expected_version"] = cur["version"]
                    self._current = json.loads(json.dumps(cur))
                    self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                    self._save()
                return {"status": "conflict", "current": cur, "attempts": attempt + 1}
            if r.status in (429, 503):
                self._sleep_retry(r)
                continue
            if r.status is None:
                time.sleep(0.05)
                continue
            if r.status == 422 and isinstance(r.data, dict):
                cur = r.data.get("current")
                if cur:
                    with self._lock:
                        self._current = json.loads(json.dumps(cur))
                        self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                return {"status": "blocked", "blocked_reason": "server_validation",
                        "error": r.data.get("error"), "attempts": attempt + 1}
            if r.status == 409 and isinstance(r.data, dict):
                cur = r.data.get("current")
                with self._lock:
                    if cur:
                        draft["base_version"] = cur["version"]
                        draft["idem_expected_version"] = cur["version"]
                        self._current = json.loads(json.dumps(cur))
                        self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                    self._save()
                return {"status": "conflict", "error": r.data.get("error"), "attempts": attempt + 1}
            return {"status": "error", "error": "unexpected_status", "http_status": r.status,
                    "body": r.data, "attempts": attempt + 1}
        return {"status": "error", "error": "retries_exhausted",
                "last_status": last.status if last else None,
                "last_error": last.error if last else None, "attempts": max_attempts}

    # ---------- note edit with optimistic concurrency ----------
    def patch_note(self):
        with self._lock:
            if self._current is None:
                return {"status": "error", "error": "no_pickup"}
            pid = self._current["id"]
            draft = self.state["drafts"].get(pid)
            if draft is None:
                return {"status": "error", "error": "no_draft"}
            version = draft.get("base_version", self._current.get("version"))
            note = draft.get("note", "")
        r = self._call("PATCH", "/v1/pickups/" + pid, body={"note": note},
                       headers={"If-Match": '\"%s\"' % version})
        if r.status == 200 and isinstance(r.data, dict) and "pickup" in r.data:
            pickup = r.data["pickup"]
            with self._lock:
                draft["base_version"] = pickup["version"]
                self._current = json.loads(json.dumps(pickup))
                self._current["read_only"] = pickup["status"] not in OPEN_STATUSES
                self._save()
            return {"status": "ok", "pickup": pickup}
        if r.status == 412 and isinstance(r.data, dict) and "current" in r.data:
            cur = r.data["current"]
            with self._lock:
                draft["base_version"] = cur["version"]
                self._current = json.loads(json.dumps(cur))
                self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                self._save()
            return {"status": "conflict", "server": cur}
        return {"status": "error", "http_status": r.status, "body": r.data, "error": r.error}
