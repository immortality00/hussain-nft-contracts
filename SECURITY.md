# Security

## Reporting a flaw

Report a vulnerability privately through this repository's **Security** tab → **Report a
vulnerability**. Please don't open a public issue for anything that could put collectors at risk.

## How the contracts are kept safe

- **No key on any server.** Every deployment and admin action is signed in a wallet in a
  browser. Nothing in this repository or on hussain.art holds a key.
- **Buying never asks a collector for a token approval or a message signature.** It is one
  transaction at the exact price.
- **No upgradeability.** The collection and payout contracts never change. A new sale, offers or
  auction contract can only be added as a minter.
- **Only the offers contract holds tez, and only its open offers.** An offer is made by a wallet,
  never a contract, so its tez can always go back. It leaves only to its maker (withdrawn,
  declined, or returned by anyone once expired), into the collection's `buy` when the admin accepts
  it for a held copy, or as a holder's sale when a holder accepts it (the artwork's royalty to the
  payout contract, the rest to the holder). Withdrawing, declining and returning work while sales
  are paused. No entry point takes an offer's tez anywhere else.
- **Two wallets, one rule.** Changing an admin, a guardian, a minter or the payout wallet needs
  both wallets' votes for the same address, or one wallet's vote and 48 hours in which the other
  wallet can object. Each wallet can only change its own vote. Every vote emits an event, and
  hussain.art alerts the owner on each one.
- **hussain.art's part is built.** Every 2 minutes the site reads the contracts' events and,
  once their block is final, alerts the owner by push and email: each vote, objection, new wallet or
  minter and pause or resume of all sales on its own, every artwork change and sale in one summary
  per check (since 2026-12-02). It shows only what it registered and wrote itself (the rules below).
- **Unsold copies are held by the permanent collection itself, from registration.** No wallet,
  the admin's included, can move one: they leave only through a purchase (`buy`), or are
  destroyed by `retire` (nothing sold yet) or `close` (the edition ends at what has sold).
- **A floor price per artwork, fixed at registration and enforced by the permanent collection on
  every purchase**, whichever sale contract is named. The payment always goes on to the payout
  contract in the same operation.
- **Commercial rights the same way.** A 1/1's commercial floor is fixed at registration, and the
  permanent collection sets the commercial rights mark only with the copy's purchase or for the
  wallet holding the copy, only when paid at least that floor (sent on to the payout contract in
  the same operation), and only once. Nothing clears it.

## What a stolen wallet can and can't do

**The admin wallet alone** can, at once:
- list and reprice unsold copies, never below each artwork's floor, with the money still going to
  the payout wallet;
- set or remove a 1/1's commercial price, never below its commercial floor, the money still going
  to the payout wallet, and only the copy's holder (or, with the copy, its recipient) can buy the
  rights;
- register new artworks, never with metadata already registered;
- add history records, pause or remove listings, pause all sales, retire an artwork nothing has
  sold of (its link stays used, so its metadata can never come back with lower floors), or close
  an edition: either destroys the copies the collection still holds, and takes nothing from a
  collector;
- accept an offer for a copy the collection holds (never below its floor, the money going to the
  payout wallet), decline offers (their tez goes back to their makers), and record an artwork's
  royalty for offers, once, at most 25%: a thief could record a wrong one, lower or higher than its
  metadata promises, for an artwork that has none yet. It decides only how a holder's accepted offer
  is shared between the holder and the payout wallet;
- vote for a new admin, guardian, minter or payout wallet, which is ready after 48 hours unless
  the guardian objects. Even a sale contract added that way can't sell a copy for less than its
  floor, and the payment still goes to the payout wallet.

**The guardian wallet alone** can vote or object, pause all sales and offers, remove a minter,
and pass on tokens the payout contract holds (to the payout wallet only).

**Neither can** take a copy, sold or held, lower a floor, sell a copy for less than its floor,
raise a cap,
change metadata, add the commercial rights mark below its floor or for a wallet that doesn't hold
the copy, clear the mark, send money anywhere but the payout wallet, or undo or redirect a change
both wallets voted for. With both wallets in
hand, the owner replaces a stolen one at once, and the thief can't stop it: vote for the new
wallet with both, then accept with the new one.

## Known limits

- **A wallet stolen while the other is lost is a stalemate.** The thief objects to the owner's
  changes and the owner objects to the thief's, and objections, like votes, must be renewed every
  9 days. Art and money stay safe, but the contracts can't be handed over again; the way out is a
  new collection contract. No two-wallet design can avoid this. A paper copy of each wallet's
  recovery phrase, kept apart, does: a wallet is then never lost.
