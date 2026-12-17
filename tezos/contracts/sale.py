"""The sale contract: fixed-price listings of the collection's artworks.

Replaceable: it is one of the sale contracts the collection accepts (its
minters); an auction contract can be added later beside it without touching
any token.

A collector buys from the collection (its `buy`, naming this contract). The
collection hands over the copies, sends the payment on to the payout
contract, then calls `record` here with what was bought. `record` accepts
the purchase only if this contract's listing allows it: sales on, the
listing open and not paused, the buyer within its limit per wallet, and the
payment exactly price x quantity (plus the commercial price when the rights
come with the copy). Any refusal undoes the whole purchase. Only the
collection can call `record`, and this contract never holds tez. A listing
can never ask less than the artwork's floor price (read from the
collection), and listings, price changes and removals take effect at once.
Either wallet can pause all sales; only the admin can resume them. No
function can touch anyone's tokens.

Each listing sets how many copies one wallet may buy. The contract counts
every copy each buyer (the wallet that calls the collection's `buy` and
pays) has bought of each artwork, over all its purchases, whoever received
them; what a wallet holds, sends or receives changes nothing. The counts
outlive a listing: changing the limit, or removing the listing and listing
again, keeps them.

A 1/1 that offers commercial rights can have a commercial price, never
below their floor. They are bought with the copy in one purchase (the
collection's `buy` with commercial), or later by whoever holds the copy
(buy_commercial_rights here, which asks the collection to add the mark).
Removing the commercial price stops both at once, and pausing all sales
stops them too.
"""

import smartpy as sp

from contracts.control import control
from contracts.types import htypes


