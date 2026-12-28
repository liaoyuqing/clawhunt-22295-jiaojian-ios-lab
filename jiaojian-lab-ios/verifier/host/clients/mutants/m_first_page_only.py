# -*- coding: utf-8 -*-
"""Mutant 1: only fetches the first page (ignores next_cursor)."""
import json
from urllib.parse import urlencode

from clients.ref_client import Client as RefClient, ClientError


class Client(RefClient):
    def list_pickups(self, site=None, q=None):
        with self._lock:
            self._generation += 1
            my_gen = self._generation
            self.state["next_generation"] = self._generation
        params = {}
        if site:
            params["site"] = site
        if q:
            params["q"] = q
        path = "/v1/pickups" + (("?" + urlencode(params)) if params else "")
        r = self._call("GET", path)
        if r.status != 200 or not isinstance(r.data, dict):
            raise ClientError("list_failed %r" % (r.status,))
        rows = list(r.data.get("items", []))
        with self._lock:
            self.state["visible"] = rows
            self._save()
        return rows
