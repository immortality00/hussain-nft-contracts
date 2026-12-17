"""Buying from the collection: copies held from registration and handed over,
an open edition creating more, the floor on every purchase whichever sale
contract is named, who can be named, and held copies nobody else can move."""

import smartpy as sp

from contracts.sale import sale
from contracts.types import htypes
from tests.setup import (
    DAY, DELAY, T0, WALLETS, at, balance, buy, deploy, held, list_for_sale, payments, register,
)

NOW = T0 + DELAY
PRICE = 1_000_000
MANY = 10**9


@sp.module
def lenient():
    import htypes

    purchase_request: type = sp.record(
        seller=sp.address, token_id=sp.nat, quantity=sp.nat, recipient=sp.address, commercial=sp.bool
    )

    class Twice(sp.Contract):
        """A contract that buys one copy twice in one execution, for whoever calls it."""

        def __init__(self, collection):
            self.data.collection = sp.cast(collection, sp.address)

        @sp.entrypoint
        def go(self, seller, token_id, each):
            sp.cast(seller, sp.address)
            sp.cast(token_id, sp.nat)
            sp.cast(each, sp.mutez)
            buy = sp.contract(purchase_request, self.data.collection, entrypoint="buy").unwrap_some()
            request = sp.record(seller=seller, token_id=token_id, quantity=1, recipient=sp.sender,
                                commercial=False)
            sp.transfer(request, each, buy)
            sp.transfer(request, each, buy)

    class AnySeller(sp.Contract):
        """A sale contract that accepts every purchase: what is left is what the
        collection enforces itself."""

        def __init__(self):
            self.data.recorded = sp.nat(0)

        @sp.entrypoint
        def record(self, purchase):
            sp.cast(purchase, htypes.purchase)
            self.data.recorded += purchase.quantity


def approve(env, seller):
    for wallet in (env.acc.admin, env.acc.guardian):
        env.collection.propose_minter(seller.address, _sender=wallet, _now=at(T0))


@sp.add_test()
def test_held_copies():
    sc = sp.test_scenario("buy_held")
    env = deploy(sc)
    c, buyer = env.collection, env.acc.buyer
    one = register(env, cap=1)
    limited = register(env, cap=25)

    sc.h2("Registration creates every copy, held by the collection")
    for token_id, copies in ((one, 1), (limited, 25)):
        sc.verify(held(c, token_id) == copies)
        sc.verify(c.data.supply[token_id] == copies)
        sc.verify(c.data.editions[token_id].minted == copies)
        sc.verify(c.data.editions[token_id].sold == 0)
    list_for_sale(env, one, price=PRICE)
    list_for_sale(env, limited, price=PRICE, max_per_wallet=MANY)

    sc.h2("A 1/1 sells once: its copy is handed over")
    buy(env, one, 1, PRICE)
    sc.verify(balance(c, buyer, one) == 1)
    sc.verify(held(c, one) == 0)
    sc.verify(c.data.editions[one].sold == 1)
    sc.verify(c.data.supply[one] == 1)
    buy(env, one, 1, PRICE, buyer=env.acc.alice, _valid=False, _exception="EDITION_FULL")

    sc.h2("A limited edition sells exactly its copies, never one more")
    buy(env, limited, 24, 24 * PRICE)
    buy(env, limited, 2, 2 * PRICE, _valid=False, _exception="EDITION_FULL")
    buy(env, limited, 1, PRICE)
    buy(env, limited, 1, PRICE, _valid=False, _exception="EDITION_FULL")
    sc.verify(c.data.editions[limited].sold == 25)
    sc.verify(c.data.editions[limited].minted == 25)
    sc.verify(c.data.supply[limited] == 25)
    sc.verify(balance(c, buyer, limited) == 25)
    sc.verify(held(c, limited) == 0)

    sc.h2("Burning a copy never reopens the edition")
    c.burn([sp.record(from_=buyer.address, token_id=limited, amount=3)], _sender=buyer, _now=at(NOW))
    sc.verify(c.data.supply[limited] == 22)
    sc.verify(c.data.editions[limited].minted == 25)
    buy(env, limited, 1, PRICE, _valid=False, _exception="EDITION_FULL")
    sc.verify(c.balance == sp.mutez(0))
    sc.verify(env.payout.balance == sp.mutez(0))


