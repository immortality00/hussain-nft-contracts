"""The offers contract: a collector offers a price for one copy of an artwork,
listed or not, and the tez waits here until the offer ends.

Replaceable: it is one of the sale contracts the collection accepts (its
minters, each added by both wallets' votes), beside the sale contract. It
never touches the collection's rules: the floor, the edition, who may
receive a copy are all checked by the collection on every purchase.

An offer is made by a wallet calling directly (never a contract, so its tez
can always go back to it), for at least the artwork's floor, and lasts at
most 31 days.
It ends in one of five ways, and its tez goes only where that way says:
- accepted by the admin, for a copy the collection still holds or an open
  edition still creating them (`accept_held`): this contract buys the copy
  from the collection for exactly the offer, naming itself; the collection
  hands the copy to the offer's maker and pays the payout contract, as with
  any purchase;
- accepted by whoever holds a copy (`accept`): their copy goes to the maker
  (their wallet makes this contract its operator for that token and removes
  it again in the same operation), the artwork's royalty goes to the payout
  contract and the rest to them;
- withdrawn by its maker, at any time (`withdraw`);
- declined by the admin (`decline`);
- returned to its maker by anyone, once it has expired (`return_expired`).
The tez goes back to the maker in the last three, always. No function sends
tez anywhere else, and none can take it: there is no withdrawal, no
upgrade, and no tez is accepted except with an offer.

The royalty a holder pays is recorded once per artwork by the admin
(`set_royalty`, at most 25%), the same figure as in the artwork's metadata,
and can never change. The person making an offer never chooses it. An
artwork with no royalty recorded can't be accepted by a holder.

Either wallet can pause new offers and every acceptance; only the admin
resumes them. Withdrawing, declining and returning work while paused, so an
offer's tez can always go home.
"""

import smartpy as sp

from contracts.control import control
from contracts.types import htypes


