# Review brief

The same brief goes to every reviewer, human or AI. The findings and what was done about each are
recorded in [SECURITY.md](../../SECURITY.md).

## What you are reviewing

Four Tezos contracts, written in SmartPy 0.25.3 (Ushuaia protocol). They sell a photographer's
artworks directly to collectors, for real money.

**This is the last review before mainnet, on the whole code.** The collection and the payout
contract are permanent: once deployed, nobody can change them, so a mistake in `collection.py`,
`payout.py`, `control.py`, `minters.py`, `fa2_no_tez.py` or `types.py` can never be fixed. The sale
and offers contracts can be replaced. Everything runs on Shadownet first.

**Read every file in `contracts/` from its first line to its last**, then the tests and `deploy/`.
Start your answer with a table: each file you opened, its number of lines, and whether you read all
of it. If you could not open or finish a file, say which, before anything else.

Earlier rounds are in SECURITY.md, with what was fixed and what was kept on purpose and why. No
need to report those again, unless you think a reason given there is wrong: then say why.

- `contracts/collection.py`: the permanent FA2 token contract, one token id per artwork with N
  copies per edition, a floor price per artwork, unique metadata links and a history log. It
  uses SmartPy's FA2 library (`main.Fungible`; its optional `get_balance_of` view is left out,
  so the contract fits in one operation). `contracts/fa2_no_tez.py` holds the library's
  transfer, update_operators, balance_of and burn entry points, each with an added tez refusal;
  burn is owner-only.
- **Copies held from registration, and buying from the collection** (since Round 6). Before it,
  an artwork was registered with no copy and every copy was minted at purchase by the sale
  contract's internal call, so a registered artwork showed nowhere until it sold, and objkt
  never recorded a copy minted that way (measured on mainnet: objkt records no internal mint
  into an existing token since 2024-02-20). Now `register` creates the copies, held by the
  collection's own address (`ledger[(collection, token_id)]`): a 1/1's copy, a limited edition's
  cap, an open edition's one. A collector calls the collection's `buy(seller, token_id,
  quantity, recipient, commercial)`: `seller` must be in `minters`; it hands held copies over
  with an internal call to its own FA2 `transfer`, creates copies only for an open edition once
  its held copy is gone, checks the payment against the floors, sends it to the payout contract,
  then calls `seller.record(purchase)`, where the sale contract checks its listing, the exact
  amount and the limit per wallet. `mint` is gone. `retire` (only while nothing has sold) and
  the new `close` destroy the held copies. The edition record gained `sold` and `closed`. The
  collection emits `bought` for every purchase, whichever sale contract is named.
  `add_commercial_rights` now also refuses the collection itself as holder.
- **Offers** (`contracts/offers.py`, new in Round 7). A replaceable minter
  beside the sale. A wallet offers tez for one copy of an artwork, listed or not, at least its
  floor, for at most 31 days; the tez waits in this contract. The admin accepts for a copy the
  collection holds (`accept_held`: this contract calls the collection's `buy` naming itself as
  `seller`, and its `record` accepts only that purchase, through `accepting`). A holder accepts for
  their own copy (`accept`: the collection's `transfer`, with this contract as their operator, then
  the recorded royalty to the payout contract and the rest to the holder). The maker withdraws at
  any time, the admin declines, anyone returns an expired one. Payments out go through a private
  helper called as a statement: SmartPy 0.25 drops its operations when it is called inside an
  expression. Only a wallet calling directly can make an offer: `offer` checks `sender == source`,
  which refuses any contract in between and gives the source no right. (`IS_IMPLICIT_ACCOUNT` would
  also refuse the `tza` wallets that protocol Vienna adds, expected in February 2027. On its test
  network a `tza` wallet calling directly has sender = source, and can always be paid.)
- **The payout contract gained `forward_fa12` and `forward_fa2`** (new in Round 7): either
  wallet sends the tokens the contract holds on to the payout wallet, and only there. Everything
  else in it is as deployed since v2.
