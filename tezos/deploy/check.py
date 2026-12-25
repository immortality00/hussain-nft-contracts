"""Before deploying: a public node typechecks a build and measures its operation.

    tezos/.venv/bin/python tezos/deploy/check.py --network shadownet \\
        tezos/deployments/shadownet-v1/collection

Reads <base>.json and <base>.storage.json. Read-only: nothing is signed or sent.
The node checks the code and the starting storage, every address in it included.
A whole operation, signed, must stay under the protocol's limit (32,768 bytes).
"""

import argparse
import json
import ssl
import urllib.error
import urllib.request

import certifi

RPC = {"mainnet": "https://rpc.tzkt.io/mainnet", "shadownet": "https://rpc.shadownet.teztnets.com"}
CONTEXT = ssl.create_default_context(cafile=certifi.where())
NOBODY = "tz1burnburnburnburnburnburnburjAYjjX"
SIGNATURE = 64  # bytes a tz1, tz2 or tz3 wallet adds when it signs


def call(network, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(RPC[network] + path, data=data,
                                     headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60, context=CONTEXT) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit("the node refused it (%s): %s"
                         % (path.rsplit("/", 1)[1], error.read().decode()[:2000]))


def check(network, code, storage):
    """The signed operation's size and the network's limit. Stops if the node refuses a part."""
    block = "/chains/main/blocks/" + call(network, "/chains/main/blocks/head/hash")
    limits = call(network, block + "/context/constants")
    script = {"gas": limits["hard_gas_limit_per_operation"], "legacy": False}
    # show_types off: the node otherwise answers with every instruction's type,
    # about 267 MB for the collection, and the connection can drop partway.
    call(network, block + "/helpers/scripts/typecheck_code",
         dict(script, program=code, show_types=False))
    storage_type = [s for s in code if s["prim"] == "storage"][0]["args"][0]
    call(network, block + "/helpers/scripts/typecheck_data",
         dict(script, data=storage, type=storage_type))
    origination = {"kind": "origination", "source": NOBODY, "fee": "1000000", "counter": "1",
                   "gas_limit": "100000", "storage_limit": "60000", "balance": "0",
                   "script": {"code": code, "storage": storage}}
    forged = call(network, block + "/helpers/forge/operations",
                  {"branch": block.rsplit("/", 1)[1], "contents": [origination]})
    return len(forged) // 2 + SIGNATURE, limits["max_operation_data_length"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--network", required=True, choices=sorted(RPC))
    parser.add_argument("base")
    args = parser.parse_args()
    with open(args.base + ".json") as a, open(args.base + ".storage.json") as b:
        code, storage = json.load(a), json.load(b)
    size, limit = check(args.network, code, storage)
    print("typechecks, starting storage included; signed, it is %d bytes of %d" % (size, limit))
    if size > limit:
        raise SystemExit("too large to deploy in one operation")


if __name__ == "__main__":
    main()
