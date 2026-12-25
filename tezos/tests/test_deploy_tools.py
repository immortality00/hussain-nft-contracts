"""The tools that build, check and compare a deployment, tried without a network.

Saved Shadownet builds that name one another stand in for the chain: v2's
payout contract, v4's collection and sale, v5's offers contract.
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

from deploy import build, check, verify
from deploy.addresses import PREFIXES, address_text, base58check, is_address

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVED = {"payout": "shadownet-v2", "collection": "shadownet-v4", "sale": "shadownet-v4",
         "offers": "shadownet-v5"}
AT = {"payout": "KT1MMHoyb2hmQet7FcSJ9UvMqDtXf8PEuyPT",
      "collection": "KT1G7ND8UzBnK1Wiz19p2EJjnxQZEWQaUTbq",
      "sale": "KT1EKqvJjAznCVBwkpbFKuTHxqCKeWQb5vwU",
      "offers": "KT1THtX6ePLrr7HzmsMFNG1H7cHNxAzGfKeW"}
OTHER = base58check(PREFIXES["KT1"], bytes(range(20)))
ADMIN, GUARDIAN = (base58check(PREFIXES["tz1"], bytes([n] * 20)) for n in (1, 2))

# --- Addresses ---------------------------------------------------------------

for kind, prefix in PREFIXES.items():
    good = base58check(prefix, bytes(range(20)))
    assert good.startswith(kind) and is_address(good, [kind]), good
    assert not is_address(good, [k for k in PREFIXES if k != kind])
    typed_wrong = [good[:-1], good + "a", good[:9] + ("a" if good[9] != "a" else "b") + good[10:],
                   good[:-2] + good[-1] + good[-2], good + "%default", "1" + good, " " + good,
                   good.lower(), good.replace(good[5], "0", 1), kind, ""]
    for text in typed_wrong:
        assert not is_address(text, [kind]), text

payload = bytes(range(20)).hex()
for tag, kind in enumerate(("tz1", "tz2", "tz3", "tz4")):
    wallet = base58check(PREFIXES[kind], bytes(range(20)))
    assert address_text({"bytes": "00%02x%s" % (tag, payload)}, "address") == wallet
    assert address_text({"bytes": "%02x%s" % (tag, payload)}, "key_hash") == wallet
    assert address_text({"string": wallet}, "address") == wallet
assert address_text({"bytes": "01" + payload + "00"}, "address") == OTHER
# An address with an entry point after it, or bytes of another shape, equal no address.
for odd in ("01" + payload + "00" + b"default".hex(), "01" + payload + "01", "01" + payload,
            "00" + "09" + payload, "00" + "00" + payload + "00", "02" + payload + "00"):
    assert address_text({"bytes": odd}, "address") == odd



def run(main, *given):
    """Runs a script's `main` with this command line: what it exits with, and all it printed."""
    sys.argv, out = ["script", *given], io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            return main(), out.getvalue()
        except SystemExit as error:
            return error.code, out.getvalue()


# --- build.py ----------------------------------------------------------------


def arguments(*given):
    """What build.py makes of a command line, or None when it refuses it."""
    result = run(build.arguments, *given)[0]
    return None if result == 2 else result


def collection_line(admin=ADMIN, guardian=GUARDIAN, payout=AT["payout"]):
    return arguments("collection", "--network", "mainnet", "--admin", admin,
                     "--guardian", guardian, "--payout", payout)


assert collection_line().payout == AT["payout"]
assert collection_line(payout=AT["payout"][:-2] + "TP") is None
assert collection_line(payout=AT["payout"] + "%default") is None
assert collection_line(payout=ADMIN) is None
assert collection_line(guardian=AT["payout"]) is None
assert collection_line(guardian=ADMIN) is None
assert collection_line(admin=ADMIN[:-1]) is None

# --- verify.py ---------------------------------------------------------------


class Chain:
    """TzKT's answers for the builds in `folder`, as if each had just been deployed."""

    def __init__(self, folder):
        self.contracts = {}
        for role, address in AT.items():
            with open(os.path.join(folder, role + ".json")) as code, \
                    open(os.path.join(folder, role + ".storage.json")) as storage:
                self.contracts[address] = {
                    "code": json.load(code)[::-1], "storage": json.load(storage),
                    "origin": {"level": 7, "contractBalance": 0, "contractDelegate": None}}

    def fetch(self, network, path):
        assert network == "shadownet"
        contract = self.contracts.get(path.split("originatedContract=")[-1].split("&")[0]
                                      if "originations" in path else path.split("/")[3])
        if contract is None:
            return None
        if "/code" in path:
            return contract["code"]
        if "originations" in path:
            return [contract["origin"]]
        assert path.endswith("/storage/raw?level=7"), path
        return contract["storage"]


def checked(role, deployed=True, builds=None, chain=None, without=None):
    """verify.py's answer and what it printed, from `role`'s build. `builds` edits the builds
    before they are deployed, `chain` what was deployed, `without` is a build not at hand."""
    with tempfile.TemporaryDirectory() as folder:
        for name, version in SAVED.items():
            for part in (".json", ".storage.json"):
                shutil.copy(os.path.join(HERE, "deployments", version, name + part), folder)
        if builds:
            builds(folder)
        fake = Chain(folder)
        if chain:
            chain(fake.contracts)
        if without:
            os.remove(os.path.join(folder, without + ".json"))
        verify.fetch = fake.fetch
        code, said = run(verify.main, "--network", "shadownet",
                         "--compiled", os.path.join(folder, role + ".json"),
                         *(["--address", AT[role]] if deployed else []))
        assert code in (0, 1), code
        return code == 0, said.replace(folder + os.sep, "")


