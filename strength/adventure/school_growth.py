"""Reconstruct the actual enrolment of the nine official Wizard subclass cards.

Only the same-shelf, original (paid=False) environment is examined here.
Subclass variants (including investments on those cards) are retained. This
does not grant a spell, a spellbook in hand, free uses or a casting slot.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

from . import feat_evidence as feats
from . import field_origins
from . import supplemental_grants as grants
from .card_evidence import AccessSources
from .live_pilot import ROOT, sha
from .validation import digest

CLASS = "5etools-src/data/class/class-wizard.json"
PINS = {
    CLASS: "a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70",
    "docs/work-notes/official-subclass-trial/actor.py": "9e06d94bd1b08f454e2999f84dc584c481f41f16c5cd8ddba10bc25d1d48e77d",
    "docs/work-notes/functional-pilot/recon_cards.py": "3a9bd266a27ebe14ecbdf9ead70a8d0996b4505668ee7314d1bd81f5cfe70a73",
    "docs/work-notes/tier-adventure-days/trial/inputs.py": "847e757d7009406dfa57ad611525b117741d40c4b8d44083fb5ee1e80a9ff001",
}
SCHOOLS = {
    "Abjurer": "A",
    "Conjurer": "C",
    "Diviner": "D",
    "Enchanter": "E",
    "Evoker": "V",
    "Illusionist": "I",
    "Necromancer": "N",
    "Transmuter": "T",
}
LEVELS = range(1, 21)
SHEETS = ("混合卡", "侦察卡")
REPLACEMENT = ("Feather Fall", "Silvery Barbs")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def trace_school(implementation, key, sheet):
    """Observe the point between Savant and ordinary additions in the original loop.

    Run the uncached function, never edit its arguments, locals or memoized
    output. Source bytes, exact boundaries AND the returned cumulative books
    of all earlier levels are checked, not just the final membership set.
    """
    require(sys.gettrace() is None, "run the original producer without a debugger")
    fn = implementation.__wrapped__
    lines, first = inspect.getsourcelines(fn)
    (split,) = [first + i for i, v in enumerate(lines) if v.strip() == "needed=regular-book"]
    (close,) = [first + i for i, v in enumerate(lines) if v.strip() == "last=regular"]
    records = {}

    def receive(frame, event, _):
        if event == "line" and frame.f_lineno in (split, close):
            now = frame.f_locals
            lv = now["level"]
            at = (lv, frame.f_lineno == close)
            require(at not in records and now["key"] == key and now["sheet"] == sheet, "mixed journal")
            records[at] = frozenset(now["book"])
        return receive

    def choose(frame, event, _):
        return receive if event == "call" and frame.f_code is fn.__code__ else None

    sys.settrace(choose)
    try:
        final = fn(key, 20, sheet)
    finally:
        sys.settrace(None)
    require(len(records) == 40 and implementation(key, 20, sheet) == final, "incomplete school trace")
    return records


def growth_cells(history, regular, school, swap):
    """Split disjoint cohorts. A payment made by the scout is a substitution, not a 3rd pick."""
    before = set()
    rows = []
    for level in LEVELS:
        start = set(history[level, False]) if school else before.copy()
        stop = set(history[level, True]) if school else set(regular[level])
        require(before <= start <= stop and regular[level] <= stop, "lost earlier acquisition")
        granted = start - before
        ordinary = stop - start
        if swap and level == 2:
            old, new = REPLACEMENT
            require(old in ordinary and new not in stop, "missing or duplicated exchange position")
            ordinary.remove(old)
            ordinary.add(new)
        rows.append({"level": level, "class": sorted(ordinary), "school": sorted(granted)})
        before = stop
    return rows


def validate_growth(rows, school, slots, counts, prints):
    require(
        [r["level"] for r in rows] == list(LEVELS) and len(counts) == len(slots) == 20,
        "missing or out-of-order Wizard level",
    )
    book = set()
    for r, table, quota in zip(rows, slots, counts, strict=True):
        lv = r["level"]
        bonus = (2 if lv == 3 else int(5 <= lv <= 17 and lv % 2 == 1)) if school else 0
        require(len(r["class"]) == quota and len(r["school"]) == bonus, "incorrect acquisition counts")
        for lane in ("class", "school"):
            for spell in r[lane]:
                require(spell not in book and spell in prints, "duplicate or unavailable print")
                info = prints[spell]
                rank = info["rank"]
                require(
                    type(rank) is int and 1 <= rank <= len(table) and table[rank - 1] > 0,
                    "premature acquisition",
                )
                if lane == "school":
                    require(
                        info["school"] == school and (lv != 3 or rank <= 2), "wrong school or Savant level"
                    )
                book.add(spell)
    return book


def high_choices(rows, mastery, signature, prints):
    """Names alone do not establish the higher-level uses. Require real entries by unlock."""
    for chosen, when, ranks in ((mastery, 18, [1, 2]), (signature, 20, [3, 3])):
        owned = {n for r in rows if r["level"] <= when for lane in ("class", "school") for n in r[lane]}
        require(
            len(chosen) == len(set(chosen)) == 2
            and set(chosen) <= owned
            and sorted(prints[n]["rank"] for n in chosen) == ranks,
            "wrong high-level choice",
        )
        if when == 18:
            require(
                all(prints[n]["time"] == [{"number": 1, "unit": "action"}] for n in chosen),
                "Spell Mastery requires an action",
            )
    return {"mastery": sorted(mastery), "signature": sorted(signature)}


def adept_ledger(modules):
    """Use the real subclass feat payment, not an Evocation spell's name."""
    import casting_book

    reader = AccessSources()
    rule, ref = reader.at("5etools-src/data/book/book-xphb.json", "/bookData/0/data/7/entries/2/entries/2")
    require(
        rule["name"] == "Always-Prepared Spells" and "doesn't count" in rule["entries"][0],
        "check the general always-prepared rule",
    )
    wizard = reader.subject(casting_book.base_subject("Wizard"))
    require(wizard.value["source"] == "XPHB" and not wizard.steps, "foreign Wizard")
    rows = [(f, r) for f, r in grants._feature_rows(reader, wizard) if f["source"] == "XPHB"]
    slots = {lv: feats._slots(reader, wizard, lv, False) for lv in LEVELS}
    access = [(f["level"], r) for f, r in rows if f["name"] == "Spellcasting"]
    asi = [
        (f["level"], r)
        for f, r in rows
        if f["name"] == "Ability Score Improvement"
        and "of your choice for which you qualify" in str(f["entries"])
    ]
    powers = {}
    for name, source, rank, refs in feats._adept_rows(reader):
        chosen = modules[2].inputs.SPELL[name]
        body, spell = reader.spell(chosen)
        require(body == chosen and body["level"] == rank and body["source"] == source, "wrong feat print")
        powers[name] = {"level": rank, "spell": spell, **refs}

    def eligible(card, raw, profile):
        require(raw["evocation"] == profile["evocation"] == bool(card.feat_at), "unverified feat")
        if not card.feat_at:
            return set(), None
        proof = field_origins._evidence(
            card, raw, profile, grants.BASIS, slots, access, asi, card.lv, modules[1]
        )
        named = {n for n, g in powers.items() if slots[card.lv][0][g["level"] - 1]}
        require(
            named <= set(profile["known"])
            and named <= set(raw["known"])
            and all(card.base_access(n, ritual=False) == "塑能专家" for n in named),
            "unwitnessed feat spell",
        )
        return named, proof

    return eligible, {
        "generalRule": ref,
        "class": wizard.raw_ref,
        "spellcasting": access,
        "opportunities": asi,
        "slotRows": {str(k): v[1] for k, v in slots.items()},
        "powers": powers,
    }


