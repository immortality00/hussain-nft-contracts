"""The contracts' own TZIP-16 metadata, stored on-chain and fixed at deployment.

There is no entry point to change it: TZIP-12 tells indexers to prefer views
named in this metadata over the stored token metadata, so editable contract
metadata could change how every artwork's metadata is shown.
"""

import json

import smartpy as sp

SMARTPY_VERSION = "0.25.3"
REPO = "https://github.com/immortality00/hussain-nft-contracts"

# Hussain's statement (2026-11-29): the first words anyone reading these contracts sees, on an explorer or in
# this source. The same words open the Hussain.Art Collector Licence v2.0 that every artwork carries, and every
# artwork's own metadata. One paragraph: the description is JSON, where a line break reads as "\n" (2026-12-01).
STATEMENT = (
    "Every work is a decision — light, movement, a moment that does not return, composed and held. "
    "Minted here, it becomes a single record on the chain, registered by the artist and carried by its collector. "
    "To collect the Artwork is to hold that record, to witness the efforts, the struggles, the years of training "
    "and failing, the evolution and the soul of the creator."
)

# The logo marketplaces show for the collection: deploy/logo.png, pinned on IPFS. The link is the file's own raw
# CIDv1, so it can only ever mean these exact bytes (tests/test_metadata.py works it out again from the file).
LOGO = "ipfs://bafkreicnbwhvv72hdvlf4gye2uvhmrzz6eacsavhban6px6lox3hozwpge"


def utf8(text):
    """UTF-8 bytes of `text`, as SmartPy bytes."""
    return sp.bytes("0x" + text.encode("utf-8").hex())


def _common(name, description, interfaces):
    return {
        "name": name,
        "description": STATEMENT + " " + description,
        "version": "1.0.0",
        "homepage": "https://hussain.art",
        "imageUri": LOGO,
        "authors": ["Hussain Marzooq <https://hussain.art>"],
        "license": {"name": "MIT"},
        "interfaces": interfaces,
        "source": {"tools": ["SmartPy " + SMARTPY_VERSION], "location": REPO},
    }


def collection_metadata(name, description):
    content = _common(name, description, ["TZIP-012", "TZIP-016", "TZIP-021"])
    content["permissions"] = {
        "operator": "owner-or-operator-transfer",
        "receiver": "owner-no-hook",
        "sender": "owner-no-hook",
    }
    return content


def plain_metadata(name, description):
    """The sale, offers and payout contracts' metadata: no tokens, no views."""
    return _common(name, description, ["TZIP-016"])


def exact_text(content):
    """The very text stored on-chain (tests/test_metadata.py pins every mainnet one)."""
    return json.dumps(content, ensure_ascii=False, separators=(",", ":"))


def on_chain(content):
    """The metadata big map holding `content` itself (TZIP-16 tezos-storage)."""
    return sp.big_map({"": utf8("tezos-storage:content"), "content": utf8(exact_text(content))})