def refused(words, role, **changes):
    good, said = checked(role, **changes)
    assert not good and words in said, (words, said)


def rewrite(role, old, new):
    """Another address in a build's starting storage, and so in what is deployed from it."""
    def edit(folder):
        path = os.path.join(folder, role + ".storage.json")
        with open(path) as handle:
            text = handle.read()
        assert old in text
        with open(path, "w") as handle:
            handle.write(text.replace(old, new))
    return edit


def origin(role, **values):
    return lambda contracts: contracts[AT[role]]["origin"].update(values)


# As built: each contract is checked once, with the ones it names.
good, said = checked("offers")
assert good and said.count("same: ") == 3 and AT["sale"] not in said, said
good, said = checked("sale")
assert good and said.count("same: ") == 3 and AT["offers"] not in said, said
# Before deploying, only the contracts the build names.
good, said = checked("offers", deployed=False)
assert good and said.count("same: ") == 2 and AT["offers"] not in said, said
good, said = checked("payout", deployed=False)
assert good and said.startswith("nothing to check yet"), said

# A contract that couldn't be checked is a failure.
refused("NOT CHECKED: the payout contract", "collection", without="payout")
# Every contract names the same ones, each checked as what it is named.
for deployed in (True, False):
    refused("the collection contract names " + AT["payout"], "offers", deployed=deployed,
            builds=rewrite("offers", AT["payout"], OTHER))
    refused("DIFFERENT: %s is not collection.json" % AT["payout"], "offers", deployed=deployed,
            builds=rewrite("offers", AT["collection"], AT["payout"]))
    refused("names %s as its payout contract" % ADMIN, "collection", deployed=deployed,
            builds=rewrite("collection", AT["payout"], ADMIN))
refused("there is no contract", "collection", builds=rewrite("collection", AT["payout"], OTHER))
# The contract itself, and any it names.
for role in ("collection", "payout"):
    refused("deployed holding 5 mutez", "collection", chain=origin(role, contractBalance=5))
    refused("deployed with a delegate, " + ADMIN, "collection",
            chain=origin(role, contractDelegate={"address": ADMIN}))
    refused("the code differs", "collection", chain=lambda contracts: contracts[AT[role]].update(
        code=contracts[AT["sale"]]["code"]))


def other_guardian(contracts):
    text = json.dumps(contracts[AT["collection"]]["storage"])
    assert text.count(guardian) == 1
    contracts[AT["collection"]]["storage"] = json.loads(text.replace(guardian, OTHER))


values = verify.build(os.path.join(HERE, "deployments", SAVED["collection"], "collection.json"))[2]
admin, guardian = values["administrator"], values["guardian"]
refused("its starting guardian differs", "collection", chain=other_guardian)
refused("its admin and guardian are the same wallet", "collection",
        builds=rewrite("collection", guardian, admin))


def stops(words, run):
    try:
        run()
    except SystemExit as error:
        assert words in str(error), error
    else:
        raise AssertionError("went on: " + words)


# A starting big map TzKT may not have given whole, and fields that can't be told apart.
record = {"prim": "pair", "args": [
    {"prim": "big_map", "args": [{"prim": "nat"}, {"prim": "nat"}], "annots": ["%a"]},
    {"prim": "nat", "annots": ["%b"]}]}
for entries in (2, verify.PAGE):
    verify.fetch = lambda network, path: (
        {"prim": "Pair", "args": [{"int": "5"}, {"int": "7"}]} if "/storage/raw" in path
        else [{"key": '{"int":"1"}', "value": '{"int":"2"}', "active": n > 0}
              for n in range(entries)])
    if entries == 2:
        assert verify.starting_storage("shadownet", "KT1", 7, record) == {"a": ["[1, 2]"], "b": 7}
    else:
        stops("can't compare", lambda: verify.starting_storage("shadownet", "KT1", 7, record))
stops("fields apart", lambda: verify.by_field(record, [1]))
stops("fields apart", lambda: verify.by_field(
    {"prim": "pair", "args": [{"prim": "nat"}, {"prim": "nat"}]}, [1, 2]))

# --- check.py ----------------------------------------------------------------

asked = {}


def node(network, path, body=None):
    asked[path.rsplit("/", 1)[1]] = body
    return {"hash": "BLblock", "operations": "00" * 32705, "constants": {
        "max_operation_data_length": 32768, "hard_gas_limit_per_operation": "1040000"}}.get(
            path.rsplit("/", 1)[1], {})


check.call = node
code = [{"prim": "storage", "args": [{"prim": "nat"}]}]
# 32,705 bytes unsigned fit, and don't once signed.
assert check.check("mainnet", code, {"int": "3"}) == (32769, 32768)
assert asked["typecheck_code"]["program"] == code
assert asked["typecheck_data"] == {"data": {"int": "3"}, "type": {"prim": "nat"},
                                   "gas": "1040000", "legacy": False}
assert asked["operations"]["contents"][0]["script"] == {"code": code, "storage": {"int": "3"}}
with tempfile.TemporaryDirectory() as folder:
    base = os.path.join(folder, "payout")
    for path, content in ((base + ".json", code), (base + ".storage.json", {"int": "3"})):
        with open(path, "w") as handle:
            json.dump(content, handle)
    assert run(check.main, "--network", "mainnet", base)[0].startswith("too large to deploy")
    check.SIGNATURE = 0
    assert run(check.main, "--network", "mainnet", base)[0] is None
print("deploy tools ok")
