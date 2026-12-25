"""The contracts' own TZIP-16 metadata, which can never change once deployed.

Its logo link is worked out again from deploy/logo.png, and the exact text of
every mainnet contract is pinned here by its hash, so nothing permanent changes
unseen, not even one word of the statement. A new hash goes in only with
Hussain's approval of the new text.
"""

import base64
import hashlib
import json
import os
from importlib.metadata import version

from deploy.build import NAMES, contract_metadata
from deploy.metadata import LOGO, SMARTPY_VERSION, STATEMENT, exact_text

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def raw_cid(data):
    """The CIDv1 of a file held in one raw block, in base32."""
    digest = bytes([1, 0x55, 0x12, 0x20]) + hashlib.sha256(data).digest()
    return "b" + base64.b32encode(digest).decode().lower().rstrip("=")


with open(os.path.join(HERE, "deploy", "logo.png"), "rb") as handle:
    logo = handle.read()
assert logo[:8] == b"\x89PNG\r\n\x1a\n", "the logo is not a PNG"
assert (int.from_bytes(logo[16:20], "big"), int.from_bytes(logo[20:24], "big")) == (512, 512)
assert LOGO == "ipfs://" + raw_cid(logo), LOGO

EXPECTED = {
    "collection": ("Hussain.Art",
                   "Artworks by Hussain Marzooq, sold directly from his own contracts on hussain.art."),
    "payout": ("Hussain.Art payout", "Passes every sale and royalty on to the payout wallet."),
    "sale": ("Hussain.Art sale",
             "Fixed-price sales of the collection, with a limit per wallet on each artwork."),
    "offers": ("Hussain.Art offers",
               "Offers on the collection's artworks, listed or not: the tez waits here until the "
               "offer is accepted, declined, withdrawn or returned to its maker."),
}
# SHA-256 of the whole text each contract stores (approved 2026-12-24).
PINNED = {
    "collection": "fe38b4155cc4a27e2179583f8716f664b97260fe4175cd4a4b6d63f679978f44",
    "payout": "d4981a205fd0f71cf218e9f3c0366d197ce5147e2e4eab02e4391375bfc595d2",
    "sale": "b598735ff2bc821a3d234266fd9038f8c3af9fabb92f2e2be63121a9efbf4396",
    "offers": "f1f4eaa2a063f45d749792bf535ac3ead4627b992772ff96264c038769475fef",
}
for contract, (name, line) in EXPECTED.items():
    content = contract_metadata("mainnet", contract)
    stored = exact_text(content)
    assert hashlib.sha256(stored.encode()).hexdigest() == PINNED[contract], stored
    assert content["name"] == name, content["name"]
    assert content["description"] == STATEMENT + " " + line, content["description"]
    assert content["imageUri"] == LOGO
    assert content["version"] == "1.0.0"
    assert content["homepage"] == "https://hussain.art"
    assert content["source"]["tools"] == ["SmartPy " + SMARTPY_VERSION]
    # A line break would read as "\n" on an explorer, and a view named here
    # would take the place of the stored token metadata (TZIP-12).
    assert "\\n" not in json.dumps(content)
    assert "views" not in content
    assert ("TZIP-012" in content["interfaces"]) == (contract == "collection")

# The compiler the metadata names is the one that runs here.
assert version("smartpy-tezos") == SMARTPY_VERSION, version("smartpy-tezos")

# A test network's name never reads as the real collection's.
for network, (name, _) in NAMES.items():
    assert network == "mainnet" or name != NAMES["mainnet"][0]
print("metadata ok")