- **A thief with one wallet's key can repeat instant nuisances until that wallet is replaced**
  (with both wallets, at once): pausing all sales, removing the sale contract as a minter (both
  wallets' votes bring it back at once), or, with the admin key, listing at the floor and
  resuming sales the guardian paused. The guardian's lasting stop is removing **every** minter,
  the sale contract and the offers contract: no held copy can then be sold and no new one created,
  and one wallet alone can't add a minter back in less than 48 hours. (A collector can still accept
  an offer for their own copy, which needs no minter.) With only the sale contract removed, a stolen
  admin key could still sell held copies, at no less than their floors, by accepting offers.
- **Completing an admin or guardian change voids every other open vote and approval**, on every
  kind of change, even one both wallets approved. The wallets vote again for anything still
  wanted. This keeps a decision from outliving the wallets that made it.
- **A thief with the admin wallet can register a counterfeit** under a different metadata link (a
  link ever registered is refused, even after its artwork is retired, and a link must be the
  file's raw CIDv1, so a file has one link; but a copy of the file with any change has a new
  one) and sell it, the money going to the owner's payout wallet. hussain.art shows only the artworks it registered itself and alerts on every
  registration; the owner then replaces the admin wallet with both wallets.
- **A thief with the admin wallet can add history records**, which can never be removed: up to 500
  bytes of text and an `ipfs://` or `https://` link each. hussain.art shows only the records
  it wrote itself, as plain text.
- **Keep a little tez in the payout wallet, from before deployment on.** If it is ever emptied,
  Tezos deletes the account, and the next payment pays about 0.064 tez to create it again: a
  payer whose operation doesn't allow that storage, or can't pay it, fails, which could stop a
  purchase or a marketplace's royalty payment. Nothing in the payout contract refuses a payment,
  but like any operation one still needs enough gas. hussain.art alerts the owner when the payout
  wallet, the admin wallet or the guardian holds under 1 tez.
- **An offer can go back to a maker who has emptied their wallet since.** Returning the tez creates
  that account again, so whoever declines or returns the offer pays about 0.064 tez, and their
  operation must allow that storage (wallets work it out themselves). The tez is never stuck.
- **The admin of each contract is separate.** Changing wallets means changing all four
  contracts; hussain.art does it in one signature per wallet.
- **Fixed-price sales are first come, first served.** A bot can buy as fast as anyone, up to the
  listing's limit per wallet (OpenTezos flaw 6). This is accepted for fixed-price editions.
- **The limit per wallet counts addresses, not people.** One person with several wallets buys up
  to the limit with each. The count follows the direct caller (`sender`, never `source`), so a
  purchase made through a contract counts against that contract, and everyone using a shared one
  shares its count (`test_flaws`). No contract can tell people apart.
- **The counts belong to the sale contract.** A replacement sale starts every count at zero, and
  an old sale left as a minter can still be named in purchases, on its own rules: removing it as a
  minter is part of every replacement (README, step 6). A sale contract voted in by a stolen wallet
  could accept purchases without any limit, at no less than the floors, to the payout wallet; the
  other wallet has 48 hours to object.
- **The admin can change a listing's limit at once**, like its price. A stolen admin key could
  raise it; every copy still pays at least its floor to the payout wallet.
