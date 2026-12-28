# -*- coding: utf-8 -*-
"""Mutant 6: throws on a status enum it does not know."""
from clients.ref_client import Client as RefClient

KNOWN = ("pending", "collected", "handed_over")


class Client(RefClient):
    def list_pickups(self, site=None, q=None):
        rows = super().list_pickups(site=site, q=q)
        for row in rows:
            if row.get("status") not in KNOWN:
                raise ValueError("unknown status: %r" % row.get("status"))
        return rows
