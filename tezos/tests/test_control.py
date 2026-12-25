"""Changing the admin and the guardian on the two permanent contracts (the steps: voting.py)."""

import smartpy as sp

from tests.voting import every_step


@sp.add_test()
def test_control():
    every_step("control", ("collection", "payout"))
