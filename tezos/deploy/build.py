"""Write the exact code and starting storage to deploy, for one network.

Deploy in this order (each needs the addresses of the ones before), with the
same --version for all four:

    tezos/.venv/bin/python tezos/deploy/build.py payout --network shadownet --version v6 \\
        --admin tz1... --guardian tz1... --wallet tz1...
    tezos/.venv/bin/python tezos/deploy/build.py collection --network shadownet --version v6 \\
        --admin tz1... --guardian tz1... --payout KT1...
    tezos/.venv/bin/python tezos/deploy/build.py sale --network shadownet --version v6 \\
        --admin tz1... --guardian tz1... --collection KT1...
    tezos/.venv/bin/python tezos/deploy/build.py offers --network shadownet --version v6 \\
        --admin tz1... --guardian tz1... --collection KT1... --payout KT1...

--wallet is the payout wallet; --payout is the payout contract. An address with
a wrong letter is refused. Then check.py and verify.py, before and after signing.
Writes tezos/deployments/<network>-<version>/<name>.json and
<name>.storage.json, plus .tz copies to read. Deploy the two .json files on
smartpy.io/origination with its JSON input and sign with the admin wallet.
Never paste the .tz text: SmartPy rewrites pasted Michelson, so the deployed
code would no longer match the build.
"""

import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(HERE, "build")
# SmartPy's compiler writes scenario output relative to the directory it
# starts in, which is fixed when smartpy is first imported.
os.makedirs(BUILD, exist_ok=True)
os.chdir(BUILD)
sys.path.insert(0, HERE)

import smartpy as sp  # noqa: E402

from contracts.collection import collection  # noqa: E402
from contracts.offers import offers  # noqa: E402
from contracts.payout import payout  # noqa: E402
from contracts.sale import sale  # noqa: E402
from deploy.addresses import is_address  # noqa: E402
from deploy.metadata import collection_metadata, on_chain, plain_metadata  # noqa: E402
from deploy.michelson import script_text, value_text  # noqa: E402

NAMES = {
    "mainnet": (
        "Hussain.Art",
        "Artworks by Hussain Marzooq, sold directly from his own contracts on hussain.art.",
    ),
    "shadownet": (
        "Hussain.Art (Shadownet test)",
        "Test deployment of Hussain Marzooq's collection contracts.",
    ),
}

NEEDS = {"payout": ["wallet"], "collection": ["payout"], "sale": ["collection"],
         "offers": ["collection", "payout"]}
WALLET, CONTRACT = ("tz1", "tz2", "tz3"), ("KT1",)


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("contract", choices=sorted(NEEDS))
    parser.add_argument("--network", required=True, choices=sorted(NAMES))
    parser.add_argument("--version", default="v1")
    parser.add_argument("--admin", required=True)
    parser.add_argument("--guardian", required=True)
    parser.add_argument("--wallet")
    parser.add_argument("--collection")
    parser.add_argument("--payout")
    args = parser.parse_args()
    for name in NEEDS[args.contract]:
        if not getattr(args, name):
            parser.error("the %s contract needs --%s" % (args.contract, name))
    kinds = {"admin": WALLET, "guardian": WALLET, "wallet": WALLET,
             "collection": CONTRACT, "payout": CONTRACT}
    for name, prefixes in kinds.items():
        value = getattr(args, name)
        if value and not is_address(value, prefixes):
            parser.error("--%s is not a %s address: check every letter of it"
                         % (name, ", ".join(prefixes)))
    if args.admin == args.guardian:
        parser.error("the admin and the guardian must be two different wallets")
    return args


LINES = {
    "payout": "Passes every sale and royalty on to the payout wallet.",
    "sale": "Fixed-price sales of the collection, with a limit per wallet on each artwork.",
    "offers": "Offers on the collection's artworks, listed or not: the tez waits here until the "
              "offer is accepted, declined, withdrawn or returned to its maker.",
}


def contract_metadata(network, contract):
    """The TZIP-16 metadata one contract is deployed with, for good."""
    name, description = NAMES[network]
    if contract == "collection":
        return collection_metadata(name, description)
    return plain_metadata("%s %s" % (name, contract), LINES[contract])


def originate(args):
    scenario = "deploy_%s_%s" % (args.network, args.contract)
    sc = sp.test_scenario(scenario)
    admin, guardian = sp.address(args.admin), sp.address(args.guardian)
    metadata = on_chain(contract_metadata(args.network, args.contract))
    if args.contract == "collection":
        sc += collection.Collection(admin, guardian, sp.address(args.payout), metadata)
    elif args.contract == "payout":
        sc += payout.Payout(admin, guardian, sp.key_hash(args.wallet), metadata)
    elif args.contract == "offers":
        sc += offers.Offers(
            admin, guardian, sp.address(args.collection), sp.address(args.payout), metadata
        )
    else:
        sc += sale.Sale(admin, guardian, sp.address(args.collection), metadata)
    return scenario


def main():
    args = arguments()
    scenario = originate(args)
    out = os.path.join(HERE, "deployments", "%s-%s" % (args.network, args.version))
    os.makedirs(out, exist_ok=True)
    for kind, target, to_text in [("contract", "", script_text), ("storage", ".storage", value_text)]:
        source = os.path.join(BUILD, scenario, "step_001_cont_0_%s.json" % kind)
        base = os.path.join(out, args.contract + target)
        shutil.copyfile(source, base + ".json")
        with open(source) as handle, open(base + ".tz", "w") as text:
            text.write(to_text(json.load(handle)))
    print("wrote", os.path.relpath(out, HERE))


if __name__ == "__main__":
    main()
