"""The offers contract: an offer for one copy, held there until it ends.

Accepted by the admin from the collection's held copies, or by a holder
from their own; withdrawn by its maker, declined by the admin, or returned
to its maker once expired. Where every tez goes, that nothing stays behind,
and who can do what. OpenTezos flaws covered here: rights follow the direct
caller, never the source (a contract the admin is tricked into calling can't
act for the admin); tez can't be trapped (only wallets make offers, so a
refund can't be refused, and withdrawing works while paused); a purchase
naming this contract goes through only when it is the one `accept_held` is
making; the royalty split can't overflow or underflow.
"""

import smartpy as sp

from tests.setup import (
    DAY, DELAY, T0, WALLETS, add_offers, at, balance, buy, deploy, give, held, payments, register,
)

NOW = T0 + DELAY
FLOOR = 1_000_000
END = NOW + 7 * DAY
LONGEST = 31 * DAY


@sp.module
def helpers():
    offer_request: type = sp.record(token_id=sp.nat, expiry=sp.timestamp)

    class Maker(sp.Contract):
        """A contract making an offer with the tez it is sent."""

        def __init__(self, offers):
            self.data.offers = sp.cast(offers, sp.address)

        @sp.entrypoint
        def go(self, token_id, expiry):
            sp.cast(token_id, sp.nat)
            sp.cast(expiry, sp.timestamp)
            target = sp.contract(offer_request, self.data.offers, entrypoint="offer").unwrap_some()
            sp.transfer(sp.record(token_id=token_id, expiry=expiry), sp.amount, target)

    class Proxy(sp.Contract):
        """Calls the offers contract's admin entry points as itself."""

        def __init__(self, offers):
            self.data.offers = sp.cast(offers, sp.address)

        @sp.entrypoint
        def decline(self, offer_id):
            sp.cast(offer_id, sp.nat)
            target = sp.contract(sp.list[sp.nat], self.data.offers, entrypoint="decline")
            sp.transfer([offer_id], sp.mutez(0), target.unwrap_some())

        @sp.entrypoint
        def accept_held(self, offer_id):
            sp.cast(offer_id, sp.nat)
            target = sp.contract(sp.nat, self.data.offers, entrypoint="accept_held")
            sp.transfer(offer_id, sp.mutez(0), target.unwrap_some())


def offer(env, token_id, amount, maker=None, expiry=END, now=NOW, **kwargs):
    env.offers.offer(token_id=token_id, expiry=at(expiry), _sender=maker or env.acc.alice,
                     _amount=sp.mutez(amount), _now=at(now), **kwargs)


def operator(env, holder, token_id, add=True):
    op = sp.record(owner=holder.address, operator=env.offers.address, token_id=token_id)
    action = sp.variant.add_operator(op) if add else sp.variant.remove_operator(op)
    env.collection.update_operators([action], _sender=holder, _now=at(NOW))


def gone(env, offer_id):
    return ~env.offers.data.offers.contains(offer_id)


