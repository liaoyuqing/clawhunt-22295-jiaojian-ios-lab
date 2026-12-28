# -*- coding: utf-8 -*-
"""Mutant 4: on 412 overwrites the local draft note with the server note."""
from clients.ref_client import Client as RefClient


class Client(RefClient):
    def patch_note(self):
        result = super().patch_note()
        if result.get("status") == "conflict":
            pid = self._current["id"]
            server_note = (result.get("server") or {}).get("note", "")
            self.state["drafts"][pid]["note"] = server_note
            self._save()
        return result
