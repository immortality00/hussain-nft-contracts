"""The payout contract passes royalties paid in tokens on to the payout wallet.

A marketplace pays a royalty in the sale's currency: objkt's auctions and many
of its offers are in oXTZ, an FA1.2 token. Either wallet sends what the
payout contract holds of any FA1.2 or FA2 token to the payout wallet, and
only there.
"""

import smartpy as sp

from contracts.payout import payout
from deploy.metadata import on_chain, plain_metadata
from tests.setup import DELAY, T0, at, balance, deploy, give, register

NOW = T0 + DELAY


@sp.module
def tokens():
    class Fa12(sp.Contract):
        """A minimal FA1.2 ledger: the sender moves its own balance."""

        def __init__(self):
            self.data.ledger = sp.cast(sp.big_map(), sp.big_map[sp.address, sp.nat])

        @sp.entrypoint
        def mint(self, to_, value):
            sp.cast(to_, sp.address)
            sp.cast(value, sp.nat)
            self.data.ledger[to_] = self.data.ledger.get(to_, default=0) + value

        @sp.entrypoint
        def transfer(self, params):
            sp.cast(params, sp.record(from_=sp.address, to_=sp.address, value=sp.nat).layout(
                ("from_ as from", ("to_ as to", "value"))))
            assert sp.sender == params.from_, "NotAllowed"
            self.data.ledger[params.from_] = sp.as_nat(
                self.data.ledger.get(params.from_, default=0) - params.value, error="NotEnoughBalance"
            )
            self.data.ledger[params.to_] = self.data.ledger.get(params.to_, default=0) + params.value


@sp.add_test()
def test_tokens():
    sc = sp.test_scenario("payout_tokens")
    env = deploy(sc)
    acc, c = env.acc, env.collection
    # A second payout contract, the royalty address of another collection: this
    # collection's own transfer refuses its own payout contract as a recipient.
    p = payout.Payout(
        acc.admin.address, acc.guardian.address, acc.payout.public_key_hash,
        on_chain(plain_metadata("Other payout", "Another collection's payout contract")),
    )
    sc += p
    oxtz = tokens.Fa12()
    sc += oxtz
    oxtz.mint(to_=p.address, value=500, _now=at(NOW))
    wallet = acc.payout.address

    sc.h2("FA1.2: either wallet forwards to the payout wallet, nobody else can")
    p.forward_fa12(token=oxtz.address, amount=200, _sender=acc.stranger, _now=at(NOW),
                   _valid=False, _exception="NOT_ADMIN_OR_GUARDIAN")
    p.forward_fa12(token=oxtz.address, amount=200, _sender=acc.admin, _amount=sp.mutez(1),
                   _now=at(NOW), _valid=False, _exception="NO_TEZ")
    p.forward_fa12(token=oxtz.address, amount=200, _sender=acc.guardian, _now=at(NOW))
    p.forward_fa12(token=oxtz.address, amount=300, _sender=acc.admin, _now=at(NOW))
    sc.verify(oxtz.data.ledger[wallet] == 500)
    sc.verify(oxtz.data.ledger[p.address] == 0)
    p.forward_fa12(token=oxtz.address, amount=1, _sender=acc.admin, _now=at(NOW),
                   _valid=False, _exception="NotEnoughBalance")

    sc.h2("FA2: a copy sent to it goes on to the payout wallet")
    art = register(env, cap=3, floor=1)
    give(env, art, 2, acc.bob)
    c.transfer([sp.record(from_=acc.bob.address, txs=[
        sp.record(to_=p.address, token_id=art, amount=2)])], _sender=acc.bob, _now=at(NOW))
    p.forward_fa2(token=c.address, token_id=art, amount=2, _sender=acc.stranger, _now=at(NOW),
                  _valid=False, _exception="NOT_ADMIN_OR_GUARDIAN")
    p.forward_fa2(token=c.address, token_id=art, amount=2, _sender=acc.admin, _now=at(NOW))
    sc.verify(balance(c, acc.payout, art) == 2)
    sc.verify(c.data.ledger.get((p.address, art), default_value=sp.nat(0)) == 0)

    sc.h2("Only a contract with the right transfer entry point")
    p.forward_fa12(token=c.address, amount=1, _sender=acc.admin, _now=at(NOW),
                   _valid=False, _exception="NOT_FA12")
    p.forward_fa2(token=oxtz.address, token_id=0, amount=1, _sender=acc.admin, _now=at(NOW),
                  _valid=False, _exception="NOT_FA2")
    p.forward_fa2(token=env.sale.address, token_id=0, amount=1, _sender=acc.admin, _now=at(NOW),
                  _valid=False, _exception="NOT_FA2")
    sc.verify(p.balance == sp.mutez(0))
