"""The collection contract: one FA2 token id per artwork, N copies an edition.

Permanent. It holds the artworks and enforces each edition itself. When an
artwork is registered, its copies are created at once and held by this
contract: a 1/1's copy, every copy of a limited edition, one copy of an open
edition. So the artwork exists, in wallets, explorers and marketplaces, from
the moment it is registered.

A collector buys by calling `buy` here and naming one of the sale contracts
this collection accepts (its minters, each added by both wallets' votes).
The collection hands over held copies (an open edition creates more once its
held copy is gone, until its end), checks the payment is at least the
artwork's floor price for every copy, sends it straight on to the payout
contract, and tells the sale contract what was bought. The sale contract
checks its own listing, price and limit per wallet; any refusal undoes the
whole purchase. No wallet, the admin's included, can move a held copy: held
copies leave only through `buy`, or are destroyed by `retire` (while nothing
has sold) or `close` (the edition ends at what has sold).

An artwork's metadata can never change once registered, and the same
metadata can never be registered twice. Later exhibitions and publications
go in an append-only history log.

A 1/1 can also offer commercial rights, with their own floor fixed at
registration. They come with the copy (`buy` with commercial), or later a
sale contract adds the commercial rights mark for whoever holds the copy
(`add_commercial_rights`); either way they are paid at least that floor,
sent on to the payout contract like a sale. The mark is set once, never
cleared, and belongs to the token, so it follows the copy to every new
owner.

FA2 transfers, balances and operators are SmartPy's FA2 library
(owner-or-operator transfer policy), refusing tez; only a copy's owner can
burn it (see fa2_no_tez.py). Admin, guardian and minters: control.py and
minters.py. This file is longer than the others because it is one
contract's own logic.
"""

import smartpy as sp
from smartpy.templates import fa2_lib

from contracts.fa2_no_tez import fa2_no_tez
from contracts.minters import minters
from contracts.types import htypes

main = fa2_lib.main
t = fa2_lib.t


