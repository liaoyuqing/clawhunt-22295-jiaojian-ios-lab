# -*- coding: utf-8 -*-
"""Mutant 3: generates a fresh Idempotency-Key on every retry."""
import uuid

from clients.ref_client import Client as RefClient


class Client(RefClient):
    def _idempotency_key_for_attempt(self, key, attempt):
        if attempt == 0:
            return key
        fresh = "jj-" + uuid.uuid4().hex
        pid = self._current["id"]
        draft = self.state["drafts"].get(pid)
        if draft is not None:
            draft["idem_key"] = fresh
            self._save()
        return fresh
