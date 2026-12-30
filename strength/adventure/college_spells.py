"""Correct three UA spell tables before preparing a fresh card.

The published inputs v1 stay reproducible. This source-specific producer must
run in an isolated process, just like inputs.full_vocabulary. It does not sign
a history of ordinary spell acquisitions or grant a runtime casting route.
"""

import json
import re
from functools import cache

from . import inputs
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha

UA = "UA2021MagesOfStrixhaven"
SOURCE = (
    "5etools-unearthed-arcana/subclass/Unearthed Arcana 2021 - Mages of Strixhaven.json"
)
HASH = "18f5cfa2d28b35fb818228a03327dd90576da0c0b2a2e6858f830be256647a7f"
XPHB = "5etools-src/data/spells/spells-xphb.json"
EDITION = "college-spell-input-v2"
COLLEGES = {
    "Lorehold": (
        1,
        1,
        ("Bard", "Warlock", "Wizard"),
        ("Sacred Flame", "Comprehend Languages"),
    ),
    "Quandrix": (8, 14, ("Sorcerer", "Wizard"), ("Guidance", "Guiding Bolt")),
    "Witherbloom": (
        16,
        26,
        ("Druid", "Warlock"),
        ("Spare the Dying", "Cure Wounds", "Inflict Wounds"),
    ),
}
TARGETS = {
    f"{c}/Mage of {name} (UA)/{UA}": name
    for name, (_, _, classes, _) in COLLEGES.items()
    for c in classes
}


@cache
def table(name):
    raw = (ROOT / SOURCE).read_bytes()
    require(sha(raw) == HASH, "review changed Strixhaven printing")
    doc = json.loads(raw)
    row, feature, classes, initial = COLLEGES[name]
    master = doc["subclass"][row]
    copies = [
        s for s in doc["subclass"] if s["name"] == master["name"] and s.get("_copy")
    ]
    require(
        master["className"] == "Generic"
        and {s["className"] for s in copies} == set(classes)
        and all(
            all(
                s["_copy"][k] == master[k]
                for k in ("name", "shortName", "className", "source")
            )
            for s in copies
        ),
        "foreign college map",
    )
    first = master["subclassFeatures"][0]

    def uid(f):
        return "|".join([f["name"], "Generic", "Generic", master["shortName"], UA, "1"])

    (root,) = [
        f
        for f in doc["subclassFeature"]
        if f["level"] == 1
        and f["subclassShortName"] == master["shortName"]
        and uid(f) == first
    ]
    grant = doc["subclassFeature"][feature]
    require(
        grant["name"] == name + " Spells"
        and grant["source"] == UA
        and grant["level"] == 1
        and any(
            isinstance(v, dict) and v.get("subclassFeature") == uid(grant)
            for v in root["entries"]
        ),
        "unlinked initial feature",
    )
    entries = grant["entries"]
    require(
        all(n.lower() in entries[1].lower() for n in initial)
        and (
            "prepare them as normal" in entries[2]
            if "Wizard" in classes
            else "always have the spells prepared" in entries[2]
        ),
        "check book treatment",
    )
    book = json.loads((ROOT / XPHB).read_bytes())["spell"]
    names = {s["name"].lower(): s["name"] for s in book}
    (tab,) = [
        s
        for s in entries
        if isinstance(s, dict) and s.get("caption") == name + " Spells"
    ]
    printed = {
        int(level[:-2]): tuple(
            names[s.lower()] for s in re.findall(r"\{@spell ([^}]+)\}", spells)
        )
        for level, spells in tab["rows"]
    }
    require(
        list(printed) == [3, 5, 7, 9]
        and all(len(g) == 2 for g in printed.values())
        and all(n.lower() in names for n in initial),
        "missing printed names",
    )
    typed = master["additionalSpells"][0]["known"]
    delta = tuple(
        level
        for level, items in printed.items()
        if [n.lower() for n in items] != typed[str(level)]
    )
    require(
        delta == ((3, 5, 7, 9) if name == "Quandrix" else ()),
        "refresh comparison of typed and printed spells",
    )
    # The bundle unlocks at 3. Later spells are granted by the first
    # feature's level table, not new subclass features at 5, 7 and 9.
    return tuple((3, n) for n in initial) + tuple(
        (k, n) for k, g in printed.items() for n in g
    )


def grants(identity, level):
    require(
        identity in TARGETS and type(level) is int and 1 <= level <= 20,
        "unreviewed character",
    )
    profile = TARGETS[identity]
    wizard = identity.startswith("Wizard/")
    rows = [n for l, n in table(profile) if l <= level]
    return {
        "cantrip": rows[:1],
        "book": rows[1:] if wizard else [],
        "learned": (
            rows[1:]
            if identity.split("/")[0] in {"Sorcerer", "Bard", "Warlock"}
            else []
        ),
        "always": rows[1:] if identity.startswith("Druid/") else [],
    }


def produce(identity, level, **kwargs):
    """Generate new inputs from the old generator, replacing only the selected spell grant.

    Retain the original ordinary choices, including any overlaps. A paid
    duplicate remains occupied rather than granting a free substitution.
    """
    if identity not in TARGETS or level < 3:
        return inputs.produce(identity, level, **kwargs)
    from strength.resources.cold_cards import modules

    _, character, prepare, *_ = modules()
    import character_spells

    ordinary = character.loadout
    require(ordinary is character_spells.loadout, "unrecognized character generator")
    lane = grants(identity, level)
    import casting_book

    original_grants = casting_book.grant_rows(identity)
    seen = []

    @cache
    def load(key, lv, *args, **opts):
        if key != identity:
            return ordinary(key, lv, *args, **opts)
        g = grants(key, lv)
        picked, fixed, free, extra, book, cantrips, once = ordinary(
            key, lv, *args, **opts
        )
        require(
            set(fixed)
            == {
                spell
                for at, kind, spell in original_grants
                if at <= lv and kind == "always"
            },
            "unrelated fixed grant present",
        )
        # The legacy sheet API combines these two columns. Keep their
        # distinct acquisition bases in the new, mandatory evidence.
        added = frozenset(g["always"] + g["learned"])
        learned = book | frozenset(g["book"])
        bonus = frozenset(g["cantrip"])
        if lv == level:
            seen.append(
                {
                    "ordinary": list(picked),
                    "alsoGranted": sorted(set(picked) & added),
                    "bookBefore": sorted(book),
                    "addedToBook": sorted(learned - book),
                    "cantrips": sorted(cantrips),
                    "originalFixed": sorted(fixed),
                }
            )
        return picked, added, free, extra, learned, cantrips | bonus, once

    prepare.spellmetadata.cache_clear()
    character.loadout = load
    try:
        data = inputs.produce(identity, level, **kwargs)
    finally:
        character.loadout = ordinary
        prepare.spellmetadata.cache_clear()
    require(seen, "no authorized input construction")
    data["input_edition"] = EDITION
    data["college"] = {
        "source": SOURCE,
        "sha256": HASH,
        "name": TARGETS[identity],
        "feature": COLLEGES[TARGETS[identity]][1],
        "level": level,
        "grants": lane,
        "choices": seen,
        "priorProducer": data["producer_sha256"],
        "rankEligible": False,
    }
    data["producer_sha256"] = sha((HERE / "college_spells.py").read_bytes())
    return data
