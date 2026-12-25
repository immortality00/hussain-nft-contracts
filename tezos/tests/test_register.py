"""Registering artworks (their copies, floor, unique metadata), retiring a mistaken
one, closing an edition, and the history log."""

import smartpy as sp

from deploy.metadata import utf8
from tests.setup import (
    CID, DAY, DELAY, T0, at, balance, buy, deploy, give, held, ipfs, list_for_sale, register, some,
)

NOW = T0 + DELAY


def try_register(env, uri=None, cap=None, mint_end=None, floor=1, sender=None, **kwargs):
    env.collection.register(
        metadata_uri=uri if uri is not None else ipfs(99),
        cap=some(cap),
        mint_end=some(None if mint_end is None else at(mint_end)),
        floor=sp.mutez(floor),
        commercial_floor=None,
        _sender=sender or env.acc.admin,
        _now=at(NOW),
        **kwargs,
    )


@sp.add_test()
def test_register():
    sc = sp.test_scenario("register")
    env = deploy(sc)
    c = env.collection

    sc.h2("Ids are assigned in order and the metadata is stored as given")
    a = register(env, cap=1, floor=5_000_000)
    b = register(env, cap=None, mint_end=NOW + 10)
    sc.verify(c.data.next_token_id == 2)
    sc.verify(c.data.token_metadata[a].token_info[""] == ipfs(a))
    sc.verify(c.data.editions[a].floor == sp.mutez(5_000_000))
    sc.verify(c.data.editions[b].cap == None)
    sc.verify(c.data.editions[b].mint_end == sp.Some(at(NOW + 10)))
    sc.verify(c.data.uris[ipfs(a)] == a)

    sc.h2("Its copies exist from registration, held by the collection")
    limited = register(env, cap=40)
    for token_id, copies in ((a, 1), (b, 1), (limited, 40)):
        sc.verify(c.data.supply[token_id] == copies)
        sc.verify(held(c, token_id) == copies)
        sc.verify(c.data.editions[token_id].minted == copies)
        sc.verify(c.data.editions[token_id].sold == 0)
        sc.verify(~c.data.editions[token_id].closed)

    sc.h2("Refused registrations")
    try_register(env, sender=env.acc.stranger, cap=1, _valid=False, _exception="NOT_ADMIN")
    try_register(env, sender=env.acc.guardian, cap=1, _valid=False, _exception="NOT_ADMIN")
    try_register(env, cap=1, floor=0, _valid=False, _exception="FLOOR_ZERO")
    try_register(env, uri=ipfs(a), cap=1, _valid=False, _exception="URI_USED")
    try_register(env, cap=1, _amount=sp.mutez(1), _valid=False, _exception="NO_TEZ")
    try_register(env, cap=0, _valid=False, _exception="CAP_ZERO")
    try_register(env, cap=None, _valid=False, _exception="OPEN_EDITION_NEEDS_END")
    try_register(env, cap=5, mint_end=NOW, _valid=False, _exception="END_IN_PAST")
    try_register(env, uri=utf8("https://example.com/a.json"), cap=1,
                 _valid=False, _exception="NOT_IPFS")
    try_register(env, uri=utf8("ipfs://x"), cap=1, _valid=False, _exception="NOT_IPFS")
    try_register(env, uri=utf8("IPFS://" + CID), cap=1, _valid=False, _exception="NOT_IPFS")
    sc.h3("Only a base32 CIDv1: the same file's CIDv0 or base36 spelling is refused")
    try_register(env, uri=utf8("ipfs://QmYwAPJzv5CZsnA625s3Xf2nemtYgPpHdWEz79ojWnPbdG"), cap=1,
                 _valid=False, _exception="NOT_IPFS")
    try_register(env, uri=utf8("ipfs://k2k4r8jl0yz8qjgqbmc2cdu5hkqek5rj6flgnlkyywynci20j0iuyfuj"),
                 cap=1, _valid=False, _exception="NOT_IPFS")
    sc.h3("One link per file: the bare raw CID, nothing after it, base32 characters only")
    for bad in (CID[:58], CID + "/", CID + "?x", CID + "#x", CID + "/" + "a" * 189,
                CID[:-1] + "A", CID[:-1] + "1", CID[:-1] + "/", CID[:-1] + "5", CID[:-1] + "7",
                CID[:20] + "B" + CID[21:], CID[:8] + "`" + CID[9:], CID[:57] + "{" + CID[58:],
                CID[:30] + "8" + CID[31:], CID[:30] + "1" + CID[31:]):
        try_register(env, uri=utf8("ipfs://" + bad), cap=1, _valid=False, _exception="BAD_URI")
    sc.h3("The character after bafkrei ends the hash's length, 32: only a to h can stand there")
    for bad in "iz27`A":
        try_register(env, uri=utf8("ipfs://" + CID[:7] + bad + CID[8:]), cap=1, _valid=False,
                     _exception="BAD_URI")
    sc.h3("The same file's dag-pb CID is another link to it, so it is refused")
    try_register(env, uri=utf8("ipfs://bafybei" + CID[7:]), cap=1, _valid=False,
                 _exception="NOT_IPFS")
    try_register(env, uri=utf8("ipfs://" + CID), cap=1)
    sc.verify(c.data.next_token_id == 4)