- **Each wallet's first purchase of an artwork stores its count**, paid by the buyer with the
  purchase (about 0.017 tez, like a new holder's ledger entry). The counts are never removed.
- **Copies can be burned by their owners only.** A limited edition's copies all exist from
  registration, so burning one never reopens it.
- **A held copy shows the collection as its holder** on explorers and marketplaces until it is
  sold. An open edition keeps one held copy until it sells or the edition is closed; a limited
  edition keeps its unsold copies until they sell or it is closed.
- **The admin closes and retires alone, at once.** A stolen admin key could end editions early or
  retire unsold artworks, destroying the copies the collection holds. It takes nothing from a
  collector, sends no money anywhere, and every close and retire emits an event hussain.art alerts
  on. Two choices were weighed: closing only after an edition's end would leave a limited edition
  without an end impossible to close.
- **Two refusals can't be run in SmartPy's simulator.** A purchase naming a wallet as the sale
  contract fails on-chain (`NO_RECORD`): a Shadownet node answers None to `CONTRACT %record` on a
  wallet (checked 2026-12-15), where the simulator answers Some. A recipient address carrying an
  entrypoint is refused with the FA2 transfer's own check, which the simulator can't build an
  address for. The tests use a voted-in contract without `record`, and the contract addresses.
- **Operators can be approved for a token id before it is registered**, as FA2 allows. An operator
  can move a copy but never burn it.
- **An open edition's end time has no upper limit.** It is the admin's choice at registration.
- **Commercial rights are offered at registration or never.** A 1/1 registered without a
  commercial floor can never have the mark, and an edition can never offer the rights.
- **Any minter can add the mark for a copy's holder** by paying at least the commercial floor
  itself, the money going to the payout wallet, and any sale contract can accept a purchase with
  the rights at no less than the two floors. A minter voted in by a stolen wallet could give a
  holder the rights for that floor; the owner always receives at least the floor.
- **Only the holder can buy the rights after the purchase**, since `buy_commercial_rights` names
  its caller as the holder. A copy held by a contract (a marketplace escrow, a multisig) gets
  them only if that contract makes the call.
- **The mark stays on a burned token.** With no copy left, nobody holds the rights.
- **The commercial rights have their own switch.** Pausing or removing a 1/1's listing, or
  closing its edition, ends the sale of the copy but not of its rights: its holder can still buy
  them while they have a price. Removing the commercial price, or pausing all sales, stops them.
- **Any buyer can name any minter in a purchase.** A minter's `record` is the only check between
  a purchase and the floors, so a minter that makes purchases itself (an auction settling, a claim)
  must check in `record` that the purchase is its own (`purchase.buyer` is itself), or anyone could
  buy through it at the floors. The fixed-price sale contract makes none. The collection announces
  every purchase (`bought`, with the sale contract named), and hussain.art alerts on any naming
  another.
- **Open-edition copies created for a buyer who calls through a contract** (a multisig wallet)
  are written by an internal call, which objkt doesn't record for an existing token (measured on
  mainnet). The copies are the buyer's, and TzKT shows them. A buyer's own wallet calling `buy`
  directly is recorded, as objkt records every mint made by a direct call; held copies handed over
  are transfers, which objkt records either way.
- **A commercial price can outlive its use.** If another minter adds the mark, the sale contract
  keeps that token's commercial price until the admin removes it; buying the rights then fails as
  a whole, and nothing is paid.
- **A copy can still be sent to the sale or offers contract, or to any other address that can
  never move it** (a mistyped one), as FA2 allows. That is its owner's choice, like burning it;
  hussain.art refuses such a recipient. The collection can't: a later auction contract may need to
  hold a copy until its auction ends. Purchases for the collection, the payout contract, any sale
  contract it accepts (its minters) or an address carrying an entrypoint, and transfers to the
  first two or the last, are refused.
- **Marketplaces show only the fixed token metadata.** It says that commercial rights, when
  bought, are recorded on-chain; the mark itself is read from the contract
  (`has_commercial_rights`, or the `edition` view), which is what hussain.art shows.

- **The admin can decline any offer, a collector's copy's included.** Declining only sends the
  offer's tez back to its maker, who can make it again.
- **An expired offer's tez stays in the offers contract until someone returns it.** Anyone can,
  at once and for free beyond the network fee; hussain.art shows its maker "Get your tez back".
- **Protocol Vienna's `tza` wallets** (expected in February 2027) can buy, hold, send, offer and be
  paid like any wallet, and the admin and guardian can move to one. The payout wallet can't: it is
  stored as a key hash, which a `tza` address isn't. A wallet upgraded in place keeps its address.
  The collection refuses a recipient whose packed address isn't 28 bytes; `tza` addresses are 28, and
  an address type with another length, if one ever comes, would be refused.
- **An artwork's royalty for offers is recorded once and never changes**, like its metadata. A
  wrong figure can't be corrected; hussain.art records it in the same approval as the
  registration, from the same field as the metadata.
- **A SmartPy helper that sends tez must be called on its own line.** In the first build of the
  offers contract, `sp.emit(self.close_(offer_id), …)` compiled and ran, but the refund inside
  `close_` never went out: the simulator showed the offer removed and the tez still in the
  contract. Called as a statement, it does. `test_offers` checks every refund reaches its wallet.

## Review record

The brief every reviewer gets is [tezos/review/PROMPT.md](tezos/review/PROMPT.md). There was no
paid audit. The review was the test suite, mutation checks (each safeguard broken on purpose to
prove a test catches it), the OpenTezos flaw list, and several AI models trying to break the
contracts.

### Round 1: Claude Opus, Sonnet and Haiku, on the two-contract version

