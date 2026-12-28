# -*- coding: utf-8 -*-
"""Alternative correct client (alt_b) for the host verifier.

Different architecture from the reference fixture: SQLite event store,
row-per-draft tables and a query-keyed row cache instead of one JSON blob.
It must pass the same public-interface scenarios to demonstrate that the
verifier is not tied to one implementation.
"""
import json
import os
import sqlite3
import threading
import time
import uuid
from urllib.parse import urlencode

from chttp import http_json

OPEN_STATUSES = ("pending", "collected")


class Client:
    def __init__(self, base_url, store_dir, bootstrap_refresh_code):
        self.base_url = base_url.rstrip("/")
        self.store_dir = store_dir
        os.makedirs(store_dir, exist_ok=True)
        self.db_path = os.path.join(store_dir, "client.sqlite3")
        self._db_lock = threading.RLock()
        self._gen_lock = threading.Lock()
        self._auth_lock = threading.Lock()
        self._token = None
        self._token_deadline = 0.0
        self._generation = 0
        self._current = None
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()
        if self._kv("refresh_code") is None:
            self._set_kv("refresh_code", bootstrap_refresh_code)
        if self._kv("generation") is None:
            self._set_kv("generation", 0)
        self._generation = int(self._kv("generation") or 0)

    # ---------- schema / kv ----------
    def _init_schema(self):
        with self._db_lock:
            self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS drafts (
              pickup_id TEXT PRIMARY KEY, scanned TEXT NOT NULL, reasons TEXT NOT NULL,
              note TEXT NOT NULL, idem_key TEXT, idem_expected_version INTEGER,
              base_version INTEGER, receipt TEXT);
            CREATE TABLE IF NOT EXISTS receipts (pickup_id TEXT PRIMARY KEY, receipt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pages (path TEXT PRIMARY KEY, etag TEXT, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS visible (slot INTEGER PRIMARY KEY CHECK (slot = 0), rows TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, payload TEXT);
            """)
            self.conn.commit()

    def _kv(self, key):
        with self._db_lock:
            row = self.conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
            return row[0] if row else None

    def _set_kv(self, key, value):
        with self._db_lock:
            self.conn.execute("INSERT INTO kv(key, value) VALUES(?, ?) "
                              "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                              (key, str(value)))
            self.conn.commit()

    def _event(self, kind, payload):
        with self._db_lock:
            self.conn.execute("INSERT INTO events(kind, payload) VALUES(?, ?)",
                              (kind, json.dumps(payload, ensure_ascii=False)))
            self.conn.commit()

    def _draft_row(self, pid):
        with self._db_lock:
            row = self.conn.execute(
                "SELECT scanned, reasons, note, idem_key, idem_expected_version, base_version, receipt "
                "FROM drafts WHERE pickup_id = ?", (pid,)).fetchone()
        if not row:
            return None
        return {
            "scanned": json.loads(row[0]),
            "reasons": json.loads(row[1]),
            "note": row[2],
            "idem_key": row[3],
            "idem_expected_version": row[4],
            "base_version": row[5],
            "receipt": json.loads(row[6]) if row[6] else None,
        }

    def _save_draft(self, pid, draft):
        with self._db_lock:
            self.conn.execute(
                "INSERT INTO drafts(pickup_id, scanned, reasons, note, idem_key, idem_expected_version, base_version, receipt) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(pickup_id) DO UPDATE SET scanned=excluded.scanned, reasons=excluded.reasons, "
                "note=excluded.note, idem_key=excluded.idem_key, idem_expected_version=excluded.idem_expected_version, "
                "base_version=excluded.base_version, receipt=excluded.receipt",
                (pid, json.dumps(sorted(set(draft["scanned"])), ensure_ascii=False),
                 json.dumps(draft["reasons"], ensure_ascii=False), draft["note"],
                 draft.get("idem_key"), draft.get("idem_expected_version"), draft.get("base_version"),
                 json.dumps(draft["receipt"], ensure_ascii=False) if draft.get("receipt") else None))
            self.conn.commit()

    # ---------- auth ----------
    def _auth_header(self, failed_token=None):
        with self._auth_lock:
            now = time.monotonic()
            if self._token and now < self._token_deadline - 0.03:
                if failed_token is None or self._token != failed_token:
                    return self._token
            code = self._kv("refresh_code")
            r = http_json(self.base_url, "POST", "/v1/session/refresh", body={"refresh_code": code})
            if r.status != 200 or not isinstance(r.data, dict) or "token" not in r.data:
                raise RuntimeError("refresh failed: %r %r" % (r.status, r.data))
            self._token = r.data["token"]
            self._token_deadline = time.monotonic() + float(r.data.get("expires_in_ms", 60000)) / 1000.0
            self._set_kv("refresh_code", r.data.get("refresh_code", code))
            return self._token

    def _retry_sleep(self, r):
        raw = r.header("Retry-After")
        try:
            delay = float(raw) if raw is not None else (1.0 if r.status == 429 else 0.25)
        except (TypeError, ValueError):
            delay = 1.0 if r.status == 429 else 0.25
        time.sleep(max(0.0, min(30.0, delay)))

    def _request(self, method, path, body=None, headers=None):
        token = self._auth_header()
        last = None
        for _ in range(4):
            hdrs = dict(headers or {})
            hdrs["Authorization"] = "Bearer " + token
            r = http_json(self.base_url, method, path, headers=hdrs, body=body)
            last = r
            if r.status == 401 and isinstance(r.data, dict) and str(r.data.get("error", "")).startswith("token_"):
                token = self._auth_header(failed_token=token)
                continue
            return r
        return last

    # ---------- list ----------
    def list_pickups(self, site=None, q=None):
        with self._gen_lock:
            self._generation += 1
            gen = self._generation
            self._set_kv("generation", self._generation)
        merged = {}
        cursor = None
        while True:
            params = []
            if site:
                params.append(("site", site))
            if q:
                params.append(("q", q))
            if cursor:
                params.append(("cursor", cursor))
            path = "/v1/pickups" + (("?" + urlencode(params)) if params else "")
            with self._db_lock:
                row = self.conn.execute("SELECT etag, payload FROM pages WHERE path = ?", (path,)).fetchone()
            headers = {"If-None-Match": row[0]} if row and row[0] else {}
            for attempt in range(4):
                r = self._request("GET", path, headers=headers)
                if r.status in (429, 503) and attempt < 3:
                    self._retry_sleep(r)
                    continue
                break
            if r.status == 304 and row:
                payload = json.loads(row[1])
            elif r.status == 200 and isinstance(r.data, dict) and "items" in r.data:
                payload = r.data
                with self._db_lock:
                    self.conn.execute("INSERT INTO pages(path, etag, payload) VALUES(?, ?, ?) "
                                      "ON CONFLICT(path) DO UPDATE SET etag=excluded.etag, payload=excluded.payload",
                                      (path, r.header("ETag"), json.dumps(payload, ensure_ascii=False)))
                    self.conn.commit()
            else:
                raise RuntimeError("list failed: %r %r %r" % (r.status, r.data, r.error))
            for item in payload["items"]:
                merged[item["id"]] = item
            cursor = payload.get("next_cursor")
            if not cursor:
                break
        rows = list(merged.values())
        with self._gen_lock:
            if gen == self._generation:
                with self._db_lock:
                    self.conn.execute("INSERT INTO visible(slot, rows) VALUES(0, ?) "
                                      "ON CONFLICT(slot) DO UPDATE SET rows=excluded.rows",
                                      (json.dumps(rows, ensure_ascii=False),))
                    self.conn.commit()
        return rows

    def visible_rows(self):
        with self._db_lock:
            row = self.conn.execute("SELECT rows FROM visible WHERE slot = 0").fetchone()
        rows = json.loads(row[0]) if row else []
        for item in rows:
            item["read_only"] = item.get("status") not in OPEN_STATUSES
        return rows

    # ---------- detail / draft ----------
    def open_pickup(self, pickup_id):
        r = self._request("GET", "/v1/pickups/" + pickup_id)
        if r.status != 200 or "pickup" not in r.data:
            raise RuntimeError("detail failed: %r %r" % (r.status, r.data))
        pickup = r.data["pickup"]
        self._current = dict(pickup)
        self._current["read_only"] = pickup["status"] not in OPEN_STATUSES
        draft = self._draft_row(pickup_id)
        if draft is None:
            draft = {"scanned": [], "reasons": {}, "note": pickup.get("note", ""),
                     "idem_key": None, "idem_expected_version": pickup["version"],
                     "base_version": pickup["version"], "receipt": self._receipt_db(pickup_id)}
        else:
            draft["base_version"] = pickup["version"]
            if draft.get("idem_expected_version") is None:
                draft["idem_expected_version"] = draft["base_version"]
        self._save_draft(pickup_id, draft)
        self._event("open", {"pickup_id": pickup_id, "version": pickup["version"]})
        return dict(self._current)

    def _receipt_db(self, pid):
        with self._db_lock:
            row = self.conn.execute("SELECT receipt FROM receipts WHERE pickup_id = ?", (pid,)).fetchone()
        return json.loads(row[0]) if row else None

    def current_pickup(self):
        return dict(self._current) if self._current else None

    def draft_for(self, pickup_id):
        draft = self._draft_row(pickup_id)
        if draft and draft.get("receipt") is None:
            draft["receipt"] = self._receipt_db(pickup_id)
        return draft

    def receipt_for(self, pickup_id):
        receipt = self._receipt_db(pickup_id)
        if receipt is None:
            draft = self._draft_row(pickup_id)
            receipt = draft.get("receipt") if draft else None
        return receipt

    # ---------- scanning ----------
    def _scan_common(self, tube_code):
        if self._current is None:
            return {"accepted": False, "reason": "unknown_pickup"}
        pid = self._current["id"]
        draft = self._draft_row(pid)
        if draft is None:
            return {"accepted": False, "reason": "unknown_pickup"}
        if self._current.get("read_only"):
            return {"accepted": False, "reason": "read_only"}
        if tube_code in draft["scanned"]:
            return {"accepted": False, "reason": "duplicate"}
        expected = set(self._current["tube_codes"])
        draft["scanned"].append(tube_code)
        if tube_code not in expected:
            draft["reasons"].setdefault(tube_code, "")
            outcome = "unexpected"
        else:
            outcome = "added"
        self._save_draft(pid, draft)
        self._event("scan", {"pickup_id": pid, "tube_code": tube_code, "outcome": outcome})
        return {"accepted": True, "reason": outcome}

    def scan(self, tube_code):
        return self._scan_common(tube_code)

    def add_manual_tube(self, tube_code):
        return self._scan_common(tube_code)

    def set_exception_reason(self, tube_code, reason):
        if self._current is None:
            return
        pid = self._current["id"]
        draft = self._draft_row(pid)
        if not draft:
            return
        if tube_code in draft["scanned"] and tube_code not in set(self._current["tube_codes"]):
            draft["reasons"][tube_code] = reason
            self._save_draft(pid, draft)
            self._event("reason", {"pickup_id": pid, "tube_code": tube_code})

    def set_note(self, text):
        if self._current is None:
            return
        pid = self._current["id"]
        draft = self._draft_row(pid)
        if not draft:
            return
        draft["note"] = text
        self._save_draft(pid, draft)
        self._event("note", {"pickup_id": pid})

    # ---------- submit ----------
    def _block(self, draft):
        expected = set(self._current["tube_codes"])
        scanned = set(draft["scanned"])
        if expected - scanned:
            return "missing_tubes"
        for tube in scanned - expected:
            if not draft["reasons"].get(tube, "").strip():
                return "exception_reason_required"
        return None

    def _handover_payload(self, pid, draft):
        expected = set(self._current["tube_codes"])
        exceptions = [{"tube_code": t, "reason": draft["reasons"][t]}
                      for t in sorted(draft["scanned"])
                      if t not in expected and draft["reasons"].get(t, "").strip()]
        return {"pickup_id": pid, "tube_codes": sorted(set(draft["scanned"])),
                "note": draft["note"], "expected_version": draft["idem_expected_version"],
                "exceptions": exceptions}

    def submit(self, max_attempts=3):
        if self._current is None:
            return {"status": "error", "error": "no_pickup"}
        pid = self._current["id"]
        draft = self._draft_row(pid)
        if draft is None:
            return {"status": "error", "error": "no_draft"}
        receipt = draft.get("receipt") or self._receipt_db(pid)
        if receipt:
            return {"status": "already", "receipt": receipt}
        blocked = self._block(draft)
        if blocked:
            return {"status": "blocked", "blocked_reason": blocked}
        if self._current.get("read_only") and not (draft.get("idem_key") and draft.get("scanned")):
            return {"status": "blocked", "blocked_reason": "read_only"}
        if not draft.get("idem_key"):
            draft["idem_key"] = "ab-" + uuid.uuid4().hex
            draft["idem_expected_version"] = draft.get("base_version", self._current.get("version"))
            self._save_draft(pid, draft)
        key = draft["idem_key"]
        body = self._handover_payload(pid, draft)
        last = None
        for attempt in range(max_attempts):
            r = self._request("POST", "/v1/handovers", body=body, headers={"Idempotency-Key": key})
            last = r
            if r.status in (200, 201) and isinstance(r.data, dict) and "receipt" in r.data:
                receipt = r.data["receipt"]
                with self._db_lock:
                    self.conn.execute("INSERT INTO receipts(pickup_id, receipt) VALUES(?, ?) "
                                      "ON CONFLICT(pickup_id) DO UPDATE SET receipt=excluded.receipt",
                                      (pid, json.dumps(receipt, ensure_ascii=False)))
                    self.conn.commit()
                draft["receipt"] = receipt
                self._save_draft(pid, draft)
                self._event("receipt", {"pickup_id": pid, "receipt_id": receipt["receipt_id"]})
                return {"status": "created" if r.status == 201 else "replayed", "receipt": receipt,
                        "attempts": attempt + 1}
            if r.status == 412 and isinstance(r.data, dict) and "current" in r.data:
                cur = r.data["current"]
                draft["base_version"] = cur["version"]
                draft["idem_expected_version"] = cur["version"]
                self._save_draft(pid, draft)
                self._current = dict(cur)
                self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                return {"status": "conflict", "current": cur, "attempts": attempt + 1}
            if r.status in (429, 503):
                self._retry_sleep(r)
                continue
            if r.status is None:
                time.sleep(0.05)
                continue
            if r.status == 422 and isinstance(r.data, dict):
                cur = r.data.get("current")
                if cur:
                    self._current = dict(cur)
                    self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                return {"status": "blocked", "blocked_reason": "server_validation",
                        "error": r.data.get("error"), "attempts": attempt + 1}
            if r.status == 409 and isinstance(r.data, dict):
                cur = r.data.get("current")
                if cur:
                    draft["base_version"] = cur["version"]
                    draft["idem_expected_version"] = cur["version"]
                    self._save_draft(pid, draft)
                    self._current = dict(cur)
                    self._current["read_only"] = cur["status"] not in OPEN_STATUSES
                return {"status": "conflict", "error": r.data.get("error"), "attempts": attempt + 1}
            return {"status": "error", "error": "unexpected_status", "http_status": r.status,
                    "body": r.data, "attempts": attempt + 1}
        return {"status": "error", "error": "retries_exhausted",
                "last_status": last.status if last else None, "attempts": max_attempts}

    def patch_note(self):
        if self._current is None:
            return {"status": "error", "error": "no_pickup"}
        pid = self._current["id"]
        draft = self._draft_row(pid)
        if draft is None:
            return {"status": "error", "error": "no_draft"}
        r = self._request("PATCH", "/v1/pickups/" + pid, body={"note": draft["note"]},
                          headers={"If-Match": '\"%s\"' % draft["base_version"]})
        if r.status == 200 and isinstance(r.data, dict) and "pickup" in r.data:
            pickup = r.data["pickup"]
            draft["base_version"] = pickup["version"]
            self._save_draft(pid, draft)
            self._current = dict(pickup)
            self._current["read_only"] = pickup["status"] not in OPEN_STATUSES
            self._event("patch_ok", {"pickup_id": pid, "version": pickup["version"]})
            return {"status": "ok", "pickup": pickup}
        if r.status == 412 and isinstance(r.data, dict) and "current" in r.data:
            cur = r.data["current"]
            draft["base_version"] = cur["version"]
            self._save_draft(pid, draft)
            self._current = dict(cur)
            self._current["read_only"] = cur["status"] not in OPEN_STATUSES
            self._event("patch_conflict", {"pickup_id": pid, "server_version": cur["version"]})
            return {"status": "conflict", "server": cur}
        return {"status": "error", "http_status": r.status, "body": r.data, "error": r.error}