@sp.add_test()
def test_open_edition():
    sc = sp.test_scenario("buy_open_edition")
    env = deploy(sc)
    c, buyer, alice = env.collection, env.acc.buyer, env.acc.alice
    end = NOW + 7 * DAY
    art = register(env, cap=None, mint_end=end)
    sc.verify(held(c, art) == 1)
    sc.verify(c.data.supply[art] == 1)
    list_for_sale(env, art, price=PRICE, max_per_wallet=MANY)

    sc.h2("Its held copy goes to the first buyer; the rest are created for them")
    buy(env, art, 3, 3 * PRICE)
    sc.verify(balance(c, buyer, art) == 3)
    sc.verify(held(c, art) == 0)
    sc.verify(c.data.supply[art] == 3)
    sc.verify(c.data.editions[art].minted == 3)
    sc.verify(c.data.editions[art].sold == 3)
    buy(env, art, 1000, 1000 * PRICE, buyer=alice, now=end - 1)
    sc.verify(c.data.editions[art].minted == 1003)
    sc.verify(c.data.editions[art].sold == 1003)
    sc.verify(c.data.supply[art] == 1003)

    sc.h2("Nothing after its end")
    buy(env, art, 1, PRICE, now=end, _valid=False, _exception="MINTING_ENDED")
    buy(env, art, 1, PRICE, now=end + 1, _valid=False, _exception="MINTING_ENDED")

    sc.h2("A single held copy and created copies in one purchase")
    other = register(env, cap=None, mint_end=end)
    list_for_sale(env, other, price=PRICE, max_per_wallet=MANY)
    buy(env, other, 1, PRICE)
    sc.verify(balance(c, buyer, other) == 1)
    sc.verify(c.data.editions[other].minted == 1)
    buy(env, other, 2, 2 * PRICE)
    sc.verify(c.data.editions[other].minted == 3)
    sc.verify(balance(c, buyer, other) == 3)

    sc.h2("A limited edition with an end stops at whichever comes first")
    capped = register(env, cap=10, mint_end=end)
    list_for_sale(env, capped, price=PRICE, max_per_wallet=MANY)
    buy(env, capped, 3, 3 * PRICE, now=end - 1)
    buy(env, capped, 1, PRICE, now=end, _valid=False, _exception="MINTING_ENDED")
    sc.verify(held(c, capped) == 7)


FLOOR = 1_000_000
RIGHTS_FLOOR = 4_000_000


@sp.add_test()
def test_floor_on_every_purchase():
    sc = sp.test_scenario("buy_floor", [htypes, lenient])
    env = deploy(sc)
    c, buyer = env.collection, env.acc.buyer
    anyone = lenient.AnySeller()
    sc += anyone
    approve(env, anyone)
    art = register(env, cap=10, floor=FLOOR)

    sc.h2("Whatever the sale contract accepts, every copy is paid at least its floor")
    buy(env, art, 2, 2 * FLOOR - 1, seller=anyone, _valid=False, _exception="BELOW_FLOOR")
    buy(env, art, 2, 0, seller=anyone, _valid=False, _exception="BELOW_FLOOR")
    buy(env, art, 2, 2 * FLOOR, seller=anyone)
    buy(env, art, 1, 5 * FLOOR, seller=anyone)
    sc.verify(c.data.editions[art].sold == 3)
    sc.verify(anyone.data.recorded == 3)

    sc.h2("And the commercial rights at least theirs")
    single = register(env, cap=1, floor=FLOOR, commercial_floor=RIGHTS_FLOOR)
    buy(env, single, 1, FLOOR + RIGHTS_FLOOR - 1, seller=anyone, commercial=True,
        _valid=False, _exception="BELOW_FLOOR")
    buy(env, single, 1, FLOOR + RIGHTS_FLOOR, seller=anyone, commercial=True)
    sc.verify(c.data.editions[single].commercial)
    sc.verify(balance(c, buyer, single) == 1)
    sc.verify(c.balance == sp.mutez(0))
    sc.verify(env.payout.balance == sp.mutez(0))


