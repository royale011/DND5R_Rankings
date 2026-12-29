"""Read the printed feature tree, not a union of the participants' abilities."""

from __future__ import annotations
from functools import lru_cache
from fractions import Fraction
from types import MappingProxyType
import lzma, json, hashlib
from strength.adventure.validation import digest
from strength.adventure.chain_catalog import require
from strength.storage import ROOT

# This names the rules implemented by the event producers. Ownership comes
# from the actual signed class, subclass, acquisition and profile below.
EVENTS = {
    "disciple": "Disciple of Life",
    "preserve": "Preserve Life",
    "blessed": "Blessed Healer",
    "empowered": "Empowered Evocation",
    "potent": "Potent Cantrip",
    "sculpt": "Sculpt Spells",
}
COMMON = frozenset(("event", "debit", "slot", "cast"))
HISTORY = ROOT / "docs/work-notes/increment-20261229/field.json.xz"


@lru_cache(1)
def originals():
    values = json.loads(lzma.decompress(HISTORY.read_bytes()))
    return {name: row["cards"] for name, row in values["initial"].items()}


def reachable(source, subject, level):
    cls = subject["className"]
    sub = subject["shortName"]
    src = subject["source"]
    base = subject["classSource"]
    index = {}
    for i, x in enumerate(source["subclassFeature"]):
        if (
            x.get("className"),
            x.get("classSource"),
            x.get("subclassShortName"),
            x.get("source"),
        ) != (cls, base, sub, src):
            continue
        address = "|".join((x["name"], cls, base, sub, src, str(x["level"])))
        require(address not in index, "ambiguous feature")
        index[address] = (i, x)
    reached = {}

    def visit(uid, ancestor=None):
        require(uid in index, "unknown feature")
        i, feature = index[uid]
        if feature["level"] > level or uid in reached:
            return
        reached[uid] = (i, feature, ancestor)

        def follow(body):
            if isinstance(body, list):
                for obj in body:
                    follow(obj)
            elif isinstance(body, dict):
                if body.get("type") == "refSubclassFeature":
                    visit(body["subclassFeature"], uid)
                for child in body.values():
                    follow(child)

        follow(feature["entries"])

    for parent in subject["subclassFeatures"]:
        visit(parent if isinstance(parent, str) else parent["subclassFeature"])
    return reached


@lru_cache(None)
def authority(actor, level=13):
    if "/" not in actor:
        return MappingProxyType({})
    require(
        actor in originals() and type(level) is int and 1 <= level <= 13,
        "unregistered career",
    )
    cls, sub, src = actor.split("/")
    record = originals()[actor]
    pin = record["authority"]
    book = ROOT / f"5etools-src/data/class/class-{cls.lower()}.json"
    data = book.read_bytes()
    require(hashlib.sha256(data).hexdigest() == pin["source"], "edited class book")
    source = json.loads(data)
    [row] = [
        x
        for x in source["subclass"]
        if x["name"] == sub
        and x["source"] == src
        and x["className"] == cls
        and digest(x) == pin["grant"]
    ]
    [base] = [x for x in source["class"] if digest(x) == pin["base"]]
    require(
        base["source"] == row["classSource"]
        and base["name"] == cls
        and row["shortName"] == pin["short"],
        "different career",
    )
    starts = [
        int(x["classFeature"].split("|")[3])
        for x in base["classFeatures"]
        if isinstance(x, dict) and x.get("gainSubclassFeature")
    ]
    result = {}
    for uid, (i, entry, ancestor) in reachable(source, row, level).items():
        h = digest(entry)
        require(
            entry["level"] >= min(starts)
            and [entry["name"], entry["level"], h] in pin["features"],
            "unproved unlock",
        )
        for code, name in EVENTS.items():
            if name == entry["name"]:
                require(code not in result, "event rule ambiguous")
                result[code] = (uid, i, h, ancestor)
    return MappingProxyType(result)


def check(actor, slot, sequence, *, profile=None, share=None, card=None, level=13):
    grants = authority(actor, level)
    if "/" in actor:
        signed = originals()[actor]
        if card is not None:
            require(
                card.school == signed["authority"]["short"]
                and card.training == ((actor.split("/")[0], level),),
                "wrong sheet",
            )
        if profile is not None:
            rows = sorted(signed["profiles"], key=lambda q: q[1])
            require(
                type(profile) is int
                and 0 <= profile < len(rows)
                and Fraction(rows[profile][0]) * 10**12 == share,
                "unbound paid profile",
            )
    for item in sequence:
        require(isinstance(item, (list, tuple)) and len(item) > 1, "invalid event")
        tag, owner = item[:2]
        if tag in COMMON:
            continue
        require(
            type(owner) is int and owner == slot and tag in grants,
            "feature unavailable to creature",
        )
        if tag == "sculpt":
            require(
                len(item) == 5
                and len(set(item[-1])) == len(item[-1]) <= item[-2] + 1
                and owner not in item[-1],
                "bad protection",
            )
    return grants
