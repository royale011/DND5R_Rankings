"""Reconstruct source-only opening leads, never outcomes, for every published identity."""

import json
from collections import Counter

from . import inputs, named_selection, roster_review, wing_staff
from .field_profiles import require
from .live_pilot import ROOT
from .receipt_report import csv
from .validation import digest, encode

# A list of particular retrieval modes worth inspecting. A word in an old
# profile is not by itself an attestation of a cast, acquisition, or use.
TERMS = (
    "Arcane Eye",
    "Find Familiar",
    "Beast Sense",
    "Clairvoyance",
    "Polymorph",
    "Pass without Trace",
    "Dimension Door",
    "Invisibility",
    "Gaseous Form",
    "Scrying",
    "Darkvision",
    "Alter Self",
    "Fly",
    "Animal Shapes",
    "Shapechange",
    "Arcane Gate",
    "Telepathic Bond",
    "Rary's Telepathic Bond",
    "Sending",
    "Message",
)
FIELDS = (
    "known",
    "ritual",
    "shortBook",
    "longBook",
    "free",
    "arcanum",
    "ordinary_prepared",
    "always",
    "written",
)


def names(p, field):
    return tuple(n for n in TERMS if n in (p.get(field) or []))


def rows():
    from strength.resources.cold_cards import options

    snap = roster_review.Snapshot()
    book, _, _, builds, _, proof = roster_review.current_authorities(snap, archive=True)
    snap.verify()
    roster = set(book["verified_files"])
    data = []

    def put(key, kind, level, family, variant, p, source):
        d = level.get("Druid", 0)
        candidate = "check-known-forms" if d >= 8 else "no-druid-flight" if d else ""
        if key == wing_staff.AU:
            candidate = "verify-personal-use"
        data.append(
            dict(
                identity=key,
                kind=kind,
                levels=encode(level).decode(),
                family=family,
                variant=variant,
                form=candidate,
                **{f: "|".join(names(p, f)) for f in FIELDS},
                source=source,
            )
        )

    with inputs.full_vocabulary() as modules:
        for key in sorted(roster - builds.keys()):
            spec = modules[0][key]
            if spec.limit < 10:
                put(key, "outside-career", {}, "", "", {}, "")
                continue
            long_before = len(data)
            for f, (_, choices) in enumerate(
                options(key, 10, 0, 0, variant="same", paid=False)
            ):
                for j, p in enumerate(choices):
                    require(p["level"] == 10, "different level")
                    put(key, "profile", {p["cls"]: p["level"]}, f, j, p, digest(p))
            require(len(data) > long_before, "missing source")
    for key in sorted(builds):
        sample = named_selection._isolated(key, 10)
        require(
            set(builds[key]) == {v["variant"] for v in sample["variants"]},
            "lost named branch",
        )
        for v in sample["variants"]:
            p = v["opening_runtime"]["profile"]
            level = v["typed_build"]["levels"]
            require(
                sum(level.values()) == 10 and level == p["class_levels"], "wrong career"
            )
            put(key, "named", level, "", v["variant"], p, v["card_sha256"])
    require(roster == {r["identity"] for r in data}, "missing role")
    return data, proof


def rules():
    result = {}
    for lang in ("src", "cn"):
        base = ROOT / ("5etools-" + lang) / "data"

        def load(name, kind, base=base):
            return json.loads((base / (name + ".json")).read_bytes())[kind]

        def label(x):
            return x.get("ENG_name", x.get("name"))

        pins = {}
        for source, kind, indices in [
            ("class/class-druid", "classFeature", (24, 25, 28)),
            ("class/class-druid", "subclassFeature", (59, 60, 61, 62, 63)),
            ("class/class-wizard", "subclassFeature", range(99, 106)),
            ("class/class-bard", "classFeature", (39,)),
            ("spells/spells-xphb", "spell", (6, 12, 99, 180, 200, 217, 254, 264)),
            ("bestiary/bestiary-xmm", "monster", (5, 57, 114, 332, 367, 458)),
            ("items", "item", (482,)),
        ]:
            records = load(source, kind)
            for i in indices:
                row = records[i]
                pins[f"{source}/{kind}/{i}"] = [label(row), digest(row)]
        chapter = load("adventure/adventure-drde-bts", "adventureData")[0]["data"][1][
            "entries"
        ][7]["entries"][6]["entries"]
        pins["chapter"] = [digest(chapter[i]) for i in [1, 2, 6, 9, 12, 13]]
        result[lang] = pins
    require(
        all(
            result["cn"][k][0] == r[0]
            for k, r in result["src"].items()
            if k != "chapter"
        ),
        "different translation targets",
    )
    return result


def render():
    data, proof = rows()
    evidence = {
        "publication": proof,
        "records": len(data),
        "scope": "level 10, same, opening, stock 0, no paid opportunity adjustment",
        "rankEligible": False,
        "identities": len({x["identity"] for x in data}),
        "byKind": dict(Counter(x["kind"] for x in data)),
        "sources": rules(),
        "selection": wing_staff.records(),
    }
    return {"leads.csv": csv(data), "sources.json": encode(evidence)}