def opening(card, raw, profile, declared, eligible):
    """Return the occupied normal slots actually used by this emitted option."""
    level = card.lv
    require(
        card.cls == "Wizard"
        and card.key == declared["identity"]
        and card.sheet == declared["sheet"]
        and all(
            p["cls"] == "Wizard" and p["level"] == level and not p.get("publication") for p in (raw, profile)
        ),
        "changed owner or generator",
    )
    import recon_cards

    mastery, signature = recon_cards.wizard_extra(level, card.sheet)
    require(
        set(mastery) == set(declared["high"]["mastery"] if level >= 18 else [])
        and set(signature) == set(declared["high"]["signature"] if level >= 20 else [])
        and set(raw["mastery"]) == set(profile["mastery"]) == set(mastery)
        and set(mastery + signature) <= set(profile["known"])
        and set(mastery + signature) <= set(raw["known"])
        and all(card.base_access(n, ritual=False) == "精通" for n in mastery),
        "changed high-level declaration",
    )
    regular = tuple(n for n in card.known if n not in card.extra[0])
    capacity = declared["capacity"][level - 1]
    overlap = set(card.known) & set(card.extra[0])
    require(
        len(set(regular)) == len(regular) == raw["prepCapacity"]
        and len(card.known) == len(set(card.known)) == capacity,
        "unwitnessed preparation count",
    )
    if card.key == "Wizard/Abjurer/XPHB" and level >= 10:
        require(
            card.extra[0] == {"Counterspell", "Dispel Magic"} and set(card.extra[0]) <= set(profile["known"]),
            "missing Spell Breaker",
        )
    if overlap:
        require(
            card.key == "Wizard/Abjurer/XPHB"
            and level in (10, 11)
            and card.sheet == SHEETS[1]
            and overlap == {"Dispel Magic"}
            and card.extra[0] == {"Dispel Magic", "Counterspell"}
            and set(card.extra[0]) <= set(raw["known"])
            and capacity == len(regular) + 1,
            "unreviewed overlap",
        )
    else:
        require(len(regular) == capacity, "unexplained missing preparation")
    expected = set(regular)
    if card.sheet == SHEETS[1] and level >= 2:
        old, new = REPLACEMENT
        require(old in expected and new not in expected, "unwitnessed exchange")
        expected.remove(old)
        expected.add(new)
    fields = ("known", "releasable", "longBook", "shortBook", "prepCapacity")
    require(all(raw[k] == profile[k] for k in fields), "changed book or preparation after normalization")
    require(
        set(raw["releasable"]) == expected
        and len(raw["releasable"]) == len(expected)
        and expected <= set(raw["known"]),
        "selected and emitted choices disagree",
    )
    entries = declared["journal"][:level]
    acquired = {s for r in entries for lane in ("class", "school") for s in r[lane]}
    require(
        expected <= acquired and set(raw["shortBook"]) | set(raw["longBook"]) <= acquired,
        "action or preparation not in the reconstructed book",
    )
    require(set(card.extra[3]) == set(declared["added"][level - 1]), "changed subclass additions")
    require(
        not expected.intersection(card.extra[0]) and len(expected) <= capacity,
        "mixed ordinary and fixed preparation",
    )
    fixed = set(card.extra[0]) | set(mastery) | set(signature)
    overlap.update(expected & fixed)
    ordinary = expected - fixed
    require(
        len(ordinary) + len(overlap) == capacity
        and (
            not overlap
            or card.key == "Wizard/Abjurer/XPHB"
            and card.sheet == SHEETS[1]
            and (
                (level in (10, 11) and overlap == {"Dispel Magic"})
                or (level in (18, 19, 20) and overlap == {"Comprehend Languages"})
            )
        ),
        "unexpected overlap",
    )
    entitled, payment = eligible(card, raw, profile)
    # Preserve each permanent acquisition, even when the same name is always
    # prepared through the separately purchased feat. The count belongs to the
    # ordinary list at an eligible window, not a free immediate replacement.
    by_feat = ordinary & entitled
    overlap.update(by_feat)
    ordinary -= entitled
    fixed |= entitled
    require(capacity == len(ordinary) + len(overlap), "double-counted available slot")
    return {
        "ordinary": sorted(ordinary),
        "byFeat": sorted(by_feat),
        "alwaysFromFeat": sorted(entitled),
        "fixedByClass": sorted(set(card.extra[0]) | set(mastery) | set(signature)),
        "featAt": payment["acquiredAt"] if payment else None,
        "mastery": sorted(mastery),
        "overlap": sorted(overlap),
        "unused": capacity - len(ordinary),
        "capacity": capacity,
        "possibleInBook": sorted(acquired - ordinary - fixed) if overlap else [],
    }


