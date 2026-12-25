"""Check that a deployed contract is exactly what this source builds.

    tezos/.venv/bin/python tezos/deploy/verify.py --network shadownet \\
        --address KT1... --compiled tezos/deployments/shadownet-v1/collection.json

Checked against TzKT:
- the code on chain equals <name>.json;
- the storage it was deployed with equals <name>.storage.json exactly: every
  field, and every entry of every big map (so no pre-set minter, balance,
  vote or contract metadata could hide in it). The admin and the guardian
  must also be two different wallets;
- it was deployed with no tez in it, which nothing could ever take out, and
  with no delegate, which nothing could ever change;
- the payout and collection contracts its storage names, for good, pass the
  same checks against the builds beside this one, and every contract names the
  same ones: a wrong address there would send every sale to another contract.

It succeeds only when all of that was checked and holds: a named contract with
no build beside this one is a failure.

Before deploying a build, run it without --address: it checks the contracts
that build names.

Anyone can run it: check out the deployment's tag, install the pinned
SmartPy and run deploy/build.py with the addresses in that deployment's
<name>.storage.json.
"""

import argparse
import json
import os
import ssl
import sys
import urllib.request
from datetime import datetime, timezone

import certifi

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deploy.addresses import address_text, is_address  # noqa: E402

TZKT = {"mainnet": "https://api.tzkt.io", "shadownet": "https://api.shadownet.tzkt.io"}
PAGE = 10000  # the most entries TzKT gives at once


def fetch(network, path):
    """TzKT's answer, or None when it has none (an address with no contract)."""
    context = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(TZKT[network] + path, timeout=30, context=context) as response:
        return json.loads(response.read() or "null")


def binary(t):
    """A pair type with more than two arguments, as right-nested pairs."""
    if t["prim"] == "pair" and len(t["args"]) > 2:
        return dict(t, args=[t["args"][0], {"prim": "pair", "args": t["args"][1:]}])
    return t


def split(v):
    """The two halves of a pair value, however it is written."""
    if isinstance(v, list):
        return v[0], (v[1] if len(v) == 2 else v[1:])
    if len(v["args"]) == 2:
        return v["args"]
    return v["args"][0], {"prim": "Pair", "args": v["args"][1:]}


def name(t):
    return t.get("annots", ["?"])[0].lstrip("%")


def fields(t):
    """The names of the top-level fields of a record type, in order."""
    t = binary(t)
    left, right = t["args"]
    head = fields(left) if left["prim"] == "pair" and "annots" not in left else [name(left)]
    if binary(right)["prim"] == "pair" and "annots" not in right:
        return head + fields(right)
    return head + [name(right)]


def canon(t, v, big_map):
    """`v` of type `t` in one comparable form; big_map(ptr, key_type, value_type)
    returns a big map's entries when `v` holds a pointer instead of entries.
    A record's fields come out as one flat list, in order."""
    t = binary(t)
    prim = t["prim"]
    if prim == "pair":
        left, right = split(v)
        out = canon(t["args"][0], left, big_map)
        out = out if t["args"][0]["prim"] == "pair" and "annots" not in t["args"][0] else [out]
        rest = canon(t["args"][1], right, big_map)
        nested = binary(t["args"][1])["prim"] == "pair" and "annots" not in t["args"][1]
        return out + rest if nested else out + [rest]
    if prim in ("address", "key_hash", "contract"):
        return address_text(v, prim)
    if prim == "timestamp":
        if "int" in v:
            return int(v["int"])
        text = v["string"].replace("Z", "+00:00")
        return int(datetime.fromisoformat(text).astimezone(timezone.utc).timestamp())
    if prim in ("nat", "int", "mutez"):
        return int(v["int"])
    if prim == "string":
        return v["string"]
    if prim == "bytes":
        return v["bytes"].lower()
    if prim in ("bool", "unit"):
        return v["prim"]
    if prim == "option":
        return None if v["prim"] == "None" else ["Some", canon(t["args"][0], v["args"][0], big_map)]
    if prim in ("list", "set"):
        return [canon(t["args"][0], x, big_map) for x in v]
    if prim in ("map", "big_map"):
        if isinstance(v, dict) and "int" in v:
            return big_map(int(v["int"]), t["args"][0], t["args"][1])
        return sorted(json.dumps([canon(t["args"][0], e["args"][0], big_map),
                                  canon(t["args"][1], e["args"][1], big_map)]) for e in v)
    if prim == "or":
        side = 0 if v["prim"] == "Left" else 1
        return [v["prim"], canon(t["args"][side], v["args"][0], big_map)]
    raise SystemExit("verify.py can't compare a %s in storage yet" % prim)


