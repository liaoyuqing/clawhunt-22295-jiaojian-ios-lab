# -*- coding: utf-8 -*-
"""Independent oracle: recomputes expected state from the mock server truth
and the HTTP request log, never from client internals."""

OPEN_STATUSES = ("pending", "collected")


def _haystack(pickup):
    return " ".join([pickup["id"], pickup.get("requester_code", ""), pickup.get("site_name", ""),
                     pickup.get("status", ""), pickup.get("tech_name", ""), pickup.get("note", "")]).lower()


def visible_ids(state, site=None, q=None):
    """Server truth: the sorted ids a correct list query must show."""
    rows = []
    for pickup in state.get("pickups", []):
        if site and pickup["site_id"] != site:
            continue
        if q and str(q).lower() not in _haystack(pickup):
            continue
        rows.append(pickup["id"])
    return sorted(rows)


def expected_tubes(state, pickup_id):
    for pickup in state.get("pickups", []):
        if pickup["id"] == pickup_id:
            return sorted(pickup["tube_codes"])
    return None


def handover_posts(entries, pickup_id=None):
    """Every POST /v1/handovers attempt for a pickup, including injected faults."""
    out = []
    for entry in entries:
        if entry.get("method") == "POST" and entry.get("path") == "/v1/handovers":
            body = entry.get("request_body") or {}
            if pickup_id is None or body.get("pickup_id") == pickup_id:
                out.append(entry)
    return out


def receipts_from_log(entries):
    """Receipt ids from every processed create (201), including dropped responses."""
    ids = []
    for entry in entries:
        if entry.get("method") == "POST" and entry.get("path") == "/v1/handovers" and entry.get("status") == 201:
            receipt_id = (entry.get("response") or {}).get("receipt_id")
            if receipt_id:
                ids.append(receipt_id)
    return sorted(set(ids))


def refresh_ok(entries):
    return [e for e in entries if e.get("method") == "POST" and e.get("path") == "/v1/session/refresh"
            and e.get("status") == 200]


def refresh_rejected(entries):
    return [e for e in entries if e.get("method") == "POST" and e.get("path") == "/v1/session/refresh"
            and e.get("status") == 401]


def list_requests(entries, only_200=False, only_304=False):
    out = []
    for entry in entries:
        if entry.get("method") == "GET" and entry.get("path") == "/v1/pickups":
            if only_200 and entry.get("status") != 200:
                continue
            if only_304 and entry.get("status") != 304:
                continue
            out.append(entry)
    return out


def patch_requests(entries, pickup_id=None):
    out = []
    for entry in entries:
        if entry.get("method") == "PATCH" and str(entry.get("path", "")).startswith("/v1/pickups/"):
            if pickup_id is None or entry.get("path") == "/v1/pickups/" + pickup_id:
                out.append(entry)
    return out
