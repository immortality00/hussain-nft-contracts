"""The offers contract's `record`, against a collection that lies.

The real collection always reports `accept_held`'s purchase as it was asked,
so these checks can't fail with it. Here a stand-in collection reports the
purchase changed in one field at a time, or sends tez with it: each must be
refused, and nothing else may pass while no offer is being accepted.
"""

import smartpy as sp

from contracts.offers import offers
from contracts.types import htypes
from deploy.metadata import on_chain, plain_metadata
from tests.setup import accounts, at

NOW = 1_000_000
FLOOR = 1_000_000
END = NOW + 86_400

# What the stand-in changes in the purchase it reports.
HONEST, BUYER, TOKEN, RECIPIENT, QUANTITY, COMMERCIAL, PAID, WITH_TEZ = range(8)


@sp.module
def fake():
    import htypes

    class Collection(sp.Contract):
        """Answers the edition view, and reports every purchase to the seller it names, changed as told."""

        def __init__(self):
            self.data.tamper = sp.nat(0)
            self.data.stranger = sp.cast(sp.address("tz1burnburnburnburnburnburnburjAYjjX"), sp.address)

        @sp.entrypoint
        def set_tamper(self, tamper):
            self.data.tamper = tamper

        @sp.onchain_view
        def edition(self, token_id):
            sp.cast(token_id, sp.nat)
            return sp.Some(
                sp.cast(
                    sp.record(cap=sp.Some(5), minted=5, sold=0, closed=False, mint_end=None,
                              floor=sp.mutez(1000000), retired=False, history_count=0,
                              commercial_floor=None, commercial=False),
                    htypes.edition,
                )
            )

        @sp.entrypoint
        def buy(self, seller, token_id, quantity, recipient, commercial):
            purchase = sp.record(buyer=sp.sender, token_id=token_id, quantity=quantity,
                                 recipient=recipient, commercial=commercial, paid=sp.amount)
            sent = sp.mutez(0)
            if self.data.tamper == 1:
                purchase.buyer = self.data.stranger
            if self.data.tamper == 2:
                purchase.token_id = token_id + 1
            if self.data.tamper == 3:
                purchase.recipient = self.data.stranger
            if self.data.tamper == 4:
                purchase.quantity = 2
            if self.data.tamper == 5:
                purchase.commercial = True
            if self.data.tamper == 6:
                purchase.paid = sp.amount + sp.mutez(1)
            if self.data.tamper == 7:
                sent = sp.mutez(1)
            record = sp.contract(htypes.purchase, seller, entrypoint="record").unwrap_some()
            sp.transfer(purchase, sent, record)


@sp.add_test()
def test_record():
    sc = sp.test_scenario("offers_record")
    acc = accounts()
    coll = fake.Collection()
    sc += coll
    o = offers.Offers(
        acc.admin.address, acc.guardian.address, coll.address, acc.payout.address,
        on_chain(plain_metadata("Test offers", "Test offers contract")),
    )
    sc += o
    coll.set_tamper(0, _sender=acc.admin, _amount=sp.mutez(1))

    sc.h2("An offer to accept: every changed report is refused, and nothing changes")
    o.offer(token_id=0, expiry=at(END), _sender=acc.alice, _amount=sp.mutez(FLOOR), _now=at(NOW))
    for tamper, error in ((BUYER, "NOT_OURS"), (TOKEN, "NOT_OURS"), (RECIPIENT, "NOT_OURS"),
                          (QUANTITY, "NOT_OURS"), (COMMERCIAL, "NOT_OURS"), (PAID, "NOT_OURS"),
                          (WITH_TEZ, "NO_TEZ")):
        coll.set_tamper(tamper, _sender=acc.admin)
        o.accept_held(0, _sender=acc.admin, _now=at(NOW), _valid=False, _exception=error)
        sc.verify(o.data.offers.contains(0))
        sc.verify(o.data.accepting.is_none())
        sc.verify(o.balance == sp.mutez(FLOOR))

    sc.h2("The honest report goes through, and nothing is left being accepted")
    coll.set_tamper(HONEST, _sender=acc.admin)
    o.accept_held(0, _sender=acc.admin, _now=at(NOW))
    sc.verify(~o.data.offers.contains(0))
    sc.verify(o.data.accepting.is_none())
    sc.verify(o.balance == sp.mutez(0))

    sc.h2("A purchase naming this contract outside `accept_held` is refused")
    o.offer(token_id=0, expiry=at(END), _sender=acc.alice, _amount=sp.mutez(FLOOR), _now=at(NOW))
    coll.buy(seller=o.address, token_id=0, quantity=1, recipient=acc.alice.address, commercial=False,
             _sender=acc.alice, _amount=sp.mutez(FLOOR), _now=at(NOW), _valid=False, _exception="NOT_OURS")
    sc.verify(o.data.offers.contains(1))
