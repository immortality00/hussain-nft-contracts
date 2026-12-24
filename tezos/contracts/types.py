"""Types shared by the contracts.

They all use these exact definitions, so a value one contract sends or
returns always has the type another expects.
"""

import smartpy as sp


@sp.module
def htypes():
    # One artwork's edition on the collection contract.
    # cap: None is an open edition (it must then have a mint_end).
    # minted: copies ever created: at registration (held by the collection),
    # and by an open edition's purchases once its held copy is gone. Burning
    # never lowers it.
    # sold: copies bought, whether handed over or created for the buyer.
    # closed: the edition ended at what had sold; nothing more can be bought.
    # mint_end: the edition's end: nothing can be bought from then on.
    # floor: the lowest price any sale may ever ask, fixed at registration.
    # commercial_floor: the lowest price of the artwork's commercial rights,
    # fixed at registration. None: they are never offered. Only a 1/1 can
    # offer them.
    # commercial: the commercial rights mark. Set once, when paid for, and
    # never cleared. It belongs to the token: whoever holds the 1/1 has it.
    # The layout is pinned: the permanent collection's `edition` view returns
    # this record, and every future sale contract must read it with this
    # exact type.
    edition: type = sp.record(
        cap=sp.option[sp.nat],
        minted=sp.nat,
        sold=sp.nat,
        closed=sp.bool,
        mint_end=sp.option[sp.timestamp],
        floor=sp.mutez,
        retired=sp.bool,
        history_count=sp.nat,
        commercial_floor=sp.option[sp.mutez],
        commercial=sp.bool,
    ).layout(("cap", ("closed", ("commercial", ("commercial_floor", ("floor", ("history_count",
              ("mint_end", ("minted", ("retired", "sold"))))))))))

    # What the collection tells the sale contract named in a purchase: the
    # wallet that called `buy` and paid, the copies and who received them,
    # whether the commercial rights came with them, and the whole payment.
    purchase: type = sp.record(
        buyer=sp.address,
        token_id=sp.nat,
        quantity=sp.nat,
        recipient=sp.address,
        commercial=sp.bool,
        paid=sp.mutez,
    ).layout(("buyer", ("commercial", ("paid", ("quantity", ("recipient", "token_id"))))))

    # A minter's request to add the commercial rights mark to the 1/1 that
    # `holder` holds.
    commercial_request: type = sp.record(
        token_id=sp.nat,
        holder=sp.address,
    ).layout(("token_id", "holder"))

    # One record in an artwork's history log (an exhibition, a publication).
    # text and uri are UTF-8 bytes: Michelson strings only allow ASCII.
    history_entry: type = sp.record(
        text=sp.bytes,
        uri=sp.option[sp.bytes],
        added_at=sp.timestamp,
    )

    # One wallet's vote on a change of admin, guardian, minter or payout
    # wallet: the address it proposes, or None to object. A vote counts for
    # 9 days, and only in the epoch it was cast in: any change of admin or
    # guardian moves the epoch on, which voids every earlier vote.
    vote: type = sp.record(candidate=sp.option[sp.address], at=sp.timestamp, epoch=sp.nat)

    # Each wallet's vote on one change. A wallet can only replace its own.
    votes: type = sp.record(by_admin=sp.option[vote], by_guardian=sp.option[vote])

    # A change both wallets voted for: ready at once, can't be cancelled,
    # lapses at `until` if not completed.
    approval: type = sp.record(candidate=sp.address, until=sp.timestamp, epoch=sp.nat)

    # One artwork's listing on the sale contract.
    # max_per_wallet: the most copies of the artwork one wallet may buy, over
    # all its purchases (see `bought` below).
    sale: type = sp.record(
        price=sp.mutez,
        start=sp.timestamp,
        end=sp.option[sp.timestamp],
        max_per_wallet=sp.nat,
        paused=sp.bool,
    )

    # The sale contract counts the copies each buyer (the wallet that calls
    # the collection's `buy` and pays) has bought of each artwork.
    bought_key: type = sp.record(
        token_id=sp.nat,
        buyer=sp.address,
    ).layout(("token_id", "buyer"))

    # A collector's offer on the offers contract: `amount` for one copy of
    # `token_id`, held there until it is accepted, declined, withdrawn, or
    # returned to `maker` (always a wallet) once `expiry` has passed.
    offer: type = sp.record(
        maker=sp.address,
        token_id=sp.nat,
        amount=sp.mutez,
        expiry=sp.timestamp,
    ).layout(("amount", ("expiry", ("maker", "token_id"))))

    # What the offers contract announces when an offer ends without a sale
    # (withdrawn, declined, returned): its tez went back to `maker`.
    offer_closed: type = sp.record(
        offer_id=sp.nat,
        token_id=sp.nat,
        maker=sp.address,
        amount=sp.mutez,
    ).layout(("amount", ("maker", ("offer_id", "token_id"))))