- **A limit per wallet** (since Round 5): each listing on the sale contract sets `max_per_wallet`.
  `record` counts every copy the buyer (the direct caller of the collection's `buy`, `sender`
  there) has bought of the artwork, over all its purchases, in the `bought` big map, and refuses a
  purchase that would pass the limit (`WALLET_LIMIT`).
- **Commercial rights** (since Round 4): a 1/1 can be registered with a commercial floor. The
  mark is set with the copy (`buy` with `commercial`), or later a minter calls
  `add_commercial_rights` for the wallet holding the copy, paying at least that floor. The mark
  belongs to the token and is never cleared. The sale contract prices the rights with the copy
  (`record`) or later for whoever holds it (`buy_commercial_rights`), at a commercial price the
  admin sets or removes.
- `contracts/control.py`: the admin and guardian wallets and the one rule for every change of
  admin, guardian, minter or payout wallet. Used by all four contracts.
- `contracts/minters.py`: the collection's minter list: the sale contracts a purchase can name.
- `contracts/payout.py`: the permanent contract that receives every sale and royalty and passes
  it on to the payout wallet.
- `contracts/sale.py`: the replaceable fixed-price listings, with `record`.
- `contracts/types.py`: shared types.
- `deploy/build.py` and `deploy/metadata.py` write the code and the starting storage to deploy,
  with each contract's own TZIP-16 metadata (name, description, logo), fixed at deployment too.
  `deploy/check.py` has a node typecheck them and measures the size, `deploy/verify.py` compares a
  deployed contract with the source, and the payout and collection contracts it names with theirs.
- The tests are in `tests/`; `run_tests.py` runs them all.
- `smartpy/fa2_lib.py`, when this comes as a folder or ZIP, is SmartPy's own FA2 library, for
  reference: the collection builds on its `main.Fungible`.

## What must hold

1. No edition ever has more copies than its cap, and no copy is bought from it after its end time
   or once it is closed, through any sale contract, ever (a sold 1/1's holder can still buy its
   commercial rights: they belong to the copy, not to the sale of copies). Burning never reopens an edition. An
   open edition creates copies only through `buy`, until its end.
2. An artwork's metadata never changes after registration. Its link is exactly `ipfs://` and the
   file's raw CIDv1 (`bafkrei…`), so a file has one link, and the same link is never registered
   twice, even after the first is retired. The contracts' own metadata never changes after
   deployment.
3. Nobody but a token's owner, or an operator the owner chose, can move it. Only the owner can
   burn it. No copy can be bought for or transferred to the collection, the payout contract, or an
   address carrying an entrypoint, nor bought for any sale contract the collection accepts. **The copies the
   collection holds move only to a buyer through `buy`, paid at least their floor, and are
   destroyed only by `retire` (nothing sold) or `close`, both admin only.** No wallet can transfer,
   burn or approve an operator for them, and nothing can give the collection itself the mark.
4. A buyer pays exactly price × quantity, or the purchase fails. No copy is ever sold, through any
   sale contract, for less than its artwork's floor: the collection checks it and sends the
   payment on to the payout contract, which sends it to the payout wallet, in the same operation.
   Any refusal by the sale contract's `record` undoes the whole purchase, the hand-over and any
   copy created included. Only the collection can call `record`. No contract ever holds tez but the
   offers contract, which holds exactly its open offers.
5. A change of admin, guardian, minter or payout wallet happens only when both wallets voted for
   the same address, or when one wallet voted for it 48 hours ago and the other wallet has no vote
   that counts. Each wallet can only change its own vote. A change both wallets voted for uses up
   both votes, can't be cancelled or replaced, and lapses 7 days later; a vote counts 9 days;
   completing an admin or guardian change voids every older vote and open approval. The guardian can never register, list, price, resume
   sales or touch a token.
6. Rights follow `sender`, never `source`: a contract called by a wallet never acts with its
   rights. (`offer` reads `source` only to refuse a contract in between.)