@sp.module
def sale():
    import htypes
    import control

    class Sale(control.Control):
        def __init__(self, administrator, guardian, collection, metadata):
            control.Control.__init__(self, administrator, guardian)
            self.data.collection = sp.cast(collection, sp.address)
            self.data.paused = False
            self.data.sales = sp.cast(sp.big_map(), sp.big_map[sp.nat, htypes.sale])
            self.data.commercial_prices = sp.cast(sp.big_map(), sp.big_map[sp.nat, sp.mutez])
            self.data.bought = sp.cast(sp.big_map(), sp.big_map[htypes.bought_key, sp.nat])
            self.data.metadata = sp.cast(metadata, sp.big_map[sp.string, sp.bytes])

        @sp.private(with_storage="read-only")
        def edition_(self, token_id):
            """The artwork's edition, read from the collection; never a retired one."""
            sp.cast(token_id, sp.nat)
            edition = sp.view(
                "edition", self.data.collection, token_id, sp.option[htypes.edition]
            ).unwrap_some(error="NO_EDITION_VIEW").unwrap_some(error="UNKNOWN_TOKEN")
            assert not edition.retired, "RETIRED"
            return edition

        @sp.entrypoint
        def set_sale(self, token_id, price, start, end, max_per_wallet):
            sp.cast(token_id, sp.nat)
            sp.cast(price, sp.mutez)
            sp.cast(start, sp.timestamp)
            sp.cast(end, sp.option[sp.timestamp])
            sp.cast(max_per_wallet, sp.nat)
            self.only_admin_()
            assert max_per_wallet > 0, "MAX_ZERO"
            match end:
                case Some(e):
                    assert e > start, "END_BEFORE_START"
                case None:
                    pass
            edition = self.edition_(token_id)
            assert not edition.closed, "CLOSED"
            # The floor is never zero, so neither is any price.
            assert price >= edition.floor, "BELOW_FLOOR"
            paused = False
            match self.data.sales.get_opt(token_id):
                case Some(existing):
                    paused = existing.paused
                case None:
                    pass
            self.data.sales[token_id] = sp.record(
                price=price, start=start, end=end, max_per_wallet=max_per_wallet, paused=paused
            )
            sp.emit(
                sp.record(token_id=token_id, price=price, start=start, end=end,
                          max_per_wallet=max_per_wallet),
                tag="sale_set",
            )

        @sp.entrypoint
        def set_sale_paused(self, token_id, paused):
            sp.cast(token_id, sp.nat)
            sp.cast(paused, sp.bool)
            self.only_admin_()
            assert token_id in self.data.sales, "NO_SALE"
            self.data.sales[token_id].paused = paused
            sp.emit(sp.record(token_id=token_id, paused=paused), tag="sale_paused")

        @sp.entrypoint
        def remove_sale(self, token_id):
            sp.cast(token_id, sp.nat)
            self.only_admin_()
            assert token_id in self.data.sales, "NO_SALE"
            del self.data.sales[token_id]
            sp.emit(token_id, tag="sale_removed")

        @sp.entrypoint
        def set_commercial_price(self, token_id, price):
            sp.cast(token_id, sp.nat)
            sp.cast(price, sp.mutez)
            self.only_admin_()
            edition = self.edition_(token_id)
            floor = edition.commercial_floor.unwrap_some(error="NO_COMMERCIAL_RIGHTS")
            assert not edition.commercial, "HAS_COMMERCIAL_RIGHTS"
            # The commercial floor is never zero, so neither is this price.
            assert price >= floor, "BELOW_COMMERCIAL_FLOOR"
            self.data.commercial_prices[token_id] = price
            sp.emit(sp.record(token_id=token_id, price=price), tag="commercial_price_set")

        @sp.entrypoint
        def remove_commercial_price(self, token_id):
            sp.cast(token_id, sp.nat)
            self.only_admin_()
            assert token_id in self.data.commercial_prices, "NO_COMMERCIAL_PRICE"
            del self.data.commercial_prices[token_id]
            sp.emit(token_id, tag="commercial_price_removed")

        @sp.entrypoint
        def set_paused(self, paused):
            sp.cast(paused, sp.bool)
            # Either wallet can stop all sales; only the admin starts them again.
            if paused:
                _ = self.signer_()
            else:
                self.only_admin_()
            self.data.paused = paused
            sp.emit(paused, tag="all_paused")

        @sp.entrypoint
        def record(self, purchase):
            sp.cast(purchase, htypes.purchase)
            # Only the collection reports purchases: it has already handed over
            # the copies and sent the payment on, and undoes both if this fails.
            assert sp.sender == self.data.collection, "NOT_COLLECTION"
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            assert not self.data.paused, "SALES_PAUSED"
            listing = self.data.sales.get(purchase.token_id, error="NO_SALE")
            assert not listing.paused, "SALE_PAUSED"
            assert sp.now >= listing.start, "NOT_STARTED"
            match listing.end:
                case Some(e):
                    assert sp.now < e, "SALE_ENDED"
                case None:
                    pass
            # Every copy this buyer has bought of the artwork here, this purchase
            # included, whoever received them. A purchase that fails counts
            # nothing: its storage change is undone with it.
            key = sp.record(token_id=purchase.token_id, buyer=purchase.buyer)
            bought = self.data.bought.get(key, default=0) + purchase.quantity
            assert bought <= listing.max_per_wallet, "WALLET_LIMIT"
            self.data.bought[key] = bought
            price = sp.mul(listing.price, purchase.quantity)
            rights = sp.mutez(0)
            if purchase.commercial:
                # Commercial rights come at their own price, which this purchase
                # uses up (the collection allows them on a single copy only).
                rights = self.data.commercial_prices.get(
                    purchase.token_id, error="NO_COMMERCIAL_PRICE"
                )
                del self.data.commercial_prices[purchase.token_id]
            assert purchase.paid == price + rights, "WRONG_AMOUNT"
            sp.emit(
                sp.record(token_id=purchase.token_id, quantity=purchase.quantity,
                          recipient=purchase.recipient, buyer=purchase.buyer,
                          paid=purchase.paid, commercial=purchase.commercial),
                tag="sold",
            )

        @sp.entrypoint
        def buy_commercial_rights(self, token_id):
            sp.cast(token_id, sp.nat)
            assert not self.data.paused, "SALES_PAUSED"
            price = self.data.commercial_prices.get(token_id, error="NO_COMMERCIAL_PRICE")
            assert sp.amount == price, "WRONG_AMOUNT"
            del self.data.commercial_prices[token_id]
            # The collection adds the mark only if the caller holds the copy, and
            # sends the payment on to the payout contract.
            add = sp.contract(
                htypes.commercial_request, self.data.collection, entrypoint="add_commercial_rights"
            ).unwrap_some(error="NO_RIGHTS_ENTRYPOINT")
            sp.transfer(sp.record(token_id=token_id, holder=sp.sender), sp.amount, add)
            sp.emit(
                sp.record(token_id=token_id, holder=sp.sender, paid=sp.amount),
                tag="commercial_rights_sold",
            )
