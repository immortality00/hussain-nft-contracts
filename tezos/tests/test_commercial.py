"""Commercial rights on the collection: offered only by a 1/1 registered with a
commercial floor, set with the copy in one purchase or later by a minter only
for the copy's holder, for at least that floor (sent on to the payout wallet),
set once, never cleared, and following the token to every new owner."""

import smartpy as sp

from tests.setup import (
    DELAY, T0, WALLETS, at, balance, buy, deploy, give, held, ipfs, list_for_sale, payments,
    register, some,
)

NOW = T0 + DELAY
FLOOR = 1_000_000
RIGHTS_FLOOR = 4_000_000


def add_rights(env, token_id, holder, paid=RIGHTS_FLOOR, sender=None, **kwargs):
    env.collection.add_commercial_rights(
        sp.record(token_id=token_id, holder=holder.address),
        _sender=sender or env.acc.minter, _amount=sp.mutez(paid), _now=at(NOW), **kwargs,
    )


def marked(env, token_id):
    return env.collection.onchain_views.has_commercial_rights(token_id)


@sp.add_test()
def test_register_commercial_floor():
    sc = sp.test_scenario("commercial_register")
    env = deploy(sc)
    c = env.collection

    def try_register(cap, rights_floor, mint_end=None, **kwargs):
        c.register(metadata_uri=ipfs(99), cap=some(cap), floor=sp.mutez(1),
                   mint_end=some(None if mint_end is None else at(mint_end)),
                   commercial_floor=sp.Some(sp.mutez(rights_floor)),
                   _sender=env.acc.admin, _now=at(NOW), **kwargs)

    sc.h2("Only a 1/1 offers commercial rights, never for nothing")
    try_register(5, RIGHTS_FLOOR, _valid=False, _exception="NOT_SINGLE")
    try_register(None, RIGHTS_FLOOR, mint_end=NOW + 10, _valid=False, _exception="NOT_SINGLE")
    try_register(1, 0, _valid=False, _exception="FLOOR_ZERO")
    try_register(1, RIGHTS_FLOOR, mint_end=NOW + 10)
    sc.verify(c.data.editions[0].commercial_floor == sp.Some(sp.mutez(RIGHTS_FLOOR)))
    sc.verify(~c.data.editions[0].commercial)
    sc.verify(c.data.editions[0].cap == sp.Some(1))

    sc.h2("Without a commercial floor, they are never offered")
    env.next_id = 1  # token 0 was registered above, outside the helper
    plain = register(env, cap=1)
    sc.verify(c.data.editions[plain].commercial_floor == None)


@sp.add_test()
def test_commercial_rights():
    sc = sp.test_scenario("commercial_collection")
    env = deploy(sc)
    c, buyer, alice, bob = env.collection, env.acc.buyer, env.acc.alice, env.acc.bob
    art = register(env, cap=1, floor=FLOOR, commercial_floor=RIGHTS_FLOOR)
    plain = register(env, cap=1)
    edition = register(env, cap=5)

    sc.h2("Never before the copy is sold, and never for anyone but its holder")
    add_rights(env, art, buyer, _valid=False, _exception="NOT_HOLDER")
    give(env, art, 1, buyer, price=FLOOR)
    add_rights(env, art, alice, _valid=False, _exception="NOT_HOLDER")

    sc.h2("Only a minter adds the mark, paying at least the commercial floor")
    add_rights(env, art, buyer, sender=env.acc.admin, _valid=False, _exception="NOT_MINTER")
    add_rights(env, art, buyer, sender=buyer, _valid=False, _exception="NOT_MINTER")
    add_rights(env, art, buyer, paid=RIGHTS_FLOOR - 1, _valid=False,
               _exception="BELOW_COMMERCIAL_FLOOR")
    add_rights(env, art, buyer, paid=0, _valid=False, _exception="BELOW_COMMERCIAL_FLOOR")
    add_rights(env, 99, buyer, _valid=False, _exception="UNKNOWN_TOKEN")
    sc.verify(~marked(env, art))
    add_rights(env, art, buyer)
    sc.verify(c.data.editions[art].commercial)
    sc.verify(marked(env, art))
    sc.verify(c.balance == sp.mutez(0))
    sc.verify(env.payout.balance == sp.mutez(0))

    sc.h2("Set once: never again, and nothing clears it")
    add_rights(env, art, buyer, _valid=False, _exception="HAS_COMMERCIAL_RIGHTS")

    sc.h2("An artwork registered without a commercial floor never has them")
    give(env, plain, 1, buyer)
    add_rights(env, plain, buyer, _valid=False, _exception="NO_COMMERCIAL_RIGHTS")
    give(env, edition, 2, buyer)
    add_rights(env, edition, buyer, _valid=False, _exception="NO_COMMERCIAL_RIGHTS")

    sc.h2("The mark belongs to the token: it follows the copy, and burning keeps it")
    c.transfer([sp.record(from_=buyer.address, txs=[
        sp.record(to_=bob.address, token_id=art, amount=1)])], _sender=buyer, _now=at(NOW))
    sc.verify(balance(c, bob, art) == 1)
    sc.verify(balance(c, buyer, art) == 0)
    sc.verify(marked(env, art))
    c.burn([sp.record(from_=bob.address, token_id=art, amount=1)], _sender=bob, _now=at(NOW))
    sc.verify(c.data.editions[art].commercial)
    sc.verify(~marked(env, plain))
    sc.verify(~marked(env, 99))


@sp.add_test()
def test_rollback():
    sc = sp.test_scenario("commercial_rollback")
    env = deploy(sc)
    c, buyer = env.collection, env.acc.buyer
    art = register(env, cap=1, floor=FLOOR, commercial_floor=RIGHTS_FLOOR)
    list_for_sale(env, art, price=FLOOR)

    sc.h2("A purchase with the rights the sale contract refuses undoes the hand-over and the mark")
    buy(env, art, 1, FLOOR + RIGHTS_FLOOR, commercial=True, _valid=False,
        _exception="NO_COMMERCIAL_PRICE")
    sc.verify(held(c, art) == 1)
    sc.verify(balance(c, buyer, art) == 0)
    sc.verify(~c.data.editions[art].commercial)
    sc.verify(c.data.editions[art].sold == 0)
    env.sale.set_commercial_price(token_id=art, price=sp.mutez(RIGHTS_FLOOR),
                                  _sender=env.acc.admin, _now=at(NOW))
    buy(env, art, 1, FLOOR + RIGHTS_FLOOR, commercial=True)
    sc.verify(c.data.editions[art].commercial)
    sc.verify(balance(c, buyer, art) == 1)


# The copy (its floor), the rights (their floor), then the plain 1/1 and the
# edition's two copies (one mutez each): all reached the payout wallet. In the
# rollback scenario, only the purchase that went through is counted: the copy
# and its rights in one payment.
payout = WALLETS["payout"]
for scenario, amounts in [("commercial_collection", [FLOOR, RIGHTS_FLOOR, 1, 2]),
                          ("commercial_rollback", [FLOOR + RIGHTS_FLOOR])]:
    expected = [(amount, payout) for amount in amounts]
    assert payments(scenario) == expected, (scenario, payments(scenario))
print("payments ok")
