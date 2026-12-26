"""Bind conditional aid to the L7 card, its actual class levels and the publication of a grant."""

import json
from collections import Counter
from fractions import Fraction as F
from typing import NamedTuple
from unittest.mock import patch

from strength.adventure import inputs, mine_groups
from strength.adventure import social_roster as roster
from strength.adventure.chain_catalog import read, require
from strength.adventure.field_challenges import Check
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

RULES = (
    (
        "adventure/adventure-jttrc.json",
        "/adventureData/0/data/7/entries/7/entries/1/entries/0",
        "c0345c550b0ca9e5e01aee453b23ac3453b3ab4aab5686a23e59ed80b71a7756",
    ),
    (
        "adventure/adventure-jttrc.json",
        "/adventureData/0/data/7/entries/7/entries/2/entries/1/entries/2",
        "082b8d9b71b04cda8d40045b088cc1f8980ebb019281211ffb9fe92864252625",
    ),
    (
        "class/class-artificer.json",
        "/classFeature/7",
        "b6b1b76983d79c74c89d75f94d892207f6d5568a88f4a93a644b852d4626b68d",
    ),
    (
        "class/class-bard.json",
        "/classFeature/28",
        "3ad86ef5a32cb057e5bb2a4bcdd4d553449af86cdc9f3f8ecead01d5d64e1377",
    ),
    (
        "class/class-fighter.json",
        "/classFeature/27",
        "0cece08209f19cee736f2266686b51e273ad6c12b52a6468a83157f50d83fbbe",
    ),
    (
        "class/class-bard.json",
        "/class/1",
        "7d0b2de1b92f928da71afe3e37dd2d73d74833456e22a6d61cdad872e93e5279",
    ),
    (
        "class/class-fighter.json",
        "/class/1",
        "9f4accc7e1e8979cffaa7902c09f3a6f93c48904c949594afc44e11775262c8e",
    ),
    (
        "spells/spells-xphb.json",
        "/spell/171",
        "0bc91bb41b340340221573d6cb4e76971acfc766d760e1656d161626b4d90d03",
    ),
)
PRINTS = {"Artificer": "EFA", "Bard": "XPHB", "Fighter": "XPHB"}


class Supply(NamedTuple):
    wind: int = 0
    die: int = 0
    grants: int = 0
    flash: int = 0
    spell: str = ""


class Person(NamedTuple):
    check: Check
    supply: Supply


def sources():
    require(
        all(digest(read(f, p)) == sig for f, p, sig in RULES),
        "verify claim, order, ability and cost again",
    )
    return RULES


def from_levels(levels, cha, intel, guide=""):
    b = levels.get("Bard", 0)
    w = levels.get("Fighter", 0)
    require(sum(levels.values()) == 7 and min(levels.values()) >= 1, "different level")

    def cell(cls, level):
        k = read("class/class-" + cls + ".json", "/class/1")
        return k["classTableGroups"][0]["rows"][level - 1][0]

    faces = cell("bard", b)["toRoll"][0]["faces"] if b else 0
    return Supply(
        int(cell("fighter", w)) if w >= 2 else 0,
        faces,
        max(1, cha) if faces else 0,
        max(1, intel) if levels.get("Artificer", 0) >= 7 else 0,
        guide,
    )


def named(src, record, careers):
    key = record["key"], record["variant"]
    card = roster.named_cards.card(src / "hands/cards", key[0], 7, key[1])
    levels = Counter(careers[key].classes[:7])
    require(
        levels == card["levels"] and digest(card) == record["source"],
        "named build changed",
    )
    spells = card["spells"]
    grant = ""
    if "Guidance" in spells["prepared"].get("Artificer", ()):
        require(levels["Artificer"] >= 1, "no tool casting")
        grant = "tools"
    if "Guidance" in spells["limited_uses"].get("Magic Initiate (Druid)", ()):
        require(not grant, "different origin")
        grant = "initiate"
    supply = from_levels(
        levels, card["modifiers"]["cha"], card["modifiers"]["int"], grant
    )
    pools = card["resource_pools"]
    if supply.die:
        inspiration = pools["bardic_inspiration"]
        require(
            (supply.grants, supply.die) == (inspiration["count"], inspiration["die"]),
            "wrong Bard level",
        )
    if supply.wind:
        require(pools["second_wind"]["long"] == supply.wind, "wrong Fighter level")
    if supply.flash:
        require(
            pools["flash_of_genius"]["long"] == supply.flash, "wrong Artificer level"
        )
    return supply


def capture(src):
    sources()
    require(
        mine_groups.trial.read(src)
        == (mine_groups.PUBLIC / mine_groups.PANEL).read_bytes(),
        "old hands",
    )
    hands = [
        q
        for q in json.loads((src / "hands/openings.json").read_bytes())
        if q["level"] == 7
    ]
    units = {}
    careers = roster.admitted()
    families = {q["key"] for q in hands if q["role"] != "build" and q["cls"] in PRINTS}
    with (
        inputs.full_vocabulary() as modules,
        patch.dict(modules[2].inputs.SKILLS, roster.EXTRA),
    ):
        try:
            for key in sorted(families):
                entry = modules[0][key]
                print_edition = entry.obj.get("classSource", entry.source)
                indexed = {q["source"] for q in hands if q["key"] == key}
                receipts = set()
                for _, (card,) in options(key, 7, 0, 0):
                    fingerprint = digest(card)
                    receipts.add(fingerprint)
                    cls = card["cls"]
                    require(cls == entry.cls and cls in PRINTS, "unexpected progress")
                    if print_edition != PRINTS[cls]:
                        # No automatic cross-print grant for old or UA subclasses.
                        units[fingerprint] = (print_edition, "unverified", Supply())
                        continue
                    b = from_levels({cls: 7}, card["stat"][5], card["stat"][3])
                    require(b.die == card["inspire"], "different die")
                    units[fingerprint] = (print_edition, "reviewed", b)
                require(indexed == receipts, "unmatched role")
        finally:
            modules[2].normal.cache_clear()
    out = {}
    for q in hands:
        k = q["key"], q["role"], q["variant"]
        if q["role"] == "build":
            evidence = ("career", "reviewed", named(src, q, careers))
        else:
            evidence = units.get(q["source"], ("", "outside", Supply()))
        require(out.setdefault(k, evidence) == evidence, "split the profile first")
    return encode([[k, *z] for k, z in sorted(out.items())])


def prepare(raw):
    groups = mine_groups.trial.decode(
        (mine_groups.PUBLIC / mine_groups.PANEL).read_bytes()
    )
    offered = {}
    for k, edition, status, supply in json.loads(raw):
        who = tuple(k)
        grant = Supply(*supply)
        require(
            who in groups
            and who not in offered
            and status in ("outside", "unverified", "reviewed"),
            "different population",
        )
        require(
            grant.die in (0, 6, 8)
            and grant.grants == (4 if grant.die else 0)
            and grant.flash in (0, 4)
            and grant.wind in (0, 2, 3)
            and grant.spell in ("", "tools", "initiate"),
            "unverified budget",
        )
        require(
            status == "reviewed"
            and (edition == "career" or edition == PRINTS.get(who[0].split("/")[0]))
            if any(grant)
            else status != "reviewed" or edition == "career",
            "unwitnessed grant",
        )
        bag = Counter()
        for hand, mass in groups[who]:
            check = max((hand.speak, hand.press), key=mine_groups.trial.priority)
            bag[Person(check, grant)] += mass
        require(sum(bag.values(), F()) == 1, "wrong weight")
        offered[who] = tuple(sorted(bag.items()))
    require(offered.keys() == groups.keys(), "partial domain")
    return offered
