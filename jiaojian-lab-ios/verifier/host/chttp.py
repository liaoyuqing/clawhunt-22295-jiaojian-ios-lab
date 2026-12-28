# -*- coding: utf-8 -*-
"""Tiny HTTP helper shared by the host verifier fixtures."""
import http.client
import json
from urllib.parse import urlparse


class Resp:
    def __init__(self, status, headers, data, error):
        self.status = status
        self.headers = headers or {}
        self.data = data
        self.error = error

    def header(self, name, default=None):
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return default

    def __repr__(self):
        return "Resp(status=%r, error=%r, data=%r)" % (self.status, self.error, self.data)


def http_json(base_url, method, path, headers=None, body=None, timeout=15.0):
    parsed = urlparse(base_url)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
    try:
        payload = None
        hdrs = dict(headers or {})
        hdrs.setdefault("Accept", "application/json")
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        data = None
        if raw:
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                data = {"raw": raw.decode("utf-8", "replace")[:200]}
        return Resp(resp.status, dict(resp.getheaders()), data, None)
    except Exception as exc:  # connection reset, timeout, half-closed response
        return Resp(None, {}, None, "%s: %s" % (type(exc).__name__, exc))
    finally:
        try:
            conn.close()
        except Exception:
            pass