@sp.module
def collection():
    import main
    import t
    import htypes
    import fa2_no_tez
    import minters

    # The Minters class brings the admin's and guardian's votes with it
    # (control.Control). The FA2 library's optional get_balance_of view is left
    # out: wallets, explorers and marketplaces read the ledger, and without it
    # the contract fits in one operation (balance_of, the standard's entry
    # point, stays).
    class Collection(
        minters.Minters,
        fa2_no_tez.NoTezFungible,
    ):
        def __init__(self, administrator, guardian, payout, metadata):
            # The payout contract: every purchase's payment goes there, at once.
            fa2_no_tez.NoTezFungible.__init__(self, metadata, payout)
            minters.Minters.__init__(self, administrator, guardian)
            self.data.editions = sp.cast(sp.big_map(), sp.big_map[sp.nat, htypes.edition])
            self.data.history = sp.cast(
                sp.big_map(), sp.big_map[sp.pair[sp.nat, sp.nat], htypes.history_entry]
            )
            # Every metadata link in use, and its token: one artwork, one token.
            self.data.uris = sp.cast(sp.big_map(), sp.big_map[sp.bytes, sp.nat])

        @sp.private(with_storage="read-write")
        def burn_held_(self, token_id):
            """Destroys every copy of token_id this contract holds; returns how many."""
            sp.cast(token_id, sp.nat)
            key = (sp.self_address, token_id)
            held = self.data.ledger.get(key, default=0)
            if held > 0:
                del self.data.ledger[key]
                self.data.supply[token_id] = sp.as_nat(
                    self.data.supply.get(token_id, default=0) - held, error="SUPPLY"
                )
            return held

        @sp.entrypoint
        def register(self, metadata_uri, cap, mint_end, floor, commercial_floor):
            sp.cast(metadata_uri, sp.bytes)
            sp.cast(cap, sp.option[sp.nat])
            sp.cast(mint_end, sp.option[sp.timestamp])
            sp.cast(floor, sp.mutez)
            sp.cast(commercial_floor, sp.option[sp.mutez])
            self.only_admin_()
            # Metadata must be an IPFS link (its content can never change) to the
            # raw sha2-256 CIDv1 of the file and nothing else: "ipfs://bafkrei",
            # 52 characters of a-z and 2-7, no path, the first one a to h (it
            # carries the last two bits of the hash's length, both zero) and the
            # last one with its two unused bits zero. That link depends on the
            # file's bytes alone, so the same file has one link and can't be
            # registered twice.
            ipfs_raw_cid = sp.bytes("0x697066733a2f2f6261666b726569")
            assert sp.slice(0, 14, metadata_uri) == sp.Some(ipfs_raw_cid), "NOT_IPFS"
            assert sp.len(metadata_uri) == 66, "BAD_URI"
            first = sp.slice(14, 1, metadata_uri).unwrap_some()
            assert first >= sp.bytes("0x61") and first <= sp.bytes("0x68"), "BAD_URI"
            last = sp.slice(65, 1, metadata_uri).unwrap_some()
            canonical = {sp.bytes("0x61"), sp.bytes("0x65"), sp.bytes("0x69"), sp.bytes("0x6d"),
                         sp.bytes("0x71"), sp.bytes("0x75"), sp.bytes("0x79"), sp.bytes("0x34")}
            assert last in canonical, "BAD_URI"
            for i in range(15, 65):
                c = sp.slice(i, 1, metadata_uri).unwrap_some()
                is_letter = c >= sp.bytes("0x61") and c <= sp.bytes("0x7a")
                is_digit = c >= sp.bytes("0x32") and c <= sp.bytes("0x37")
                assert is_letter or is_digit, "BAD_URI"
            assert not (metadata_uri in self.data.uris), "URI_USED"
            assert floor > sp.mutez(0), "FLOOR_ZERO"
            # The copies exist from registration, held by this contract: a 1/1's
            # copy, every copy of a limited edition, one copy of an open edition.
            copies = sp.nat(1)
            match cap:
                case Some(c):
                    assert c > 0, "CAP_ZERO"
                    copies = c
                case None:
                    assert mint_end.is_some(), "OPEN_EDITION_NEEDS_END"
            match mint_end:
                case Some(end):
                    assert end > sp.now, "END_IN_PAST"
                case None:
                    pass
            match commercial_floor:
                case Some(f):
                    # Commercial rights travel with a single copy only.
                    assert cap == sp.Some(sp.nat(1)), "NOT_SINGLE"
                    assert f > sp.mutez(0), "FLOOR_ZERO"
                case None:
                    pass
            token_id = self.data.next_token_id
            self.data.token_metadata[token_id] = sp.record(
                token_id=token_id, token_info={"": metadata_uri}
            )
            self.data.supply[token_id] = copies
            self.data.ledger[(sp.self_address, token_id)] = copies
            self.data.editions[token_id] = sp.record(
                cap=cap, minted=copies, sold=0, closed=False, mint_end=mint_end, floor=floor,
                retired=False, history_count=0, commercial_floor=commercial_floor,
                commercial=False,
            )
            self.data.uris[metadata_uri] = token_id
            self.data.next_token_id += 1
            sp.emit(
                sp.record(token_id=token_id, metadata_uri=metadata_uri, cap=cap,
                          mint_end=mint_end, floor=floor, commercial_floor=commercial_floor),
                tag="registered",
            )

        @sp.entrypoint
        def retire(self, token_id):
            sp.cast(token_id, sp.nat)
            self.only_admin_()
            edition = self.data.editions.get(token_id, error="UNKNOWN_TOKEN")
            assert edition.sold == 0, "ALREADY_SOLD"
            assert not edition.retired, "RETIRED"
            # A mistaken registration: its held copies are destroyed, so no copy
            # is left anywhere. Its metadata link stays used: a link is
            # registered once, ever, so the same metadata can never come back as
            # a new token with lower floors. A corrected registration needs new
            # metadata.
            _ = self.burn_held_(token_id)
            self.data.editions[token_id].retired = True
            sp.emit(token_id, tag="retired")

        @sp.entrypoint
        def close(self, token_id):
            sp.cast(token_id, sp.nat)
            self.only_admin_()
            edition = self.data.editions.get(token_id, error="UNKNOWN_TOKEN")
            assert not edition.retired, "RETIRED"
            assert not edition.closed, "CLOSED"
            # The edition ends at what has sold: the copies still held are
            # destroyed, and nothing more can be bought or created.
            burned = self.burn_held_(token_id)
            self.data.editions[token_id].closed = True
            sp.emit(sp.record(token_id=token_id, burned=burned), tag="closed")

        @sp.entrypoint
        def buy(self, seller, token_id, quantity, recipient, commercial):
            sp.cast(seller, sp.address)
            sp.cast(token_id, sp.nat)
            sp.cast(quantity, sp.nat)
            sp.cast(recipient, sp.address)
            sp.cast(commercial, sp.bool)
            assert seller in self.data.minters, "NOT_SELLER"
            edition = self.data.editions.get(token_id, error="UNKNOWN_TOKEN")
            assert not edition.retired, "RETIRED"
            assert not edition.closed, "CLOSED"
            assert quantity > 0, "BAD_QUANTITY"
            rights_floor = sp.mutez(0)
            if commercial:
                # Commercial rights come with a 1/1 that offers them, once.
                rights_floor = edition.commercial_floor.unwrap_some(error="NO_COMMERCIAL_RIGHTS")
                assert not edition.commercial, "HAS_COMMERCIAL_RIGHTS"
                assert quantity == 1, "BAD_QUANTITY"
            # A copy sent to an address carrying an entrypoint, to one of these
            # contracts, or to a sale contract (the minters), could never be moved
            # again (see fa2_no_tez).
            assert sp.len(sp.pack(recipient)) == 28, "BAD_RECIPIENT"
            assert recipient != sp.self_address, "BAD_RECIPIENT"
            assert recipient != self.data.payout, "BAD_RECIPIENT"
            assert not (recipient in self.data.minters), "BAD_RECIPIENT"
            match edition.mint_end:
                case Some(end):
                    assert sp.now < end, "MINTING_ENDED"
                case None:
                    pass
            handed = sp.min(quantity, self.data.ledger.get((sp.self_address, token_id), default=0))
            created = sp.as_nat(quantity - handed)
            if created > 0:
                # A limited edition's copies all exist from registration; only an
                # open edition creates more, once its held copy is gone.
                assert edition.cap.is_none(), "EDITION_FULL"
                key = (recipient, token_id)
                self.data.ledger[key] = self.data.ledger.get(key, default=0) + created
                self.data.supply[token_id] += created
                self.data.editions[token_id].minted = edition.minted + created
            self.data.editions[token_id].sold = edition.sold + quantity
            if commercial:
                self.data.editions[token_id].commercial = True
            # Whichever sale contract is named, every copy is paid at least its
            # floor, and the commercial rights at least theirs.
            assert sp.amount >= sp.mul(edition.floor, quantity) + rights_floor, "BELOW_FLOOR"
            if handed > 0:
                # Held copies move with this contract's own FA2 transfer, as their
                # owner: wallets and explorers read an ordinary transfer to the
                # recipient.
                sp.transfer(
                    [sp.record(from_=sp.self_address, txs=[
                        sp.record(to_=recipient, token_id=token_id, amount=handed)])],
                    sp.mutez(0),
                    sp.self_entrypoint("transfer"),
                )
            pay = sp.contract(sp.unit, self.data.payout).unwrap_some(error="NO_PAYOUT")
            sp.transfer((), sp.amount, pay)
            # The sale contract checks its listing, price and limit per wallet,
            # and records the purchase: a refusal there undoes all of it.
            record = sp.contract(htypes.purchase, seller, entrypoint="record").unwrap_some(
                error="NO_RECORD"
            )
            sp.transfer(
                sp.record(buyer=sp.sender, token_id=token_id, quantity=quantity,
                          recipient=recipient, commercial=commercial, paid=sp.amount),
                sp.mutez(0),
                record,
            )
            # Every purchase goes through this permanent contract, so it announces
            # each one itself, whichever sale contract was named: a watcher sees a
            # sale through any of them, and a mark set with the copy.
            sp.emit(
                sp.record(seller=seller, buyer=sp.sender, token_id=token_id, quantity=quantity,
                          created=created, recipient=recipient, commercial=commercial,
                          paid=sp.amount),
                tag="bought",
            )

        @sp.entrypoint
        def add_commercial_rights(self, request):
            sp.cast(request, htypes.commercial_request)
            assert sp.sender in self.data.minters, "NOT_MINTER"
            edition = self.data.editions.get(request.token_id, error="UNKNOWN_TOKEN")
            floor = edition.commercial_floor.unwrap_some(error="NO_COMMERCIAL_RIGHTS")
            assert not edition.commercial, "HAS_COMMERCIAL_RIGHTS"
            # Only for a wallet holding the copy, never this contract (so never
            # before the copy is sold, and never for a retired artwork, which
            # has none).
            assert request.holder != sp.self_address, "NOT_HOLDER"
            key = (request.holder, request.token_id)
            assert self.data.ledger.get(key, default=0) > 0, "NOT_HOLDER"
            # Whichever minter sends it, the rights are paid at least their
            # floor (never zero), and the payment goes on to the payout contract.
            assert sp.amount >= floor, "BELOW_COMMERCIAL_FLOOR"
            self.data.editions[request.token_id].commercial = True
            pay = sp.contract(sp.unit, self.data.payout).unwrap_some(error="NO_PAYOUT")
            sp.transfer((), sp.amount, pay)
            sp.emit(
                sp.record(token_id=request.token_id, holder=request.holder, paid=sp.amount),
                tag="commercial_rights_added",
            )

        @sp.entrypoint
        def add_history(self, token_id, text, uri):
            sp.cast(token_id, sp.nat)
            sp.cast(text, sp.bytes)
            sp.cast(uri, sp.option[sp.bytes])
            self.only_admin_()
            edition = self.data.editions.get(token_id, error="UNKNOWN_TOKEN")
            assert sp.len(text) > 0 and sp.len(text) <= 500, "BAD_TEXT"
            match uri:
                case Some(u):
                    # Only links a page can safely show: ipfs:// or https://.
                    assert sp.len(u) > 8 and sp.len(u) <= 300, "BAD_URI"
                    is_ipfs = sp.slice(0, 7, u) == sp.Some(sp.bytes("0x697066733a2f2f"))
                    is_https = sp.slice(0, 8, u) == sp.Some(sp.bytes("0x68747470733a2f2f"))
                    assert is_ipfs or is_https, "BAD_URI"
                case None:
                    pass
            index = edition.history_count
            self.data.history[(token_id, index)] = sp.record(text=text, uri=uri, added_at=sp.now)
            self.data.editions[token_id].history_count = index + 1
            sp.emit(
                sp.record(token_id=token_id, index=index, text=text, uri=uri),
                tag="history_added",
            )

        @sp.onchain_view()
        def edition(self, token_id):
            """The edition of `token_id` (cap, copies created and sold, end, floors,
            whether it is closed, the commercial rights mark), or None."""
            sp.cast(token_id, sp.nat)
            return self.data.editions.get_opt(token_id)

        @sp.onchain_view()
        def has_commercial_rights(self, token_id):
            """True if `token_id` carries the commercial rights mark: whoever holds
            it has the commercial rights."""
            sp.cast(token_id, sp.nat)
            marked = False
            match self.data.editions.get_opt(token_id):
                case Some(e):
                    marked = e.commercial
                case None:
                    pass
            return marked