@sp.add_test()
def test_who_can_sell():
    sc = sp.test_scenario("buy_sellers", [htypes, lenient])
    env = deploy(sc)
    c = env.collection
    art = register(env, cap=5)
    list_for_sale(env, art, price=PRICE)

    sc.h2("Only a sale contract both wallets voted in")
    buy(env, art, 1, PRICE, seller=env.acc.stranger, _valid=False, _exception="NOT_SELLER")
    pending = lenient.AnySeller()
    sc += pending
    c.propose_minter(pending.address, _sender=env.acc.admin, _now=at(T0))
    buy(env, art, 1, PRICE, seller=pending, _valid=False, _exception="NOT_SELLER")

    sc.h2("A minter with no record entry point can't be named")
    # A wallet minter has none either: a Shadownet node answers None to
    # CONTRACT %record on a wallet (checked 2026-12-15), so such a purchase
    # fails with NO_RECORD. SmartPy's simulator answers Some for any wallet, so
    # that case can't run here; the payout contract, voted in, stands for it.
    approve(env, env.payout)
    buy(env, art, 1, PRICE, seller=env.payout, _valid=False, _exception="NO_RECORD")

    sc.h2("A sale contract made for another collection refuses the report")
    elsewhere = sale.Sale(env.acc.admin.address, env.acc.guardian.address, env.payout.address,
                          sp.big_map())
    sc += elsewhere
    approve(env, elsewhere)
    buy(env, art, 1, PRICE, seller=elsewhere, _valid=False, _exception="NOT_COLLECTION")

    sc.h2("Nobody but the collection reports a purchase")
    report = sp.record(buyer=env.acc.buyer.address, token_id=art, quantity=1,
                       recipient=env.acc.buyer.address, commercial=False, paid=sp.mutez(PRICE))
    env.sale.record(report, _sender=env.acc.buyer, _now=at(NOW), _valid=False,
                    _exception="NOT_COLLECTION")
    env.sale.record(report, _sender=env.acc.admin, _now=at(NOW), _valid=False,
                    _exception="NOT_COLLECTION")

    sc.h2("Refused requests")
    buy(env, art, 0, 0, _valid=False, _exception="BAD_QUANTITY")
    buy(env, 99, 1, PRICE, _valid=False, _exception="UNKNOWN_TOKEN")

    sc.h2("A removed sale contract can no longer be named")
    buy(env, art, 1, PRICE)
    c.remove_minter(env.sale.address, _sender=env.acc.guardian, _now=at(NOW))
    buy(env, art, 1, PRICE, _valid=False, _exception="NOT_SELLER")
    sc.verify(c.data.editions[art].sold == 1)
    sc.verify(held(c, art) == 4)


@sp.add_test()
def test_recipient():
    sc = sp.test_scenario("buy_recipient", [htypes, lenient])
    env = deploy(sc)
    c = env.collection
    art = register(env, cap=5)
    open_ed = register(env, cap=None, mint_end=NOW + DAY)
    for token_id in (art, open_ed):
        list_for_sale(env, token_id, price=PRICE)

    sc.h2("Never to a contract that could never move it")
    # Nor to an address carrying an entrypoint (its packed form is longer than
    # 28 bytes): the same check as the FA2 transfer's. SmartPy's simulator
    # can't build such an address, so that case can't run here.
    for token_id in (art, open_ed):
        for address in (c.address, env.payout.address, env.sale.address):
            c.buy(seller=env.sale.address, token_id=token_id, quantity=1, recipient=address,
                  commercial=False, _sender=env.acc.buyer, _amount=sp.mutez(PRICE), _now=at(NOW),
                  _valid=False, _exception="BAD_RECIPIENT")
    sc.verify(held(c, art) == 5)
    sc.verify(c.data.editions[open_ed].sold == 0)

    sc.h2("Nor to any sale contract the collection accepts, the named one or another")
    other_sale = lenient.AnySeller()
    sc += other_sale
    for wallet in (env.acc.admin, env.acc.guardian):
        c.propose_minter(other_sale.address, _sender=wallet, _now=at(T0))
    for address in (other_sale.address, env.acc.minter.address):
        c.buy(seller=env.sale.address, token_id=art, quantity=1, recipient=address,
              commercial=False, _sender=env.acc.buyer, _amount=sp.mutez(PRICE), _now=at(NOW),
              _valid=False, _exception="BAD_RECIPIENT")

    sc.h2("A gift: someone else receives the copies, the buyer's choice")
    buy(env, art, 2, 2 * PRICE, recipient=env.acc.alice)
    sc.verify(balance(c, env.acc.alice, art) == 2)
    sc.verify(balance(c, env.acc.buyer, art) == 0)