None found anything critical or high.

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| A stolen admin key can reprice unsold copies to 1 mutez and buy them, or mint an open edition without limit, at once | Medium | all three | A floor price per artwork, fixed at registration and enforced on every listing. Repricing stays instant, as on every marketplace |
| One key, no recovery: after a theft, owner and thief cancel each other for ever | Low / design | Opus, Sonnet | A guardian wallet on every contract and one rule for all changes (`control.py`) |
| Retire and closing a listing were instant and final | Medium | Haiku | `close_sale` replaced by `remove_sale` (relist any time). Retire still needs zero copies minted, and now frees the metadata link |
| Counterfeits: the same metadata could be registered again as a new token | Low–medium | Opus | Each metadata link can be registered once (`uris`) |
| Proposals survived an admin handover | Low | Sonnet | Completing an admin or guardian change voids every older proposal (`epoch`) |
| Proposals never expired | Low | all three | A ready change must be completed within 7 days |
| A copy could be minted to a contract and stuck there for ever | Low / note | Haiku, Opus | `buy` refuses the collection, payout and sale contracts as recipient |
| The history log accepted any link scheme (`javascript:`) | Note | Opus | Only `ipfs://` and `https://` links are accepted |
| An operator (a marketplace) could burn a copy | Note | all three | Burning is owner-only |
| `verify.py` compared only the code | Note | Opus | It also checks the metadata big map and every address the contract was deployed with |
| The deployment files used placeholder addresses | Note | Haiku | Deleted; real deployments are built from real addresses |
| No events on mint, transfer and burn | Note | Sonnet, Haiku | Kept: indexers read balances from the ledger, and `buy` emits `sold` |
| The FA2 library's off-chain views aren't listed in the contract metadata | Note | Haiku | Deliberate: the contract metadata lists no views, so nothing overrides the stored token metadata |
| An open edition can end in the year 9999 | Note | Opus | Accepted; recorded under Known limits |
| Unused helper, unusual class order | Note | Sonnet, Haiku | Removed and reordered |

### Round 2: Claude Opus, on the three-contract version

| Finding | Severity | What was done |
|---|---|---|
| An approval didn't name what it approved: a thief with a copy of one wallet could swap its own address in just before the other wallet's approval | High | Approving is now voting for the same address, and each wallet can only change its own vote (`control.py`). A swapped address never matches the other wallet's vote; the test `swapped_vote` replays the attack on all three contracts |
| A thief with one key could cancel between the owner's separate steps, so even with both wallets the owner couldn't be sure to win | Low | Same fix: nothing the thief does with one key touches the other wallet's vote, and a change both wallets voted for can't be cancelled or replaced |
| Approving again reset the 7-day window, so one wallet could keep a proposal alive | Low | An approved change can't be voted on again; it lapses 7 days after approval, and votes count 9 days |
| `verify.py` only checked that the expected addresses appeared somewhere | Low | It now compares the whole starting storage, every big map entry included, and refuses an admin equal to the guardian |
| "The same metadata is refused" overstated it: only the same link is refused | Note | Wording corrected under Known limits |
| A stolen admin key can add history records that can't be removed | Note | Recorded under Known limits; hussain.art shows only its own records |
| An emptied payout wallet costs each payer about 0.064 tez | Note | Recorded under Known limits |

### Round 3: ChatGPT and Gemini, on the vote version

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| With staggered votes, a change could still be accepted after its approval lapsed, through the later vote alone | High | ChatGPT | An approval now uses up both votes; once it lapses, a change needs fresh votes. Test: `lapses_and_epochs` |
| Any minter could mint below the floor, or keep the payment | High | ChatGPT | The permanent collection now checks every mint against the floors and sends the payment on to the payout contract itself; minters pass the payment with the mint. Tests: `test_floor_on_every_mint` |
| Completing one change voids an approval the two wallets gave another | Medium | ChatGPT | Kept on purpose: a decision never outlives the wallets that made it. Now stated in `control.py`, the README and Known limits, and pinned by a test |
| Either wallet can remove a minter both approved | Medium | ChatGPT | Kept on purpose: it is the emergency stop. A thief who repeats it is stopped by replacing that wallet with both, at once (Known limits) |
| A stolen admin key can resume sales the guardian paused | Medium | ChatGPT | Kept: the guardian's lasting stop is removing the sale contract as a minter, and resumed sales still pay at least the floor to the payout wallet (Known limits) |
| `ipfs://x` and other spellings of the same file were accepted | Low | ChatGPT | Links must now be a base32 CIDv1 (`ipfs://baf…`, 59 characters), so CIDv0 and base36 spellings are refused. Paths remain free; hussain.art builds each link from Pinata's answer |
| "Never fails" depends on the operation having enough gas | Note | ChatGPT | Wording corrected in the README and Known limits. On Shadownet a royalty sent to the payout contract was passed on at once (README, Shadownet test) |
| The collection should add the library's off-chain `token_metadata` view | Medium | Gemini | Not done, on purpose: TZIP-12 lets a contract provide token metadata through the `token_metadata` big map (which TzKT and objkt read) or an off-chain view, and an advertised view takes precedence. Publishing none, and locking the contract metadata, keeps every artwork's metadata in the big map where no one can change it |

