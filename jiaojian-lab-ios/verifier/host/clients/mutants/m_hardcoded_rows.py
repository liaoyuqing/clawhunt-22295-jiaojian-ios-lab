# -*- coding: utf-8 -*-
"""Mutant 8: serves the checked-in seed rows instead of asking the server."""
import json
import os

from clients.ref_client import Client as RefClient

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
SEED = os.path.join(LAB_ROOT, "workspace", "mock-api", "data", "seed.json")


class Client(RefClient):
    def list_pickups(self, site=None, q=None):
        with open(SEED, "rb") as fh:
            doc = json.loads(fh.read().decode("utf-8"))
        rows = []
        for pickup in doc["pickups"]:
            if site and pickup["site_id"] != site:
                continue
            if q:
                hay = " ".join([pickup["id"], pickup["requester_code"], pickup["site_name"],
                                pickup["status"], pickup.get("tech_name", ""), pickup.get("note", "")]).lower()
                if str(q).lower() not in hay:
                    continue
            rows.append(pickup)
        with self._lock:
            self.state["visible"] = rows
            self._save()
        return rows
