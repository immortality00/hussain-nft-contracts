# Review brief

The same brief goes to every reviewer, human or AI. The findings and what was done about each are
recorded in [SECURITY.md](../../SECURITY.md).

## What you are reviewing

Three Tezos contracts, written in SmartPy 0.25.2 (Ushuaia protocol). They sell a photographer's
artworks directly to collectors.

- `contracts/collection.py`: the permanent FA2 token contract, one token id per artwork with N
  copies per edition, a floor price per artwork, unique metadata links and a history log. It uses
  SmartPy's FA2 library (`main.Fungible`, `main.OnchainviewBalanceOf`). `contracts/fa2_no_tez.py`
  holds the library's transfer, update_operators, balance_of and burn entry points, each with an
  added tez refusal; burn is owner-only.
- **A limit per wallet** (new in this version, Round 5): each listing on the sale contract sets
  `max_per_wallet`. `buy` counts every copy the buyer (the direct caller, `sender`) has bought of
  the artwork, over all its purchases, in the `bought` big map, and refuses a purchase that would
  pass the limit (`WALLET_LIMIT`). The per-purchase limit is gone. Only `sale.py` and the `sale`
  record in `types.py` changed since Round 4: the collection and payout contracts compile
  byte-for-byte to the deployed v2.
- **Commercial rights** (since Round 4): a 1/1 can be registered with a commercial floor.
  A minter calls `add_commercial_rights` to set the artwork's commercial rights mark for the
  wallet holding the copy, paying at least that floor. The mark belongs to the token and is never
  cleared. The sale contract sells the rights with the copy (`buy` with `commercial`) or later to
  whoever holds it (`buy_commercial_rights`), at a commercial price the admin sets or removes.
- `contracts/control.py`: the admin and guardian wallets and the one rule for every change of
  admin, guardian, minter or payout wallet. Used by all three contracts.
- `contracts/minters.py`: the collection's minter list.
- `contracts/payout.py`: the permanent contract that receives every sale and royalty and passes
  it on to the payout wallet.
- `contracts/sale.py`: the replaceable fixed-price minter.
- `contracts/types.py`: shared types.
- The tests are in `tests/`; `run_tests.py` runs them all.

## What must hold

1. Nobody can mint past an edition's cap or after its end time, through any minter, ever.
   Burning never reopens an edition.
2. An artwork's metadata never changes after registration. Its link is exactly `ipfs://` and the
   file's raw CIDv1 (`bafkrei…`), so a file has one link, and the same link is never registered
   twice, even after the first is retired. The contracts' own metadata never changes after
   deployment.
3. Nobody but a token's owner, or an operator the owner chose, can move it. Only the owner can
   burn it. No copy can be minted or transferred to the collection, the payout contract, or an
   address carrying an entrypoint.
4. A buyer pays exactly price × quantity, or the purchase fails. No copy is ever minted, by any
   minter, for less than its artwork's floor: the collection checks it and sends the payment on
   to the payout contract, which sends it to the payout wallet, in the same operation. No
   contract ever holds tez.
5. A change of admin, guardian, minter or payout wallet happens only when both wallets voted for
   the same address, or when one wallet voted for it 48 hours ago and the other wallet has no vote
   that counts. Each wallet can only change its own vote. A change both wallets voted for uses up
   both votes, can't be cancelled or replaced, and lapses 7 days later; a vote counts 9 days;
   completing an admin or guardian change voids every older vote and open approval. The guardian can never register, list, price, resume
   sales or touch a token.
6. Rights follow `sender`, never `source`: a contract called by a wallet never acts with its
   rights.
7. One stolen wallet can't take sold tokens, sell below a floor, or redirect money; the other
   wallet can block anything it starts; and it can't stop or redirect a change both wallets
   voted for.
8. The payout contract's `default` refuses no payment, from any payer and of any amount (an
   operation still needs enough gas, like any other).
9. No entry point can be locked by unbounded data or gas.
10. The commercial rights mark is set only on a 1/1 registered with a commercial floor, only for
    the wallet holding its copy (never before the copy exists), only when paid at least that
    floor, by any minter, the payment going on to the payout contract in the same operation, and
    only once. Nothing clears it, and it stays with the token through every transfer. A buyer
    pays exactly the copy's price plus the commercial price, or later exactly the commercial
    price, or the purchase fails. Only the admin sets or removes a commercial price, never below
    the commercial floor.
11. No wallet that calls `buy` can buy, over all its purchases of an artwork on this sale
    contract, more copies than the listing's `max_per_wallet` at the time of each purchase,
    whoever receives them. A refused purchase counts nothing. What a wallet holds, sends or
    receives changes no count, and changing a listing, or removing it and listing again, keeps
    the counts. (A person with several wallets, or calling through contracts, is not stopped:
    each address has its own count. That is accepted.)

## Checklist

OpenTezos "Avoiding flaws" (all 14): opentezos.com/smart-contracts/avoiding-flaws, and
docs.tezos.com/developing/security. Also look for:
- type or layout mismatches between the sale's `mint` and `add_commercial_rights` calls or
  `edition` view and the collection;
- the order of the two operations `buy` sends with commercial rights (the mint, then the mark);
- any way for one wallet to make a change count as both wallets' vote, or to complete a stale,
  expired or objected-to one;
- a 0-tez transfer to an implicit account;
- mutez overflow;
- timestamp edge cases (equal to start or end);
- option handling;
- the FA2 standard (TZIP-12) and how indexers read token metadata (the off-chain view precedence);
- anything in SmartPy 0.25's compilation that differs from what the source suggests;
- the `bought` big map: its key layout, who pays for its growth, and any path to a mint through
  the sale contract that skips or undercounts it (the commercial path included).

## What to send back

A list of findings. For each one:
- **severity:** critical, high, medium, low or note;
- **file and line;**
- **what goes wrong and how to trigger it**, a SmartPy scenario if you can;
- **the fix.**

Say plainly if you find nothing at a severity level. Do not pad the list.