7. One stolen wallet can't take sold tokens, sell below a floor, or redirect money; the other
   wallet can block anything it starts; and it can't stop or redirect a change both wallets
   voted for.
8. The payout contract's `default` refuses no payment, from any payer and of any amount (an
   operation still needs enough gas, like any other).
9. No entry point can be locked by unbounded data or gas.
10. The commercial rights mark is set only on a 1/1 registered with a commercial floor, only with
    its copy's purchase or for the wallet holding the copy (never the collection), only when paid
    at least that floor, the payment going on to the payout contract in the same operation, and
    only once. Nothing clears it, and it stays with the token through every transfer. A buyer
    pays exactly the copy's price plus the commercial price, or later exactly the commercial
    price, or the purchase fails. Only the admin sets or removes a commercial price, never below
    the commercial floor.
11. No wallet that calls the collection's `buy` can buy, over all its purchases of an artwork on this sale
    contract, more copies than the listing's `max_per_wallet` at the time of each purchase,
    whoever receives them. A refused purchase counts nothing. What a wallet holds, sends or
    receives changes no count, and changing a listing, or removing it and listing again, keeps
    the counts. (A person with several wallets, or calling through contracts, is not stopped:
    each address has its own count. That is accepted.)
12. An offer's tez leaves the offers contract only once, and only: back to its maker (withdrawn by
    the maker, declined by the admin, or returned by anyone once expired); into the collection's
    `buy` for one copy that goes to its maker (the admin's `accept_held`); or as a holder's sale
    (`accept`), the artwork's recorded royalty to the payout contract and the rest to the holder,
    for one copy moved from that holder to the maker in the same operation. Nothing can stop an
    offer going back to its maker, a pause included. `record` succeeds only inside `accept_held`,
    for exactly that offer. A royalty is recorded once per artwork, by the admin, at most 25%.

## Checklist

OpenTezos "Avoiding flaws" (all 14): opentezos.com/smart-contracts/avoiding-flaws, and
docs.tezos.com/developing/security. Also look for:
- type or layout mismatches between the collection's `record` call and the sale's `record`, the
  sale's `add_commercial_rights` call or `edition` view and the collection;
- the three operations `buy` sends, in order (the hand-over through the collection's own
  `transfer`, the payment, `record`), and anything that could run between them or reach the held
  copies through the self-call;
- the copies `buy` creates for an open edition and the held copies it hands over, in one purchase;
- any way for one wallet to make a change count as both wallets' vote, or to complete a stale,
  expired or objected-to one;
- a 0-tez transfer to an implicit account;
- mutez overflow;
- timestamp edge cases (equal to start or end);
- option handling;
- the FA2 standard (TZIP-12) and how indexers read token metadata (the off-chain view precedence);
- anything in SmartPy 0.25's compilation that differs from what the source suggests;
- the `bought` big map: its key layout, who pays for its growth, and any path to a purchase that
  skips or undercounts it (the commercial path included);
- the offers contract: any purchase through `record` that isn't its own, any path that pays an
  offer twice, leaves `accepting` set, or keeps tez that belongs to no open offer; the operator a
  holder adds for `accept`; what a hostile token contract can do through `forward_fa12` and
  `forward_fa2`;
- a `seller` in `minters` that is a wallet, a contract without `record`, or a sale contract made for
  another collection;
- what a later protocol could change under the two permanent contracts: new address types (the
  collection refuses a recipient whose packed address isn't 28 bytes, which `tza` addresses are),
  gas and storage prices, or an instruction whose meaning changes;
- the starting storage `deploy/` builds: a wrong or missing field there is as permanent as the code.

## What to send back

A list of findings. For each one:
- **severity:** critical, high, medium, low or note;
- **file and line;**
- **what goes wrong and how to trigger it**, a SmartPy scenario if you can;
- **the fix.**

Say plainly if you find nothing at a severity level. Do not pad the list.