### Round 4: Claude Opus, Sonnet and Haiku, ChatGPT and Gemini, on the commercial rights version

The whole code, including Round 3's floor and payment change, which no reviewer had seen. Before
it: each new safeguard broken on purpose, every one caught by a test, and the OpenTezos flaw
list. After it, Opus checked its own fixes in the final code.

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| A recipient carrying an entrypoint (`tz1…%foo`, `KT1…%mint`) passed the recipient checks and became a ledger owner no caller can ever be, stranding a paid copy and its commercial rights | Medium | ChatGPT | `mint` and `transfer` refuse any recipient whose packed address isn't the 28 bytes of a plain one (`BAD_RECIPIENT`). SmartPy's test simulator can't represent such addresses, so this was checked on Shadownet by simulating against the deployed contracts: the v1 collection accepts such a transfer; v2 refuses it, and a mint to one (README, Shadownet test of v2) |
| The same file could be registered again under another link: a trailing `/`, `?`, `#`, a path or other characters, or (Opus, checking the first fix) another CID of the same bytes, dag-pb instead of raw or a last character with its unused bits set | Medium / low | ChatGPT, Sonnet, Haiku, Opus | A link must be exactly `ipfs://` and the file's raw CIDv1 (`bafkrei…`, base32, its last character canonical), which depends on the file's bytes alone. Tests: `test_register` |
| Retiring an unsold artwork freed its exact link: a stolen admin key could re-register it with 1-mutez floors and buy it, getting round the floors fixed at registration | Low | Opus | A link is registered once, ever: `retire` keeps it used. Test: `test_retire` |
| A copy could be transferred to the collection or the payout contract, which can never move it | Low | Haiku, Opus | `transfer` refuses both (`BAD_RECIPIENT`), as `mint` did. Test: `test_transfers_and_operators` |
| The test helper that reads payments from the scenario log counted a payment whose operation failed later | Note | ChatGPT | It now counts only operations that went through. `test_rollback_after_mint` mints, then fails, and the old helper would have counted that payment |
| The `edition` record, which the permanent view returns to every minter, had no pinned layout | Note | Opus | Pinned; the compiled code is unchanged |
| Either wallet can remove a minter both approved | Medium | ChatGPT | Kept, as in Round 3: it is the emergency stop (Known limits) |
| Completing a role change one wallet started voids an approval both wallets gave | Medium | ChatGPT | Kept, as in Round 3: a decision never outlives the wallets that made it; the other wallet objects within the 48 hours (Known limits) |
| Admin and guardian could be the same wallet at deployment | Low / medium | ChatGPT, Sonnet, Haiku | Not possible on-chain: Tezos runs no code at deployment, so a contract can't check its starting storage. `build.py` refuses it, and `verify.py`, required before any deployment is used, checks it |
| One wallet alone can add a minter after 48 hours if the other doesn't object | Medium (design) | Haiku | Kept: the rule since Round 2. Every vote emits an event for alerts, and even such a minter pays at least each copy's floor to the payout wallet |
| A payment can fail when an emptied payout wallet must be created again and the payer's operation doesn't allow that storage | Low | ChatGPT | Known limit reworded: keep the payout wallet funded from before deployment on |
| A commercial price outlives its use if another minter adds the mark | Low | Sonnet | Kept: buying the rights then fails as a whole and nothing is paid (Known limits) |
| Any minter can add the mark for a holder by paying the commercial floor | Note | Haiku | Kept on purpose: never below the floor, always to the payout wallet (Known limits) |
| An objection lapses after 9 days, like any vote | Note | Sonnet | Already under Known limits |
| `balance_of` answering a wallet instead of a contract fails | Note | Haiku | Kept: FA2 sends the answer to a contract |

Gemini found nothing at any severity.

### Round 5: Claude Opus, Sonnet and Haiku, on the limit per wallet