@sp.add_test()
def test_make():
    sc = sp.test_scenario("offers_make")
    env = deploy(sc)
    o = add_offers(sc, env)
    acc = env.acc
    one = register(env, cap=1, floor=FLOOR)
    limited = register(env, cap=5, floor=FLOOR)

    sc.h2("At least the floor, for at most 31 days, on an artwork that exists")
    offer(env, one, FLOOR - 1, _valid=False, _exception="BELOW_FLOOR")
    offer(env, one, FLOOR, expiry=NOW, _valid=False, _exception="BAD_EXPIRY")
    offer(env, one, FLOOR, expiry=NOW + LONGEST + 1, _valid=False, _exception="BAD_EXPIRY")
    offer(env, 99, FLOOR, _valid=False, _exception="UNKNOWN_TOKEN")
    offer(env, one, 2 * FLOOR)
    offer(env, limited, FLOOR, maker=acc.bob, expiry=NOW + LONGEST)
    sc.verify(o.data.offers[0].maker == acc.alice.address)
    sc.verify(o.data.offers[0].amount == sp.mutez(2 * FLOOR))
    sc.verify(o.data.offers[0].token_id == one)
    sc.verify(o.data.offers[1].expiry == at(NOW + LONGEST))
    sc.verify(o.data.next_offer_id == 2)
    sc.verify(o.balance == sp.mutez(3 * FLOOR))

    sc.h2("Only a wallet: a contract might refuse its tez coming back")
    maker = helpers.Maker(o.address)
    sc += maker
    maker.go(token_id=one, expiry=at(END), _sender=acc.alice, _amount=sp.mutez(FLOOR), _now=at(NOW),
             _valid=False, _exception="NOT_A_WALLET")

    sc.h2("A retired artwork takes none; a sold-out or closed one does (for its holders)")
    mistake = register(env, cap=1, floor=FLOOR)
    env.collection.retire(mistake, _sender=acc.admin, _now=at(NOW))
    offer(env, mistake, FLOOR, _valid=False, _exception="RETIRED")
    give(env, one, 1, acc.bob, price=FLOOR)
    offer(env, one, FLOOR)
    give(env, limited, 1, acc.bob, price=FLOOR)
    env.collection.close(limited, _sender=acc.admin, _now=at(NOW))
    offer(env, limited, FLOOR)

    sc.h2("Either wallet pauses new offers; only the admin resumes them")
    o.set_paused(True, _sender=acc.stranger, _now=at(NOW), _valid=False,
                 _exception="NOT_ADMIN_OR_GUARDIAN")
    o.set_paused(True, _sender=acc.guardian, _now=at(NOW))
    offer(env, one, FLOOR, _valid=False, _exception="SALES_PAUSED")
    o.set_paused(False, _sender=acc.guardian, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    o.set_paused(False, _sender=acc.admin, _now=at(NOW))
    offer(env, one, FLOOR)
    sc.verify(o.balance == sp.mutez(6 * FLOOR))


@sp.add_test()
def test_accept_held():
    sc = sp.test_scenario("offers_accept_held")
    env = deploy(sc)
    o = add_offers(sc, env, vote=False)
    acc, c = env.acc, env.collection
    one = register(env, cap=1, floor=FLOOR)
    offer(env, one, 3 * FLOOR)

    sc.h2("Only the admin, and only once the contract is one of the collection's sellers")
    o.accept_held(0, _sender=acc.guardian, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    o.accept_held(0, _sender=acc.stranger, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    proxy = helpers.Proxy(o.address)
    sc += proxy
    proxy.accept_held(0, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    o.accept_held(0, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="NOT_SELLER")
    for wallet in (acc.admin, acc.guardian):
        c.propose_minter(o.address, _sender=wallet, _now=at(T0))
    o.accept_held(0, _sender=acc.admin, _amount=sp.mutez(1), _now=at(NOW), _valid=False,
                  _exception="NO_TEZ")

    sc.h2("The held copy goes to the maker; the whole offer to the payout wallet")
    o.accept_held(0, _sender=acc.admin, _now=at(NOW))
    sc.verify(balance(c, acc.alice, one) == 1)
    sc.verify(held(c, one) == 0)
    sc.verify(c.data.editions[one].sold == 1)
    sc.verify(gone(env, 0))
    sc.verify(o.data.accepting == None)
    sc.verify(o.balance == sp.mutez(0))
    sc.verify(c.balance == sp.mutez(0))
    sc.verify(env.payout.balance == sp.mutez(0))
    o.accept_held(0, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="NO_OFFER")

    sc.h2("Nothing held, nothing to accept: the offer stays for a holder")
    offer(env, one, 2 * FLOOR, maker=acc.bob)
    o.accept_held(1, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="EDITION_FULL")
    sc.verify(o.data.offers[1].amount == sp.mutez(2 * FLOOR))

    sc.h2("An open edition hands over its held copy, then creates more")
    open_ed = register(env, cap=None, mint_end=NOW + 3 * DAY, floor=FLOOR)
    offer(env, open_ed, FLOOR)
    offer(env, open_ed, FLOOR, maker=acc.bob)
    o.accept_held(2, _sender=acc.admin, _now=at(NOW))
    o.accept_held(3, _sender=acc.admin, _now=at(NOW))
    sc.verify(balance(c, acc.alice, open_ed) == 1)
    sc.verify(balance(c, acc.bob, open_ed) == 1)
    sc.verify(c.data.supply[open_ed] == 2)
    offer(env, open_ed, FLOOR)
    o.accept_held(4, _sender=acc.admin, _now=at(NOW + 3 * DAY), _valid=False,
                  _exception="MINTING_ENDED")

    sc.h2("Not once it has expired, nor a closed edition, nor while paused")
    limited = register(env, cap=3, floor=FLOOR)
    offer(env, limited, FLOOR, expiry=NOW + DAY)
    o.accept_held(5, _sender=acc.admin, _now=at(NOW + DAY), _valid=False, _exception="OFFER_EXPIRED")
    offer(env, limited, FLOOR)
    o.set_paused(True, _sender=acc.guardian, _now=at(NOW))
    o.accept_held(6, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="SALES_PAUSED")
    o.set_paused(False, _sender=acc.admin, _now=at(NOW))
    c.close(limited, _sender=acc.admin, _now=at(NOW))
    o.accept_held(6, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="CLOSED")
    sc.verify(o.balance == sp.mutez(5 * FLOOR))


@sp.add_test()
def test_record_guard():
    sc = sp.test_scenario("offers_record_guard")
    env = deploy(sc)
    o = add_offers(sc, env)
    acc = env.acc
    art = register(env, cap=5, floor=FLOOR)

    sc.h2("A purchase naming the offers contract goes through only when it makes it")
    buy(env, art, 1, FLOOR, buyer=acc.stranger, seller=o, _valid=False, _exception="NOT_OURS")
    offer(env, art, FLOOR)
    buy(env, art, 1, FLOOR, buyer=acc.stranger, seller=o, _valid=False, _exception="NOT_OURS")
    o.record(sp.record(buyer=o.address, token_id=art, quantity=1, recipient=acc.alice.address,
                       commercial=False, paid=sp.mutez(FLOOR)),
             _sender=acc.stranger, _now=at(NOW), _valid=False, _exception="NOT_COLLECTION")
    sc.verify(env.collection.data.editions[art].sold == 0)
    sc.verify(o.data.accepting == None)


@sp.add_test()
def test_accept_holder():
    sc = sp.test_scenario("offers_accept_holder")
    env = deploy(sc)
    o = add_offers(sc, env)
    acc, c = env.acc, env.collection
    art = register(env, cap=3, floor=FLOOR)
    give(env, art, 2, acc.bob, price=FLOOR)
    offer(env, art, 10 * FLOOR)

    sc.h2("The royalty is recorded once by the admin, at most 25%")
    o.accept(0, _sender=acc.bob, _now=at(NOW), _valid=False, _exception="NO_ROYALTY")
    o.set_royalty(token_id=art, royalty=1000, _sender=acc.stranger, _now=at(NOW),
                  _valid=False, _exception="NOT_ADMIN")
    o.set_royalty(token_id=art, royalty=2501, _sender=acc.admin, _now=at(NOW),
                  _valid=False, _exception="BAD_ROYALTY")
    o.set_royalty(token_id=99, royalty=1000, _sender=acc.admin, _now=at(NOW),
                  _valid=False, _exception="UNKNOWN_TOKEN")
    o.set_royalty(token_id=art, royalty=1000, _sender=acc.admin, _now=at(NOW))
    o.set_royalty(token_id=art, royalty=0, _sender=acc.admin, _now=at(NOW),
                  _valid=False, _exception="ROYALTY_SET")
    sc.verify(o.data.royalties[art] == 1000)

    sc.h2("Only a holder who made the contract its operator, never the maker")
    o.accept(0, _sender=acc.bob, _now=at(NOW), _valid=False, _exception="FA2_NOT_OPERATOR")
    operator(env, acc.bob, art)
    o.accept(0, _sender=acc.stranger, _now=at(NOW), _valid=False, _exception="FA2_NOT_OPERATOR")
    operator(env, acc.stranger, art)
    o.accept(0, _sender=acc.stranger, _now=at(NOW), _valid=False,
             _exception="FA2_INSUFFICIENT_BALANCE")
    o.accept(0, _sender=acc.alice, _now=at(NOW), _valid=False, _exception="OWN_OFFER")
    o.accept(0, _sender=acc.bob, _amount=sp.mutez(1), _now=at(NOW), _valid=False,
             _exception="NO_TEZ")

    sc.h2("The copy goes to the maker; the royalty to the payout wallet, the rest to the holder")
    o.accept(0, _sender=acc.bob, _now=at(NOW))
    operator(env, acc.bob, art, add=False)
    sc.verify(balance(c, acc.alice, art) == 1)
    sc.verify(balance(c, acc.bob, art) == 1)
    sc.verify(gone(env, 0))
    sc.verify(o.balance == sp.mutez(0))
    sc.verify(env.payout.balance == sp.mutez(0))
    sc.verify(c.data.editions[art].sold == 2)

    sc.h2("Not once expired, nor while paused")
    operator(env, acc.bob, art)
    offer(env, art, FLOOR, expiry=NOW + DAY)
    o.accept(1, _sender=acc.bob, _now=at(NOW + DAY), _valid=False, _exception="OFFER_EXPIRED")
    offer(env, art, FLOOR)
    o.set_paused(True, _sender=acc.guardian, _now=at(NOW))
    o.accept(2, _sender=acc.bob, _now=at(NOW), _valid=False, _exception="SALES_PAUSED")
    o.set_paused(False, _sender=acc.admin, _now=at(NOW))
    operator(env, acc.bob, art, add=False)

    sc.h2("A royalty of zero: the whole offer to the holder")
    free = register(env, cap=2, floor=FLOOR)
    o.set_royalty(token_id=free, royalty=0, _sender=acc.admin, _now=at(NOW))
    give(env, free, 1, acc.bob, price=FLOOR)
    offer(env, free, 4 * FLOOR)
    operator(env, acc.bob, free)
    o.accept(3, _sender=acc.bob, _now=at(NOW))
    sc.verify(balance(c, acc.alice, free) == 1)

    sc.h2("The commercial rights mark goes with a 1/1's copy")
    single = register(env, cap=1, floor=FLOOR, commercial_floor=FLOOR)
    o.set_royalty(token_id=single, royalty=2500, _sender=acc.admin, _now=at(NOW))
    give(env, single, 1, acc.bob, price=FLOOR)
    c.add_commercial_rights(sp.record(token_id=single, holder=acc.bob.address),
                            _sender=acc.minter, _amount=sp.mutez(FLOOR), _now=at(NOW))
    offer(env, single, 8 * FLOOR)
    operator(env, acc.bob, single)
    o.accept(4, _sender=acc.bob, _now=at(NOW))
    sc.verify(balance(c, acc.alice, single) == 1)
    sc.verify(c.data.editions[single].commercial)
    sc.verify(o.balance == sp.mutez(2 * FLOOR))


@sp.add_test()
def test_end():
    sc = sp.test_scenario("offers_end")
    env = deploy(sc)
    o = add_offers(sc, env)
    acc = env.acc
    art = register(env, cap=1, floor=FLOOR)
    offer(env, art, 2 * FLOOR, expiry=NOW + DAY)
    offer(env, art, 3 * FLOOR, maker=acc.bob)
    offer(env, art, FLOOR)
    offer(env, art, FLOOR, maker=acc.bob)

    sc.h2("Withdrawn by its maker only, at any time")
    o.withdraw(0, _sender=acc.bob, _now=at(NOW), _valid=False, _exception="NOT_MAKER")
    o.withdraw(0, _sender=acc.alice, _amount=sp.mutez(1), _now=at(NOW), _valid=False,
               _exception="NO_TEZ")
    o.withdraw(0, _sender=acc.alice, _now=at(NOW))
    o.withdraw(0, _sender=acc.alice, _now=at(NOW), _valid=False, _exception="NO_OFFER")

    sc.h2("While paused too: withdrawing and declining always return the tez")
    o.set_paused(True, _sender=acc.guardian, _now=at(NOW))
    o.withdraw(1, _sender=acc.bob, _now=at(NOW))
    o.decline([2], _sender=acc.guardian, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    proxy = helpers.Proxy(o.address)
    sc += proxy
    proxy.decline(2, _sender=acc.admin, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    o.decline([2], _sender=acc.admin, _now=at(NOW))
    o.set_paused(False, _sender=acc.admin, _now=at(NOW))

    sc.h2("Once expired, anyone returns it to its maker")
    o.return_expired([3], _sender=acc.stranger, _now=at(END - 1), _valid=False,
                     _exception="NOT_EXPIRED")
    o.return_expired([3], _sender=acc.stranger, _amount=sp.mutez(1), _now=at(END), _valid=False,
                     _exception="NO_TEZ")
    o.return_expired([3], _sender=acc.stranger, _now=at(END))
    o.return_expired([99], _sender=acc.stranger, _now=at(END), _valid=False, _exception="NO_OFFER")

    sc.h2("A list ends all of its offers or none of them")
    offer(env, art, FLOOR)
    offer(env, art, 2 * FLOOR, maker=acc.bob)
    o.decline([4, 99], _sender=acc.admin, _now=at(NOW), _valid=False, _exception="NO_OFFER")
    sc.verify(o.balance == sp.mutez(3 * FLOOR))
    o.decline([4, 5], _sender=acc.admin, _now=at(NOW))
    sc.verify(o.balance == sp.mutez(0))
    sc.verify(o.data.next_offer_id == 6)


payout_wallet, alice, bob = WALLETS["payout"], WALLETS["alice"], WALLETS["bob"]
F = FLOOR

expected = [(3 * F, payout_wallet), (F, payout_wallet), (F, payout_wallet)]
assert payments("offers_accept_held") == expected, payments("offers_accept_held")

# The holder's share is a direct payment; the royalty goes through the payout
# contract, so it reaches the payout wallet one step later.
expected = [
    (2 * F, payout_wallet),                       # bob buys two copies from the sale
    (9 * F, bob), (F, payout_wallet),             # alice's 10 accepted by bob: 10% royalty
    (F, payout_wallet), (4 * F, bob),             # a royalty of zero: the sale, then all 4 to bob
    (F, payout_wallet), (F, payout_wallet),       # the 1/1 and its commercial rights
    (6 * F, bob), (2 * F, payout_wallet),         # alice's 8 accepted by bob: 25% royalty
]
assert payments("offers_accept_holder") == expected, payments("offers_accept_holder")

expected = [(2 * F, alice), (3 * F, bob), (F, alice), (F, bob), (F, alice), (2 * F, bob)]
assert payments("offers_end") == expected, payments("offers_end")
print("payments ok")
