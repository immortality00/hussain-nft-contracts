"""The compiled contracts expose exactly the planned entry points and views.

Nothing else: no way to change token or contract metadata, to pause or move
anyone's tokens, or to withdraw tez. And what hussain.art reads or sends by
name keeps its field names (TzKT names fields from these annotations, and a
wallet builds a call from them): the sale's `bought` big map, the collection's
editions, the collection's `buy` and the sale's `record`, and the events it
decodes.
"""

import json
import os

import smartpy as sp

from deploy.interface import (
    COLLECTION_ENTRYPOINTS, COLLECTION_VIEWS, PAYOUT_ENTRYPOINTS, PAYOUT_VIEWS, SALE_ENTRYPOINTS,
    SALE_VIEWS, entrypoints, views,
)
from tests.setup import deploy


def annotated(node, annot):
    """The first node of a Micheline type carrying `annot`, or None."""
    if not isinstance(node, dict):
        return None
    if annot in node.get("annots", []):
        return node
    for arg in node.get("args", []):
        found = annotated(arg, annot)
        if found:
            return found
    return None


def fields(node):
    """A record type's fields, in order, as (annotation, type): the pair comb flattened."""
    if node.get("prim") == "pair" and not node.get("annots"):
        return [field for arg in node["args"] for field in fields(arg)]
    kind = " ".join([node["prim"]] + [arg["prim"] for arg in node.get("args", [])])
    return [(node.get("annots", [None])[0], kind)]


def events(code):
    """Each EMIT in the compiled code: its tag and its payload's fields."""
    found = {}

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            if node.get("prim") == "EMIT":
                found[node["annots"][0]] = fields(node["args"][0])
            for arg in node.get("args", []) or []:
                walk(arg)

    walk(code)
    return found


def compiled(scenario_dir, contract_index):
    suffix = "_cont_%d_contract.json" % contract_index
    name = [f for f in os.listdir(scenario_dir) if f.endswith(suffix)][0]
    with open(os.path.join(scenario_dir, name)) as handle:
        return json.load(handle)


@sp.add_test()
def test_interface():
    sc = sp.test_scenario("interface")
    deploy(sc, confirm_minter=False)

    problems = []
    for label, index, want_eps, want_views in [
        ("payout", 0, PAYOUT_ENTRYPOINTS, PAYOUT_VIEWS),
        ("collection", 1, COLLECTION_ENTRYPOINTS, COLLECTION_VIEWS),
        ("sale", 2, SALE_ENTRYPOINTS, SALE_VIEWS),
    ]:
        code = compiled("interface", index)
        if entrypoints(code) != want_eps:
            problems.append("%s entry points: %s" % (label, sorted(entrypoints(code) ^ want_eps)))
        if views(code) != want_views:
            problems.append("%s views: %s" % (label, sorted(views(code) ^ want_views)))
    storage = [part for part in compiled("interface", 2) if part["prim"] == "storage"][0]
    bought = annotated(storage, "%bought")
    want = {
        "prim": "big_map",
        "annots": ["%bought"],
        "args": [
            {"prim": "pair", "args": [{"prim": "nat", "annots": ["%token_id"]},
                                      {"prim": "address", "annots": ["%buyer"]}]},
            {"prim": "nat"},
        ],
    }
    if bought != want:
        problems.append("sale bought map: %s" % bought)
    emitted = events(compiled("interface", 2))
    for tag, want_fields in [
        ("%sale_set", [("%end", "option timestamp"), ("%max_per_wallet", "nat"), ("%price", "mutez"),
                       ("%start", "timestamp"), ("%token_id", "nat")]),
        ("%sold", [("%buyer", "address"), ("%commercial", "bool"), ("%paid", "mutez"),
                   ("%quantity", "nat"), ("%recipient", "address"), ("%token_id", "nat")]),
    ]:
        if emitted.get(tag) != want_fields:
            problems.append("sale %s event: %s" % (tag, emitted.get(tag)))
    collection_code = compiled("interface", 1)
    storage = [part for part in collection_code if part["prim"] == "storage"][0]
    value = annotated(storage, "%editions")["args"][1]
    names = sorted(name for name, _ in fields(value))
    want_names = sorted(["%cap", "%closed", "%commercial", "%commercial_floor", "%floor",
                         "%history_count", "%mint_end", "%minted", "%retired", "%sold"])
    if names != want_names:
        problems.append("collection editions: %s" % names)
    for label, code, entrypoint, want_fields in [
        ("collection", collection_code, "%buy",
         ["%commercial", "%quantity", "%recipient", "%seller", "%token_id"]),
        ("sale", compiled("interface", 2), "%record",
         ["%buyer", "%commercial", "%paid", "%quantity", "%recipient", "%token_id"]),
    ]:
        parameter = [part for part in code if part["prim"] == "parameter"][0]
        node = annotated(parameter["args"][0], entrypoint)
        got = sorted(name for arg in node["args"] for name, _ in fields(arg))
        if got != want_fields:
            problems.append("%s %s parameter: %s" % (label, entrypoint, got))
    collection_events = events(collection_code)
    for tag, want_fields in [
        ("%closed", [("%burned", "nat"), ("%token_id", "nat")]),
        ("%bought", [("%buyer", "address"), ("%commercial", "bool"), ("%created", "nat"),
                     ("%paid", "mutez"), ("%quantity", "nat"), ("%recipient", "address"),
                     ("%seller", "address"), ("%token_id", "nat")]),
    ]:
        if collection_events.get(tag) != want_fields:
            problems.append("collection %s event: %s" % (tag, collection_events.get(tag)))
    if problems:
        raise AssertionError("; ".join(problems))
    print("interface ok")