@sp.add_test()
def test_retire():
    sc = sp.test_scenario("retire")
    env = deploy(sc)
    c = env.collection
    mistake = register(env, cap=10)
    sold = register(env, cap=10)
    give(env, sold, 1, env.acc.buyer)

    c.retire(sold, _sender=env.acc.admin, _now=at(NOW), _valid=False, _exception="ALREADY_SOLD")
    c.retire(mistake, _sender=env.acc.stranger, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    c.retire(mistake, _sender=env.acc.guardian, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    c.retire(mistake, _sender=env.acc.admin, _now=at(NOW))
    c.retire(mistake, _sender=env.acc.admin, _now=at(NOW), _valid=False, _exception="RETIRED")
    c.retire(42, _sender=env.acc.admin, _now=at(NOW), _valid=False, _exception="UNKNOWN_TOKEN")
    list_for_sale(env, sold, price=1)
    buy(env, mistake, 1, 1, _valid=False, _exception="RETIRED")

    sc.h2("Retiring destroys its held copies: none is left anywhere")
    sc.verify(held(c, mistake) == 0)
    sc.verify(c.data.supply[mistake] == 0)
    sc.verify(c.data.editions[mistake].minted == 10)
    c.close(mistake, _sender=env.acc.admin, _now=at(NOW), _valid=False, _exception="RETIRED")

    sc.h2("A retired artwork's link stays used: its metadata never comes back as a new token")
    sc.verify(c.data.uris[ipfs(mistake)] == mistake)
    try_register(env, uri=ipfs(mistake), cap=3, _valid=False, _exception="URI_USED")
    try_register(env, uri=ipfs(sold), cap=1, _valid=False, _exception="URI_USED")
    sc.h3("A corrected registration uses new metadata")
    try_register(env, uri=ipfs(98), cap=3)
    sc.verify(c.data.uris[ipfs(98)] == 2)
    sc.verify(c.data.editions[mistake].retired)


@sp.add_test()
def test_close():
    sc = sp.test_scenario("close")
    env = deploy(sc)
    c, admin, buyer = env.collection, env.acc.admin, env.acc.buyer
    limited = register(env, cap=10)
    end = NOW + 3 * DAY
    open_ed = register(env, cap=None, mint_end=end)
    sold_out = register(env, cap=2)
    give(env, limited, 4, buyer)
    give(env, sold_out, 2, buyer)

    sc.h2("Admin only, once")
    for wallet in (env.acc.guardian, env.acc.stranger, env.acc.minter):
        c.close(limited, _sender=wallet, _now=at(NOW), _valid=False, _exception="NOT_ADMIN")
    c.close(limited, _sender=admin, _now=at(NOW), _amount=sp.mutez(1), _valid=False,
            _exception="NO_TEZ")
    c.close(99, _sender=admin, _now=at(NOW), _valid=False, _exception="UNKNOWN_TOKEN")

    sc.h2("A limited edition ends at what has sold: the held copies are destroyed")
    c.close(limited, _sender=admin, _now=at(NOW))
    sc.verify(c.data.editions[limited].closed)
    sc.verify(held(c, limited) == 0)
    sc.verify(c.data.supply[limited] == 4)
    sc.verify(c.data.editions[limited].sold == 4)
    sc.verify(c.data.editions[limited].minted == 10)
    sc.verify(balance(c, buyer, limited) == 4)
    c.close(limited, _sender=admin, _now=at(NOW), _valid=False, _exception="CLOSED")
    buy(env, limited, 1, 1, _valid=False, _exception="CLOSED")
    env.sale.set_sale(token_id=limited, price=sp.mutez(1), start=at(T0), end=None,
                      max_per_wallet=1, _sender=admin, _now=at(NOW), _valid=False,
                      _exception="CLOSED")
    c.retire(limited, _sender=admin, _now=at(NOW), _valid=False, _exception="ALREADY_SOLD")

    sc.h2("An open edition closed after its end: its unsold held copy goes")
    c.close(open_ed, _sender=admin, _now=at(end + 1))
    sc.verify(c.data.supply[open_ed] == 0)
    sc.verify(c.data.editions[open_ed].closed)

    sc.h2("A sold-out edition has nothing held; closing it only marks it")
    c.close(sold_out, _sender=admin, _now=at(NOW))
    sc.verify(c.data.supply[sold_out] == 2)
    sc.verify(balance(c, buyer, sold_out) == 2)

    sc.h2("Closed before anything sold, it can still be retired (nothing is left to destroy)")
    unsold = register(env, cap=3)
    c.close(unsold, _sender=admin, _now=at(NOW))
    sc.verify(c.data.supply[unsold] == 0)
    c.retire(unsold, _sender=admin, _now=at(NOW))
    sc.verify(c.data.editions[unsold].retired)

    sc.h2("The collectors' copies are theirs: they still move and burn")
    c.transfer([sp.record(from_=buyer.address, txs=[
        sp.record(to_=env.acc.alice.address, token_id=limited, amount=1)])],
        _sender=buyer, _now=at(NOW))
    c.burn([sp.record(from_=buyer.address, token_id=limited, amount=1)], _sender=buyer,
           _now=at(NOW))
    sc.verify(c.data.supply[limited] == 3)


@sp.add_test()
def test_history():
    sc = sp.test_scenario("history")
    env = deploy(sc)
    c = env.collection
    art = register(env, cap=1)

    def add(text, uri=None, sender=None, now=NOW, **kwargs):
        c.add_history(token_id=art, text=utf8(text), uri=some(None if uri is None else utf8(uri)),
                      _sender=sender or env.acc.admin, _now=at(now), **kwargs)

    sc.h2("Records append in order, with non-ASCII text, and never touch the metadata")
    add("Exhibited at Musée d'Orsay, Paris", "https://example.com/show")
    add("Published in a magazine — issue 12", now=NOW + 50)
    sc.verify(c.data.editions[art].history_count == 2)
    sc.verify(c.data.history[(art, 0)].text == utf8("Exhibited at Musée d'Orsay, Paris"))
    sc.verify(c.data.history[(art, 1)].added_at == at(NOW + 50))
    sc.verify(c.data.history[(art, 1)].uri == None)
    sc.verify(c.data.token_metadata[art].token_info[""] == ipfs(art))

    sc.h2("Refused records")
    add("x", sender=env.acc.stranger, _valid=False, _exception="NOT_ADMIN")
    add("", _valid=False, _exception="BAD_TEXT")
    add("a" * 501, _valid=False, _exception="BAD_TEXT")
    add("ok", "", _valid=False, _exception="BAD_URI")
    add("ok", "https://" + "h" * 293, _valid=False, _exception="BAD_URI")
    add("ok", "javascript:alert(1)", _valid=False, _exception="BAD_URI")
    add("ok", "http://example.com", _valid=False, _exception="BAD_URI")
    add("ok", "https://", _valid=False, _exception="BAD_URI")
    add("ok", "ipfs://bafyexample")
    add("x", _amount=sp.mutez(1), _valid=False, _exception="NO_TEZ")
    c.add_history(token_id=9, text=utf8("x"), uri=None, _sender=env.acc.admin, _now=at(NOW),
                  _valid=False, _exception="UNKNOWN_TOKEN")
    add("a" * 500)
    sc.verify(c.data.editions[art].history_count == 4)