@sp.module
def offers():
    import htypes
    import control

    # The longest an offer can last: 31 days.
    MAX_DURATION = 2678400
    # Royalties are in basis points: 2,500 is 25%.
    MAX_ROYALTY = 2500

    class Offers(control.Control):
        def __init__(self, administrator, guardian, collection, payout, metadata):
            control.Control.__init__(self, administrator, guardian)
            self.data.collection = sp.cast(collection, sp.address)
            # The payout contract: where a holder's sale pays the royalty.
            self.data.payout = sp.cast(payout, sp.address)
            self.data.paused = False
            self.data.offers = sp.cast(sp.big_map(), sp.big_map[sp.nat, htypes.offer])
            self.data.next_offer_id = sp.nat(0)
            self.data.royalties = sp.cast(sp.big_map(), sp.big_map[sp.nat, sp.nat])
            # The offer being accepted by `accept_held`, between it and the
            # collection's call to `record`; empty at every other moment.
            self.data.accepting = sp.cast(None, sp.option[htypes.offer])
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

        @sp.private(with_storage="read-write", with_operations=True)
        def close_(self, offer_id):
            """Ends an offer that sold nothing: its tez goes back to its maker."""
            sp.cast(offer_id, sp.nat)
            offer = self.data.offers.get(offer_id, error="NO_OFFER")
            del self.data.offers[offer_id]
            home = sp.contract(sp.unit, offer.maker).unwrap_some(error="NO_MAKER")
            sp.transfer((), offer.amount, home)
            return sp.cast(
                sp.record(offer_id=offer_id, token_id=offer.token_id, maker=offer.maker,
                          amount=offer.amount),
                htypes.offer_closed,
            )

        @sp.private(with_storage="read-write")
        def take_open_(self, offer_id):
            """Removes an offer that can still be accepted, and returns it."""
            sp.cast(offer_id, sp.nat)
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            assert not self.data.paused, "SALES_PAUSED"
            offer = self.data.offers.get(offer_id, error="NO_OFFER")
            assert sp.now < offer.expiry, "OFFER_EXPIRED"
            del self.data.offers[offer_id]
            return offer

        @sp.entrypoint
        def offer(self, token_id, expiry):
            sp.cast(token_id, sp.nat)
            sp.cast(expiry, sp.timestamp)
            assert not self.data.paused, "SALES_PAUSED"
            # Only a wallet calling directly: a contract might refuse its tez
            # coming back, and in a call a contract makes, the sender is that
            # contract and the source a wallet. This only refuses: the source
            # gets no right. IS_IMPLICIT_ACCOUNT would also refuse the `tza`
            # wallets that protocol Vienna adds, which can always be paid.
            assert sp.sender == sp.source, "NOT_A_WALLET"
            edition = self.edition_(token_id)
            # The floor is never zero, so neither is an offer.
            assert sp.amount >= edition.floor, "BELOW_FLOOR"
            assert expiry > sp.now, "BAD_EXPIRY"
            assert expiry <= sp.add_seconds(sp.now, MAX_DURATION), "BAD_EXPIRY"
            offer_id = self.data.next_offer_id
            self.data.offers[offer_id] = sp.record(
                maker=sp.sender, token_id=token_id, amount=sp.amount, expiry=expiry
            )
            self.data.next_offer_id += 1
            sp.emit(
                sp.record(offer_id=offer_id, maker=sp.sender, token_id=token_id,
                          amount=sp.amount, expiry=expiry),
                tag="offer_made",
            )

        @sp.entrypoint
        def withdraw(self, offer_id):
            sp.cast(offer_id, sp.nat)
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            offer = self.data.offers.get(offer_id, error="NO_OFFER")
            assert sp.sender == offer.maker, "NOT_MAKER"
            closed = self.close_(offer_id)
            sp.emit(closed, tag="offer_withdrawn")

        @sp.entrypoint
        def decline(self, offer_ids):
            sp.cast(offer_ids, sp.list[sp.nat])
            self.only_admin_()
            for offer_id in offer_ids:
                closed = self.close_(offer_id)
                sp.emit(closed, tag="offer_declined")

        @sp.entrypoint
        def return_expired(self, offer_ids):
            sp.cast(offer_ids, sp.list[sp.nat])
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            for offer_id in offer_ids:
                offer = self.data.offers.get(offer_id, error="NO_OFFER")
                assert sp.now >= offer.expiry, "NOT_EXPIRED"
                closed = self.close_(offer_id)
                sp.emit(closed, tag="offer_returned")

        @sp.entrypoint
        def accept_held(self, offer_id):
            sp.cast(offer_id, sp.nat)
            self.only_admin_()
            offer = self.take_open_(offer_id)
            # The collection checks the floor, hands over a held copy (or
            # creates one for an open edition), pays the payout contract and
            # calls `record` below; any refusal undoes all of it.
            self.data.accepting = sp.Some(offer)
            buy = sp.contract(
                sp.record(seller=sp.address, token_id=sp.nat, quantity=sp.nat,
                          recipient=sp.address, commercial=sp.bool),
                self.data.collection,
                entrypoint="buy",
            ).unwrap_some(error="NO_BUY")
            sp.transfer(
                sp.record(seller=sp.self_address, token_id=offer.token_id, quantity=1,
                          recipient=offer.maker, commercial=False),
                offer.amount,
                buy,
            )
            sp.emit(
                sp.record(offer_id=offer_id, token_id=offer.token_id, maker=offer.maker,
                          amount=offer.amount, seller=self.data.collection, royalty=sp.mutez(0)),
                tag="offer_accepted",
            )

        @sp.entrypoint
        def record(self, purchase):
            sp.cast(purchase, htypes.purchase)
            # Anyone can name this contract in a purchase: only the one
            # `accept_held` is making right now goes through.
            assert sp.sender == self.data.collection, "NOT_COLLECTION"
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            assert purchase.buyer == sp.self_address, "NOT_OURS"
            offer = self.data.accepting.unwrap_some(error="NOT_OURS")
            assert purchase.token_id == offer.token_id, "NOT_OURS"
            assert purchase.recipient == offer.maker, "NOT_OURS"
            assert purchase.quantity == 1, "NOT_OURS"
            assert not purchase.commercial, "NOT_OURS"
            assert purchase.paid == offer.amount, "NOT_OURS"
            self.data.accepting = None

        @sp.entrypoint
        def accept(self, offer_id):
            sp.cast(offer_id, sp.nat)
            offer = self.take_open_(offer_id)
            assert sp.sender != offer.maker, "OWN_OFFER"
            bps = self.data.royalties.get(offer.token_id, error="NO_ROYALTY")
            royalty = sp.split_tokens(offer.amount, bps, 10000)
            rest = sp.sub_mutez(offer.amount, royalty).unwrap_some(error="ROYALTY")
            # The holder's copy moves first, through the collection's own
            # transfer: it fails unless the caller holds a copy and has made
            # this contract its operator for it.
            transfer = sp.contract(
                sp.list[sp.record(
                    from_=sp.address,
                    txs=sp.list[sp.record(to_=sp.address, token_id=sp.nat, amount=sp.nat).layout(
                        ("to_", ("token_id", "amount")))],
                ).layout(("from_", "txs"))],
                self.data.collection,
                entrypoint="transfer",
            ).unwrap_some(error="NO_TRANSFER")
            sp.transfer(
                [sp.record(from_=sp.sender,
                           txs=[sp.record(to_=offer.maker, token_id=offer.token_id, amount=1)])],
                sp.mutez(0),
                transfer,
            )
            if royalty > sp.mutez(0):
                pay = sp.contract(sp.unit, self.data.payout).unwrap_some(error="NO_PAYOUT")
                sp.transfer((), royalty, pay)
            if rest > sp.mutez(0):
                seller = sp.contract(sp.unit, sp.sender).unwrap_some(error="NO_SELLER")
                sp.transfer((), rest, seller)
            sp.emit(
                sp.record(offer_id=offer_id, token_id=offer.token_id, maker=offer.maker,
                          amount=offer.amount, seller=sp.sender, royalty=royalty),
                tag="offer_accepted",
            )

        @sp.entrypoint
        def set_royalty(self, token_id, royalty):
            sp.cast(token_id, sp.nat)
            sp.cast(royalty, sp.nat)
            self.only_admin_()
            _ = self.edition_(token_id)
            assert royalty <= MAX_ROYALTY, "BAD_ROYALTY"
            # Recorded once, like the artwork's metadata: never lowered later.
            assert not (token_id in self.data.royalties), "ROYALTY_SET"
            self.data.royalties[token_id] = royalty
            sp.emit(sp.record(token_id=token_id, royalty=royalty), tag="royalty_set")

        @sp.entrypoint
        def set_paused(self, paused):
            sp.cast(paused, sp.bool)
            # Either wallet can stop offers; only the admin starts them again.
            if paused:
                _ = self.signer_()
            else:
                self.only_admin_()
            self.data.paused = paused
            sp.emit(paused, tag="all_paused")
