# -*- coding: utf-8 -*-
"""Mutant 7: forgets drafts and receipts when the client is relaunched."""
from clients.ref_client import Client as RefClient


class Client(RefClient):
    def __init__(self, base_url, store_dir, bootstrap_refresh_code):
        super().__init__(base_url, store_dir, bootstrap_refresh_code)
        self.state["drafts"] = {}
        self.state["receipts"] = {}
