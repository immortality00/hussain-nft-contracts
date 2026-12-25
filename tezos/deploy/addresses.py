"""Tezos addresses: checking one somebody typed, and reading one out of storage bytes."""

import hashlib

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
PREFIXES = {"tz1": "06a19f", "tz2": "06a1a1", "tz3": "06a1a4", "tz4": "06a1a6", "KT1": "025a79"}
WALLETS = ("tz1", "tz2", "tz3", "tz4")  # in the order of their tags in binary: 0, 1, 2, 3


def base58check(prefix_hex, payload):
    data = bytes.fromhex(prefix_hex) + payload
    data += hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    number, out = int.from_bytes(data, "big"), ""
    while number:
        number, rest = divmod(number, 58)
        out = ALPHABET[rest] + out
    return out  # no leading zero byte to write: every prefix here starts above 0


def is_address(text, kinds):
    """Whether `text` is a plain address of one of `kinds`: every letter right (the last
    four bytes are a checksum) and no entry point after it (KT1...%name)."""
    number = 0
    for letter in text:
        if letter not in ALPHABET:
            return False
        number = number * 58 + ALPHABET.index(letter)
    if number >= 256 ** 27:
        return False
    payload = number.to_bytes(27, "big")[3:23]
    return any(text == base58check(PREFIXES[kind], payload) for kind in kinds)


def address_text(node, kind):
    """An address or key hash from storage as tz1/KT1 text, whether written as text or
    bytes. Bytes that aren't a plain address stay bytes, which equal no address."""
    if "string" in node:
        return node["string"]
    raw = bytes.fromhex(node["bytes"])
    if kind == "key_hash":
        raw = b"\0" + raw
    if len(raw) == 22 and raw[0] == 0 and raw[1] < len(WALLETS):
        return base58check(PREFIXES[WALLETS[raw[1]]], raw[2:])
    if len(raw) == 22 and raw[0] == 1 and raw[21] == 0:
        return base58check(PREFIXES["KT1"], raw[1:21])
    return node["bytes"]