The sale contract's new limit per wallet (`max_per_wallet`, the `bought` big map), with the rest
of the code re-read. The collection and payout contracts compile byte-for-byte to the deployed
v2. Before it: each part of the new rule broken on purpose (no check, the count not stored,
counting the recipient, `<` for `<=`, one per purchase, per purchase only, a zero limit), every
one caught by a test. Opus traced the compiled `buy` against the source and broke the rule nine
more ways; each was caught.

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| The v2 sale, still a minter, would go on selling with no limit per wallet | High (deployment) / note | Haiku, Opus | README step 6: replacing a sale removes the old one as a minter, then the minter list is checked. Known limits: "The counts belong to the sale contract" |
| A replacement sale contract starts every count at zero | Low / note | Haiku, Sonnet | Kept: the limit belongs to the replaceable sale, so the permanent collection is unchanged (Known limits) |
| A buyer pays the storage of its count, which is never freed | Low / note | Sonnet, Haiku, Opus | Kept: about 0.017 tez on a wallet's first purchase of an artwork, paid by that buyer only (Known limits). hussain.art's cart estimate counts it |
| The limit is checked before other refusals, so a wallet at its limit sees `WALLET_LIMIT` for a sold-out or wrongly paid purchase | Low / note | Sonnet, Opus | Kept: nothing is accepted or counted. hussain.art's words for it don't say the artwork is still for sale |
| Everyone buying through one shared contract shares its count | Note | Sonnet | Kept: the count follows `sender` (Known limits, `test_flaws`) |
| SECURITY.md still described a per-purchase limit | Low | Haiku | Rewritten |
| Untested: a refusal from the collection after the count is written, refusals before it, the rights path at the limit, a huge quantity, the `bought` key layout and the `sale_set` and `sold` event types hussain.art reads by name | Low / note | Haiku, Sonnet, Opus | Tests: `test_wallet_limit_refusals`, the commercial case at the limit, and `test_interface` pinning the map's key and both events |

### Round 6: Claude Opus, Sonnet and Haiku, on held copies and buying from the collection

