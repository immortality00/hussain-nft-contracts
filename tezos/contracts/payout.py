"""The payout contract: passes every payment straight on to the payout wallet.

Permanent. Its address receives every sale (from the collection contract) and
every royalty (it is the royalty address written into each artwork's
metadata). Each payment goes on to the payout wallet in the same operation,
so this contract never holds tez, and changing the payout wallet here moves
both sales and the royalties of every artwork ever registered.

A royalty can also arrive as a token: marketplaces pay royalties in the
currency of the sale, and objkt's auctions and many of its offers are in
oXTZ (an FA1.2 token). Either wallet can send any FA1.2 or FA2 token this
contract holds on to the payout wallet (forward_fa12, forward_fa2), and
nowhere else.

The payout wallet is a key hash, so it can only ever be a plain wallet,
which cannot refuse a payment. Changing it is decided by the votes in
control.py, and the new wallet completes the change itself with its public
key: money can never be sent to a contract, or to an address nobody can
sign for.
"""

import smartpy as sp

from contracts.control import control
from contracts.types import htypes


@sp.module
def payout():
    import htypes
    import control

    class Payout(control.Control):
        def __init__(self, administrator, guardian, wallet, metadata):
            control.Control.__init__(self, administrator, guardian)
            self.data.payout = sp.cast(wallet, sp.key_hash)
            self.data.payout_votes = sp.cast(
                sp.record(by_admin=None, by_guardian=None), htypes.votes
            )
            self.data.payout_approved = sp.cast(None, sp.option[htypes.approval])
            self.data.metadata = sp.cast(metadata, sp.big_map[sp.string, sp.bytes])

        @sp.entrypoint
        def default(self):
            # Must never fail, whoever pays: a marketplace whose royalty
            # payment failed could not sell the artwork at all. Zero is
            # skipped (Tezos refuses an empty transfer to a wallet).
            if sp.amount > sp.mutez(0):
                sp.transfer((), sp.amount, sp.implicit_account(self.data.payout))

        @sp.entrypoint
        def forward_fa12(self, token, amount):
            sp.cast(token, sp.address)
            sp.cast(amount, sp.nat)
            _ = self.signer_()
            # FA1.2's transfer: (from, (to, value)), sent by the holder itself.
            transfer = sp.contract(
                sp.record(from_=sp.address, to_=sp.address, value=sp.nat).layout(
                    ("from_ as from", ("to_ as to", "value"))),
                token,
                entrypoint="transfer",
            ).unwrap_some(error="NOT_FA12")
            wallet = sp.to_address(sp.implicit_account(self.data.payout))
            sp.transfer(sp.record(from_=sp.self_address, to_=wallet, value=amount),
                        sp.mutez(0), transfer)
            sp.emit(sp.record(token=token, token_id=sp.cast(None, sp.option[sp.nat]), amount=amount,
                              wallet=wallet),
                    tag="tokens_forwarded")

        @sp.entrypoint
        def forward_fa2(self, token, token_id, amount):
            sp.cast(token, sp.address)
            sp.cast(token_id, sp.nat)
            sp.cast(amount, sp.nat)
            _ = self.signer_()
            transfer = sp.contract(
                sp.list[sp.record(
                    from_=sp.address,
                    txs=sp.list[sp.record(to_=sp.address, token_id=sp.nat, amount=sp.nat).layout(
                        ("to_", ("token_id", "amount")))],
                ).layout(("from_", "txs"))],
                token,
                entrypoint="transfer",
            ).unwrap_some(error="NOT_FA2")
            wallet = sp.to_address(sp.implicit_account(self.data.payout))
            sp.transfer(
                [sp.record(from_=sp.self_address,
                           txs=[sp.record(to_=wallet, token_id=token_id, amount=amount)])],
                sp.mutez(0),
                transfer,
            )
            sp.emit(sp.record(token=token, token_id=sp.Some(token_id), amount=amount, wallet=wallet),
                    tag="tokens_forwarded")

        @sp.entrypoint
        def propose_payout(self, candidate):
            sp.cast(candidate, sp.address)
            by_admin = self.signer_()
            current = sp.to_address(sp.implicit_account(self.data.payout))
            assert candidate != current, "SAME_WALLET"
            assert self.open_(self.data.payout_approved).is_none(), "APPROVED"
            r = self.vote_(sp.record(
                votes=self.data.payout_votes,
                by_admin=by_admin,
                candidate=sp.Some(candidate),
            ))
            self.data.payout_votes = r.votes
            if r.agree:
                self.data.payout_approved = self.approval_(candidate)
                # The two votes are used up by the approval: once it lapses,
                # a change needs fresh votes.
                self.data.payout_votes = sp.record(by_admin=None, by_guardian=None)
            sp.emit(sp.record(candidate=candidate, by_admin=by_admin, approved=r.agree),
                    tag="payout_vote")

        @sp.entrypoint
        def cancel_payout(self):
            by_admin = self.signer_()
            assert self.open_(self.data.payout_approved).is_none(), "APPROVED"
            r = self.vote_(sp.record(
                votes=self.data.payout_votes,
                by_admin=by_admin,
                candidate=None,
            ))
            self.data.payout_votes = r.votes
            sp.emit(by_admin, tag="payout_objection")

        @sp.entrypoint
        def accept_payout(self, key):
            sp.cast(key, sp.key)
            assert sp.amount == sp.mutez(0), "NO_TEZ"
            wallet = sp.hash_key(key)
            # Only a plain wallet, signing for itself, can become the payout wallet.
            assert sp.sender == sp.to_address(sp.implicit_account(wallet)), "NOT_YOUR_KEY"
            approved = self.open_(self.data.payout_approved) == sp.Some(sp.sender)
            alone = self.ready_alone_(
                sp.record(votes=self.data.payout_votes, candidate=sp.sender)
            )
            assert approved or alone, "NOT_READY"
            self.data.payout = wallet
            self.data.payout_votes = sp.record(by_admin=None, by_guardian=None)
            self.data.payout_approved = None
            sp.emit(wallet, tag="payout_changed")
