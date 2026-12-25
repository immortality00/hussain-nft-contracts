"""Changing the admin and the guardian on the two replaceable contracts (the steps: voting.py)."""

import smartpy as sp

from tests.voting import every_step


@sp.add_test()
def test_control_sellers():
    every_step("control_sellers", ("sale", "offers"))
