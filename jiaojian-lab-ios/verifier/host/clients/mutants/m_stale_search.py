# -*- coding: utf-8 -*-
"""Mutant 2: no generation guard - whichever response arrives last wins."""
from clients.ref_client import Client as RefClient


class Client(RefClient):
    def _should_publish(self, generation):
        return True