def normalized(code):
    """Michelson sections sorted (SmartPy writes storage first, TzKT parameter first)."""
    def key(section):
        label = section["args"][0].get("string", "") if section["prim"] == "view" else ""
        return (section["prim"], label)
    return json.dumps(sorted(code, key=key), sort_keys=True, separators=(",", ":"))


def by_field(storage_type, values):
    names = fields(storage_type)
    if len(names) != len(values) or len(set(names)) != len(names):
        raise SystemExit("verify.py can't tell this storage's fields apart: %s" % names)
    return dict(zip(names, values))


def build(compiled):
    """A build's code, its storage type, and its starting storage field by field."""
    with open(compiled) as handle:
        code = json.load(handle)
    with open(compiled[:-len(".json")] + ".storage.json") as handle:
        storage = json.load(handle)
    storage_type = [s for s in code if s["prim"] == "storage"][0]["args"][0]
    return code, storage_type, by_field(storage_type, canon(storage_type, storage, None))


def starting_storage(network, address, level, storage_type):
    """What the contract at `address` was deployed with, field by field."""
    def entries(ptr, key_type, value_type):
        keys = fetch(network, "/v1/bigmaps/%d/historical_keys/%d?micheline=3&limit=%d"
                     % (ptr, level, PAGE))
        if len(keys) >= PAGE:
            raise SystemExit("verify.py can't compare a big map deployed with %d entries" % PAGE)
        return sorted(json.dumps([canon(key_type, json.loads(k["key"]), None),
                                  canon(value_type, json.loads(k["value"]), None)])
                      for k in keys if k["active"])

    raw = fetch(network, "/v1/contracts/%s/storage/raw?level=%d" % (address, level))
    return by_field(storage_type, canon(storage_type, raw, entries))


def problems_with(network, address, compiled):
    """What is wrong with the contract at `address`, in words; nothing when it is this build."""
    code, storage_type, expected = build(compiled)
    remote = fetch(network, "/v1/contracts/%s/code?format=0" % address)
    if not remote:
        return ["there is no contract"]
    if normalized(code) != normalized(remote):
        return ["the code differs"]
    problems = []
    origin = fetch(network, "/v1/operations/originations?originatedContract=%s"
                   "&select=level,contractBalance,contractDelegate" % address)[0]
    if origin["contractBalance"]:
        problems.append("it was deployed holding %d mutez" % origin["contractBalance"])
    if origin["contractDelegate"]:
        problems.append("it was deployed with a delegate, %s"
                        % origin["contractDelegate"]["address"])
    deployed = starting_storage(network, address, origin["level"], storage_type)
    problems += ["its starting %s differs" % name
                 for name in expected if deployed[name] != expected[name]]
    if expected["administrator"] == expected["guardian"]:
        problems.append("its admin and guardian are the same wallet")
    return problems


def verify(network, compiled, address=None):
    """Prints what it finds. True only when every contract was checked and is as built."""
    folder, first = os.path.split(compiled)
    first, known, waiting, good = first[:-len(".json")], {}, [], True

    def fail(text):
        nonlocal good
        good = False
        print(text)

    def follow(role, path):
        """The contracts this build names for good, each to be checked as what it is named."""
        values = build(path)[2]
        for name in ("payout", "collection"):
            if name == role or name not in values:
                continue  # the payout contract's own `payout` is a wallet
            other = values[name]
            if not is_address(other, ["KT1"]):
                fail("DIFFERENT: the %s contract names %s as its %s contract" % (role, other, name))
            elif name not in known:
                known[name] = other
                waiting.append(name)
            elif known[name] != other:
                fail("DIFFERENT: the %s contract names %s as its %s contract, not %s"
                     % (role, other, name, known[name]))

    if address:
        known[first] = address
        waiting.append(first)
    else:
        follow(first, compiled)
        if good and not waiting:
            print("nothing to check yet: the %s contract names no other contract" % first)
    while waiting:
        role = waiting.pop(0)
        at, path = known[role], os.path.join(folder, role + ".json")
        if not os.path.exists(path):
            fail("NOT CHECKED: the %s contract, %s (there is no %s)" % (role, at, path))
            continue
        problems = problems_with(network, at, path)
        if problems:
            fail("DIFFERENT: %s is not %s: %s" % (at, path, "; ".join(problems)))
        else:
            print("same: %s runs %s, with exactly its starting storage" % (at, path))
        follow(role, path)
    return good


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--network", required=True, choices=sorted(TZKT))
    parser.add_argument("--compiled", required=True, help="<name>.json, as build.py wrote it")
    parser.add_argument("--address", help="leave it out before deploying: then only the "
                                          "contracts this build names are checked")
    args = parser.parse_args()
    sys.exit(0 if verify(args.network, args.compiled, args.address) else 1)


if __name__ == "__main__":
    main()