def rebuild(modules):
    """Read XPHB rules, the exact selected subclass and all spell prints from this checkout."""
    import actor
    import recon_cards

    from dpr.resource_matrix.model import spell_data

    registry, _, prepare = modules[:3]
    for path, checksum in PINS.items():
        require(sha((ROOT / path).read_bytes()) == checksum, "review new source " + path)
    for module, file in zip((actor, recon_cards, prepare.inputs), list(PINS)[1:], strict=True):
        require(Path(module.__file__).resolve() == ROOT / file, "unreviewed generator path")
    require(
        actor.SCHOOL == SCHOOLS
        and tuple(recon_cards.SHEETS) == SHEETS
        and prepare.inputs.PUBLISHED_REPLACEMENTS["Wizard"] == (REPLACEMENT,),
        "changed authored selections",
    )
    public = AccessSources()
    cls, base = public.class_entry("Wizard", "XPHB")
    (slots,) = [g["rowsSpellProgression"] for g in cls["classTableGroups"] if "rowsSpellProgression" in g]
    counts = cls["spellsKnownProgressionFixed"]
    require(
        counts == [6] + [2] * 19
        and cls["spellsKnownProgressionFixedAllowLowerLevel"]
        and all(tuple(t) == tuple(recon_cards.slots("Wizard", i)) for i, t in enumerate(slots, 1)),
        "changed class progression",
    )
    casting, casting_ref = public.at(CLASS, "/classFeature/16")
    require(
        casting["name"] == "Spellcasting"
        and casting["source"] == "XPHB"
        and casting["level"] == 1
        and "spellbook" in str(casting["entries"]),
        "unbound starting book",
    )
    breaker, breaker_ref = public.at(CLASS, "/subclassFeature/130")
    require(
        breaker["name"] == "Spell Breaker"
        and breaker["source"] == "XPHB"
        and breaker["subclassShortName"] == "Abjurer"
        and breaker["level"] == 10
        and "Counterspell|XPHB" in str(breaker["entries"])
        and "Dispel Magic|XPHB" in str(breaker["entries"])
        and "don't count against the number" in str(casting["entries"]),
        "changed fixed-preparation rule",
    )
    mastery_rule, mastery_ref = public.at(CLASS, "/classFeature/27")
    signature_rule, signature_ref = public.at(CLASS, "/classFeature/29")
    for feature, level, name in [
        (mastery_rule, 18, "Spell Mastery"),
        (signature_rule, 20, "Signature Spells"),
    ]:
        require(
            feature["level"] == level
            and feature["source"] == "XPHB"
            and feature["name"] == name
            and "always have" in str(feature["entries"]),
            "changed always-prepared rule",
        )
    spells = spell_data()
    prints = {}
    paths = {}
    for index in range(26, 35):
        sub, subref = public.at(CLASS, "/subclass/" + str(index))
        key = "Wizard/" + sub["name"] + "/" + sub["source"]
        require(
            sub["className"] == "Wizard" and sub["classSource"] == "XPHB" and registry[key].obj == sub,
            "changed subclass",
        )
        school = SCHOOLS.get(sub["name"])
        require(school or sub["name"] == "Bladesinger", "unexpected Wizard tradition")
        features, _ = public.at(CLASS, "/subclassFeature")
        options = [
            (j, r)
            for j, r in enumerate(features)
            if r["className"] == "Wizard"
            and r["classSource"] == "XPHB"
            and r["subclassSource"] == sub["source"]
            and r["subclassShortName"] == sub["shortName"]
            and r["level"] == 3
        ]
        (entry,) = [r for _, r in options if r["name"] == sub["name"]]
        tagged = {
            a["subclassFeature"].split("|")[0]
            for a in entry["entries"]
            if isinstance(a, dict) and "subclassFeature" in a
        }
        savants = [(j, r) for j, r in options if r["name"].endswith(" Savant") and r["name"] in tagged]
        require(len(savants) == int(bool(school)), "unbound Savant grant")
        savant = None
        if school:
            j, ability = savants[0]
            _, savant = public.at(CLASS, "/subclassFeature/" + str(j))
            text = str(ability["entries"])
            require(
                "school=" + school in text
                and "Choose two" in text
                and "no higher than level 2" in text
                and "new level of spell slots" in text,
                "unreviewed school rule",
            )
        for sheet in SHEETS:
            history = trace_school(actor.acquired_book, key, sheet) if school else {}
            regular = {}
            extra = []
            for lv in LEVELS:
                picked = recon_cards.wizard_book(lv, sheet)
                regular[lv] = set(picked)
                require(len(picked) == len(regular[lv]) == sum(counts[:lv]), "changed regular book")
                add = actor.acquired_book(key, lv, sheet)
                extra.append(sorted(add))
                if school:
                    require(
                        regular[lv] | set(add) == set(history[lv, True]), "earlier school history differs"
                    )
            rows = growth_cells(history, regular, school, sheet == SHEETS[1])
            for cell in rows:
                for name in cell["school"] + cell["class"]:
                    if name in prints:
                        continue
                    chosen = prepare.inputs.SPELL[name]
                    spell, ref = public.spell(chosen)
                    member, why = public.list_member(spell, "Wizard", "XPHB", spells.get(name))
                    require(
                        member
                        and spell == chosen == spells[name][0]
                        and "Wizard" in spells[name][1]
                        and not (spell.get("isReprinted") or spell.get("reprintedAs"))
                        and spell["source"] in ("SCC", "XPHB", "AU")
                        and spell["name"] == name,
                        "unverified Wizard spell " + name,
                    )
                    prints[name] = {
                        "print": ref,
                        "membership": member,
                        "reason": why,
                        "source": spell["source"],
                        "rank": spell["level"],
                        "school": spell["school"],
                        "time": spell["time"],
                    }
            validate_growth(rows, school, slots, counts, prints)
            high = high_choices(rows, *recon_cards.wizard_extra(20, sheet), prints)
            paths[key, sheet] = {
                "high": high,
                "identity": key,
                "sheet": sheet,
                "school": school,
                "subclassRef": subref,
                "savantRef": savant,
                "journal": rows,
                "added": extra,
                "capacity": cls["preparedSpellsProgression"],
            }
    return paths, {
        "classRef": base,
        "spellcasting": casting_ref,
        "spellBreaker": breaker_ref,
        "masteryRef": mastery_ref,
        "signatureRef": signature_ref,
        "prints": prints,
        "books": [{"path": v, "sha256": digest(v)} for v in paths.values()],
        "sources": PINS,
    }
