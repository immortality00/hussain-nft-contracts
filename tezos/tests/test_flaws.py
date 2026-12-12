"""OpenTezos flaw 1: rights follow the direct caller (sender), never the source.

If the admin is tricked into calling a malicious contract, that contract
must not be able to act as the admin (or the guardian) on any contract. If
a copy's holder is tricked into it, the contract can't buy the commercial
rights in the holder's place. And the limit per wallet counts the direct
caller: a purchase made through a contract counts against that contract,
never the wallet that signed (a known limit: a buyer can't be told apart
from the contracts it calls through).
"""

import smartpy as sp

from tests.setup import DELAY, T0, at, balance, bought, deploy, list_for_sale, register


@sp.module
def attacker():
    class Proxy(sp.Contract):
        """Forwards a call to an admin entry point, as itself."""

        def __init__(self, collection, sale):
            self.data.collection = sp.cast(collection, sp.address)
            self.data.sale = sp.cast(sale, sp.address)

        @sp.entrypoint
        def take_collection(self):
            target = sp.contract(sp.address, self.data.collection, entrypoint="propose_admin")
            sp.transfer(sp.self_address, sp.mutez(0), target.unwrap_some())

        @sp.entrypoint
        def add_self_as_minter(self):
            target = sp.contract(sp.address, self.data.collection, entrypoint="propose_minter")
            sp.transfer(sp.self_address, sp.mutez(0), target.unwrap_some())

        @sp.entrypoint
        def pause_sales(self):
            target = sp.contract(sp.bool, self.data.sale, entrypoint="set_paused")
            sp.transfer(True, sp.mutez(0), target.unwrap_some())

        @sp.entrypoint
        def buy_for(self, token_id):
            """Buys one copy, as itself, for whoever calls it."""
            sp.cast(token_id, sp.nat)
            target = sp.contract(
                sp.record(token_id=sp.nat, quantity=sp.nat, recipient=sp.address, commercial=sp.bool),
                self.data.sale, entrypoint="buy",
            )
            sp.transfer(
                sp.record(token_id=token_id, quantity=1, recipient=sp.sender, commercial=False),
                sp.amount, target.unwrap_some(),
            )

        @sp.entrypoint
        def buy_rights_for(self, token_id):
            sp.cast(token_id, sp.nat)
            target = sp.contract(sp.nat, self.data.sale, entrypoint="buy_commercial_rights")
            sp.transfer(token_id, sp.amount, target.unwrap_some())


@sp.add_test()
def test_sender_not_source():
    sc = sp.test_scenario("flaw_sender", [attacker])
    env = deploy(sc)
    proxy = attacker.Proxy(env.collection.address, env.sale.address)
    sc += proxy
    now = at(T0 + DELAY)

    for call in (proxy.take_collection, proxy.add_self_as_minter, proxy.pause_sales):
        call(_sender=env.acc.admin, _now=now, _valid=False, _exception="NOT_ADMIN_OR_GUARDIAN")
    sc.verify(env.collection.data.admin_votes.by_admin == None)
    sc.verify(~env.collection.data.minter_votes.contains(proxy.address))
    sc.verify(~env.sale.data.paused)

    sc.h2("The holder, tricked into calling it: the rights are never added for the proxy")
    art = register(env, cap=1, commercial_floor=2)
    list_for_sale(env, art, price=1)
    buyer = env.acc.buyer
    env.sale.buy(token_id=art, quantity=1, recipient=buyer.address, commercial=False,
                 _sender=buyer, _amount=sp.mutez(1), _now=now)
    env.sale.set_commercial_price(token_id=art, price=sp.mutez(2), _sender=env.acc.admin, _now=now)
    proxy.buy_rights_for(art, _sender=buyer, _amount=sp.mutez(2), _now=now,
                         _valid=False, _exception="NOT_HOLDER")
    sc.verify(~env.collection.data.editions[art].commercial)

    sc.h2("A purchase through a contract counts the contract, not the wallet that signed")
    edition = register(env, cap=10)
    list_for_sale(env, edition, price=1, max_per_wallet=1)
    env.sale.buy(token_id=edition, quantity=1, recipient=buyer.address, commercial=False,
                 _sender=buyer, _amount=sp.mutez(1), _now=now)
    env.sale.buy(token_id=edition, quantity=1, recipient=buyer.address, commercial=False,
                 _sender=buyer, _amount=sp.mutez(1), _now=now, _valid=False,
                 _exception="WALLET_LIMIT")
    proxy.buy_for(edition, _sender=buyer, _amount=sp.mutez(1), _now=now)
    sc.verify(bought(env, buyer, edition) == 1)
    sc.verify(env.sale.data.bought[sp.record(token_id=edition, buyer=proxy.address)] == 1)
    sc.verify(balance(env.collection, buyer, edition) == 2)
    proxy.buy_for(edition, _sender=env.acc.alice, _amount=sp.mutez(1), _now=now,
                  _valid=False, _exception="WALLET_LIMIT")