@sp.add_test()
def test_held_copies_stay():
    sc = sp.test_scenario("buy_held_stay")
    env = deploy(sc)
    c, admin, stranger = env.collection, env.acc.admin, env.acc.stranger
    art = register(env, cap=10, commercial_floor=None)
    single = register(env, cap=1, commercial_floor=2)

    sc.h2("No wallet, the admin's included, can move, burn or approve held copies")
    for wallet in (admin, env.acc.guardian, stranger):
        c.transfer([sp.record(from_=c.address, txs=[
            sp.record(to_=wallet.address, token_id=art, amount=1)])],
            _sender=wallet, _now=at(NOW), _valid=False, _exception="FA2_NOT_OPERATOR")
        c.burn([sp.record(from_=c.address, token_id=art, amount=1)], _sender=wallet,
               _now=at(NOW), _valid=False, _exception="FA2_NOT_OWNER")
        op = sp.record(owner=c.address, operator=wallet.address, token_id=art)
        c.update_operators([sp.variant.add_operator(op)], _sender=wallet, _now=at(NOW),
                           _valid=False, _exception="FA2_NOT_OWNER")
    sc.verify(held(c, art) == 10)

    sc.h2("Nor can a minter give the collection's held 1/1 the commercial rights")
    c.add_commercial_rights(sp.record(token_id=single, holder=c.address), _sender=env.acc.minter,
                            _amount=sp.mutez(2), _now=at(NOW), _valid=False, _exception="NOT_HOLDER")
    sc.verify(~c.data.editions[single].commercial)


@sp.add_test()
def test_refusal_undoes_everything():
    sc = sp.test_scenario("buy_undone")
    env = deploy(sc)
    c, buyer = env.collection, env.acc.buyer
    art = register(env, cap=5)
    open_ed = register(env, cap=None, mint_end=NOW + DAY)

    sc.h2("A purchase the sale contract refuses hands over and creates nothing")
    buy(env, art, 1, PRICE, _valid=False, _exception="NO_SALE")
    buy(env, open_ed, 3, 3 * PRICE, _valid=False, _exception="NO_SALE")
    list_for_sale(env, art, price=PRICE)
    list_for_sale(env, open_ed, price=PRICE)
    buy(env, art, 2, 2 * PRICE + 1, _valid=False, _exception="WRONG_AMOUNT")
    buy(env, open_ed, 3, 3 * PRICE - 1, _valid=False, _exception="WRONG_AMOUNT")
    sc.verify(held(c, art) == 5)
    sc.verify(held(c, open_ed) == 1)
    sc.verify(c.data.supply[open_ed] == 1)
    sc.verify(c.data.editions[open_ed].minted == 1)
    sc.verify(c.data.editions[art].sold == 0)
    sc.verify(balance(c, buyer, art) == 0)
    sc.verify(balance(c, buyer, open_ed) == 0)
    buy(env, open_ed, 3, 3 * PRICE)
    sc.verify(balance(c, buyer, open_ed) == 3)


@sp.add_test()
def test_two_purchases_in_one_execution():
    sc = sp.test_scenario("buy_twice", [htypes, lenient])
    env = deploy(sc)
    c, buyer = env.collection, env.acc.buyer
    twice = lenient.Twice(c.address)
    sc += twice
    art = register(env, cap=3)
    list_for_sale(env, art, price=PRICE, max_per_wallet=MANY)

    sc.h2("Each purchase's hand-over runs before the next purchase starts")
    # Tezos runs the operations a call emits before the next call (depth
    # first): the second purchase sees the copies the first handed over.
    twice.go(seller=env.sale.address, token_id=art, each=sp.mutez(PRICE), _sender=buyer,
             _amount=sp.mutez(2 * PRICE), _now=at(NOW))
    sc.verify(balance(c, buyer, art) == 2)
    sc.verify(held(c, art) == 1)
    sc.verify(c.data.editions[art].sold == 2)
    sc.h3("With one copy left, the second purchase finds none and the whole call is undone")
    twice.go(seller=env.sale.address, token_id=art, each=sp.mutez(PRICE), _sender=buyer,
             _amount=sp.mutez(2 * PRICE), _now=at(NOW), _valid=False, _exception="EDITION_FULL")
    sc.verify(held(c, art) == 1)
    sc.verify(balance(c, buyer, art) == 2)
    sc.verify(twice.balance == sp.mutez(0))


# Every purchase that went through reached the payout wallet, through the
# collection and the payout contract, overpayment included.
expected = [(2 * FLOOR, WALLETS["payout"]), (5 * FLOOR, WALLETS["payout"]),
            (FLOOR + RIGHTS_FLOOR, WALLETS["payout"])]
assert payments("buy_floor") == expected, payments("buy_floor")
print("payments ok")