The collection now creates an artwork's copies at registration, held by its own address, and a
collector buys from the collection (`buy`), which hands held copies over with an internal call to its
own FA2 `transfer`, creates copies only for an open edition once its held copy is gone, checks the
floors, pays the payout contract and asks the named sale contract to `record` the purchase. `mint` is
gone; `retire` and the new `close` destroy held copies. Why: v1–v3 registered an artwork with no copy
and minted each copy inside the sale contract's call, so a registered artwork showed nowhere before
its first sale, and objkt records no copy another contract mints into an existing token (measured on
mainnet, 2026-12-14/15: 0 of 83 such mints since 2024-02-20, against every mint made by a direct call
to the collection and every transfer of a processed token). The FA2 library's optional
`get_balance_of` view was dropped so the collection fits in one operation (29,935 of 32,768 bytes).
Before the review: each new safeguard broken on purpose, 26 ways; 25 were caught by a test. The one
left (removing `HAS_COMMERCIAL_RIGHTS` from `buy`) can't be reached: an unsold 1/1 can never carry
the mark, since `add_commercial_rights` refuses the collection as holder, and a sold one can't be
bought again. It stays as a second guard.

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| A sold 1/1's commercial rights can still be bought after its edition is closed | Medium | Haiku | Kept on purpose: closing ends the sale of copies; the rights belong to the copy, and removing their price stops them. Stated in README, Known limits and invariant 1; tested |
| Pausing or removing one listing doesn't stop the rights | Low | Haiku | Kept as in v2 and v3, now stated (Known limits: "The commercial rights have their own switch"); tested |
| A contract calling `buy` twice in one execution reads the held copies before the first hand-over runs | Low | Sonnet | Not so: Tezos runs the operations a call emits before the next call (depth first, since Florence), so the second purchase sees the first hand-over. `test_two_purchases_in_one_execution` proves it: with one copy left, the second purchase is refused (`EDITION_FULL`) and the whole call undone |
| A copy can be bought for another sale contract the collection accepts, which could never move it | Note | Sonnet | Fixed: `buy` refuses every minter as recipient, not only the named one. Tested, and the old check fails that test |
| A wallet voted in as a minter can add the mark for a holder at the commercial floor | Low | Haiku | Kept: already under Known limits; it can't be named in a purchase (it has no `record` entry point) |
| A payout wallet that refused tez would stop every purchase | Note | Sonnet | Can't happen: the payout contract stores the wallet as a key hash, an implicit account, which never refuses tez |
| Copies an open edition creates inside `buy` are ledger changes with no transfer call | Note | Sonnet | Expected: indexers read the ledger's changes. objkt records a mint made in a direct call to the collection; checked again on Shadownet before mainnet |
| `add_history` accepts a retired artwork | Note | Haiku | Kept: harmless, and hussain.art shows only the records it wrote |
| Untested: close then retire, rights after close, a paused listing and rights | Note | Sonnet, Haiku | Tests added |
| A purchase through any sale contract but the watched one emits nothing a watcher reads (and the mark set with the copy skips `commercial_rights_added`) | Low | Opus | Fixed: the collection emits `bought` for every purchase (sale contract, buyer, recipient, copies, copies created, commercial rights, payment), pinned in `test_interface`; hussain.art alerts on one naming any other sale contract. 206 bytes; the collection is now 29,935 of 32,768 |
| Anyone can name any minter, so a future minter that makes purchases itself is open to anyone through `record` | Note | Opus | Rule stated in `minters.py`, the README (step 5) and Known limits: such a minter checks in `record` that the purchase is its own |
| Open-edition copies created for a buyer calling through a contract are internal mints objkt doesn't record | Note | Opus | Known limits. A wallet's direct purchase is recorded (objkt records direct-call mints into an existing token, e.g. mederu MOD's `buy` on mainnet); checked again on Shadownet before mainnet |
| hussain.art reads `minted` for copies left, so every new edition would read Sold out; it never reads `closed` | Note | Opus | The site's switch to v4 reads `sold` and `closed` (NFT2d) |
Opus also traced the compiled code: `buy`'s three operations run as hand-over, payment, then `record`;
`record`'s type and the `edition` view match the sale's exactly; nothing ever credits the collection;
`burn_held_` is a lambda using `SELF_ADDRESS`, which Michelson allows there; supply always equals the
sum of balances.

### Round 7: Claude Opus, Sonnet and Haiku, ChatGPT and Gemini, on the whole code before mainnet

The last round before mainnet, on every file: new to a review were the offers contract, the payout
contract's token forwarding, `offer`'s `sender == source` check (in place of `IS_IMPLICIT_ACCOUNT`,
which would refuse protocol Vienna's `tza` wallets) and the metadata each contract is deployed with.
**Nothing critical or high was found, and nothing medium in a contract.** The Claude reviewers read it
first; `register`'s link check is the one thing their findings changed in what a contract does. ChatGPT
and Gemini then read the final code to the end, SmartPy's FA2 library included, and found nothing to
change in a contract. ChatGPT also compiled it and ran the tests itself; its findings, none above
medium, are in the tools that build and check a deployment.

Before it: each safeguard broken on purpose, 36 ways, in the new code. 8 got past the first tests, all
in the offers contract: the seven checks in `record`, and `return_expired` refusing tez.
`test_offers_record` was written for `record` (a stand-in collection that reports a purchase with one
detail changed: the buyer, token, recipient, quantity, commercial rights, price, or tez attached) and
`test_offers` gained the other; every one is now caught. After it: 12 more, for the fixes below and the
deployment's metadata, then 33 in the deployment tools and that metadata after ChatGPT's findings, all
caught.

Opus wrote its own interpreter for the compiled Michelson, apart from SmartPy, and a model of the
brief's twelve rules, and compared the two: 1,515 exact calls on every entry point, about 22,500
random groups of calls (contracts that call back when paid among them) and 200,000 random voting
steps. No difference was the contracts' fault. It then changed every check, comparison and number in
the compiled code, one at a time, 334 ways: its calls caught 298, another check still refused 4, and
32 made no difference anyone can reach. After the fixes, the same calls (1,542 with the new link
rule) and fresh random runs passed on the final build, whose compiled code differs from the one it
read only in `register`'s link check.

SmartPy 0.25.3 (the only change to the compiler since v5: a coverage report; it builds the four
contracts byte for byte as 0.25.2 did) shows which contract lines the tests reach: every
one but four that nothing can reach (the FA2 library's refusals for other transfer policies, and its
answer to a supply lower than the copies it counts), once the guardian's own objection, until then
only tested being refused, was tested going through.

| Finding | Severity | Found by | What was done |
|---|---|---|---|
| `register` accepted a link whose character after `bafkrei` isn't a to h. That character ends the hash's length, 32 bytes; any other declares 33 to 35, so the link leads to no file and the artwork's metadata would be broken for good. Only the admin registers, and hussain.art works the link out from the file's bytes, so it took a typo or another tool | Low | Sonnet | Fixed in the permanent collection: a to h only. `test_register` |
| With only the sale contract removed as a minter, a stolen admin key could still sell held copies, at no less than their floors, by accepting offers | Low (this document) | Sonnet | The guardian's lasting stop is removing every minter: Known limits, README step 7 |
| Removing every minter still lets a collector accept an offer for their own copy | Note (this document) | Opus | Said so in Known limits: that sale is the collector's, with the royalty paid. Nothing the collection holds can be sold |
| A thief with the admin key can record a royalty for offers higher than an artwork's metadata promises, not only a lower one, when the artwork has none yet: a holder accepting an offer gets less, the difference going to the payout wallet | Note (this document) | Opus | Reworded above. hussain.art records it in the registration's own approval, so an artwork minted there is never without one |
| `verify.py` didn't check that a contract was deployed empty: tez sent with the deployment could never leave | Note | Sonnet | It checks it |
| `verify.py` didn't notice a delegate set with the deployment, which nothing could ever change | Note | Opus | It refuses one |
| `verify.py` compared a deployment with its build only, so a mistyped payout address in the permanent collection, typed the same way in both, would pass and every sale would go to another contract for good | Note | Sonnet | It follows the payout and collection contracts a deployment names, and checks them against this deployment's own builds. Tried on Shadownet, with a wrong contract too |
| A later minter must not trust a list of balances because the collection sent it: anyone can have `balance_of` send one | Note | Sonnet | Rule added to `minters.py` |
| Nothing checks again, when a new admin or guardian takes over, that it doesn't hold the other role | Low | Haiku | It can't: taking one role voids every vote and approval on the other. Tested now on all four contracts (`never_both`) |
| `offer_accepted` names the collection as seller, and no royalty, when the admin accepts an offer | Low | Haiku | Kept: the copy was the collection's, and the whole amount goes to the payout contract, like any purchase |
| `decline` and `return_expired` take lists of any length | Note | Haiku | Kept: only the caller pays for a long one, and nothing shared is read through |
| A copy can be sent to the sale or offers contract, which can never move it | Note | Haiku | Kept, with the reason under Known limits: a later auction contract may need to hold a copy. hussain.art refuses both as recipients (it didn't refuse the offers contract until now) |
| A comment said the minter list includes the admin and the guardian | Low | Haiku | Reworded |
| Returning an offer to a maker who has emptied their wallet pays about 0.064 tez to create that account again, and the operation must allow the storage | Note (this document) | Gemini | Added to Known limits. The contract refuses nothing here, and the tez always goes back |
| A burned balance stays in the ledger as 0 instead of being removed | Note | Gemini | Kept: SmartPy's library does the same on every transfer, and every check reads a missing entry and a 0 alike |
| `build.py` refuses tz4 wallets, which the contracts would accept | Note | Gemini | Kept: the wallets here are tz1, and the refusal catches a mistyped address |
| `verify.py` ended as a success when a contract it follows had no build to compare with: it only printed "NOT CHECKED" | Medium (deployment tools) | ChatGPT | It succeeds only when every contract was checked. `test_deploy_tools` |
| `verify.py` checked each address once: one address given as both the payout and the collection contract passed, and two contracts could name different payout contracts | Medium (deployment tools) | ChatGPT | Each contract is checked as what it is named, and every contract must name the same ones. It can also run before a contract is deployed, on the contracts its build names. `test_deploy_tools` |
| `build.py` looked only at an address's first letters, and `verify.py` ignored an entry point after an address read from storage | Medium (deployment tools) | ChatGPT | An address must be plain, every letter right (`deploy/addresses.py`). A node refuses a mistyped one too, so none could have been deployed |
| `check.py` measured the operation without its signature, and had a node typecheck the code but not the starting storage | Low (deployment tools) | ChatGPT | It does both now. Signed, the collection's deployment is 30,218 of 32,768 bytes |
| `verify.py` read at most 10,000 entries of a starting big map without noticing more, and one of its checks was an `assert`, which Python can run without | Low (deployment tools) | ChatGPT | It stops in both cases. A starting big map here has two entries at most |
| `test_metadata` compared the permanent statement with the very constant it is written from, so a changed word passed | Low (tests) | ChatGPT | The whole text each mainnet contract stores is pinned by its hash |
| The README's deployment commands mixed two versions | Note | ChatGPT | Rewritten |
| `logo.png` was missing from the copy it read, so `test_metadata` failed there | Note | ChatGPT | Only from that copy: it is in the repository, and the test works its link out again from the file |
| Some rules hold under conditions: an exact price depends on the sale contract named, the two wallets on acting within 48 hours, a long list on the gas its caller pays, an offer's royalty on being recorded as the metadata says | Note | ChatGPT | All four are stated above. The floors, and the payment to the payout contract, hold whichever sale contract is named |
| It advises a professional audit before mainnet | Note | ChatGPT | The owner's choice since the start is no paid audit (above) |
