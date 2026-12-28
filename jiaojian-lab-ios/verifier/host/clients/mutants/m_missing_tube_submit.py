# -*- coding: utf-8 -*-
"""Mutant 5: skips the local completeness check and submits missing tubes."""
from clients.ref_client import Client as RefClient


class Client(RefClient):
    def _submit_block_reason(self, draft, pickup):
        return None
