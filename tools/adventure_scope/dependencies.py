"""Exact only for the two sealed local action sets. No equivalence of character sheets."""

import json
from collections import defaultdict
from math import prod
from pathlib import Path

import batch

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, verify_bundle

ROLES = ("Wizard", "Cleric", "Warlock", "Rogue")
# A label used by a team plan must be kept even if no individual pays for it.
COMMON = {
    "Mage Armor",
    "Sacred Flame",
    "Ray of Frost",
    "Eldritch Blast",
    "Healing Word",
    "Light",
    "Hypnotic Pattern",
}
MENU = {
    "3A": COMMON | {"Invisibility", "Guidance", "Hex", "Mage Hand"},
    "2A": COMMON
    | {
        "Fireball",
        "Shield",
        "Web",
        "Magic Missile",
        "Command",
        "Cure Wounds",
        "Aid",
        "Spare the Dying",
    },
}
# These can be omitted only from the local *mechanical* partition. Each full
# sheet, its legal access and spell list stay attached to its own return.
SPELL_FIELDS = {"known", "shortBook", "longBook", "releasable", "ritual", "evocation"}
S = 10**12


def relevant(profile, rules, day):
    focus = MENU[day]
    result = {k: v for k, v in profile.items() if k not in SPELL_FIELDS}
    grant = {k: v for k, v in rules.items() if json.loads(k)[-1] in focus}
    selected = {
        k: sorted(set(profile[k]) & focus) for k in SPELL_FIELDS - {"evocation"}
    }
    if profile["cls"] == "Wizard":
        # Includes its potential damage effects until independently excluded.
        result["evocation"] = profile["evocation"]
    return result, selected, grant


def cards(root, day):
    n = 11 if day == "3A" else 5
    path = root / ("eleven" if n == 11 else "five")
    p = path / (path / "ref").read_text()
    verify_bundle(p, p.name)
    return json.loads((p / "packet.json").read_bytes())["selections"]


def compile_cards(rows, day):
    files = defaultdict(list)
    for key, r in rows.items():
        name = r["identity"]
        p = r["profile"]
        i = r["family"]
        require(
            name in ROLES
            and name == p["cls"]
            and len(files[name]) == i
            and key == f"{name}:{r['level']}:0:0:{i}:0"
            and not p["gear"]
            and not r["stock"]
            and not r["paid"],
            "invalid rule scope",
        )
        identity = digest(r)
        fact = (
            relevant(p, r["rules"], day),
            r["classFeatures"],
            r["access"].get("classCantrips"),
        )
        # The bearer of the map can change payment and item evidence. Never
        # translate the authority's before/after version from a different hand.
        active = identity if day == "3A" and name == "Warlock" else digest(fact)
        capacity = bool(
            name == "Cleric"
            and {"Aid", "Healing Word"} <= set(p["known"])
            and p["slots"][0] > 0
            and p["slots"][1] > 0
        )
        files[name].append([identity, active, round(r["familyWeight"] * S), capacity])
    for name in ROLES:
        count = 1 if name == "Rogue" else (4 if day == "2A" else 6)
        require(
            len(files[name]) == count and sum(q[2] for q in files[name]) == S,
            "missing profiles or weights",
        )
    if day == "2A":
        files["Ref"] = [["ordinary", "ordinary", S, False]]
    return dict(files)


def select(files, ref, pick):
    for role, h in zip(ROLES, pick, strict=True):
        if ref and role == "Cleric":
            role = "Ref"
        require(type(h) is int and 0 <= h < len(files[role]), "foreign hand")
        yield files[role][h]


def program(day, evidence, declared, control):
    if day == "3A":
        require(
            not control and declared in ("parent", "fixed", "orders", "team"),
            "unverified post",
        )
        return declared
    require(day == "2A" and declared in ("brief", "spend"), "unknown reservation")
    return "spend" if declared == "spend" or evidence and not control else "last"


def group(files, day, ids, policy, *, cross=True):
    ref = ids[0] < 96
    groups = defaultdict(list)
    for card in batch.hands(day, ids[0]):
        entry = list(select(files, ref, card))
        plan = program(day, entry[1][3], policy, ref)
        # Group only inside the input scenario and actual team order. The
        # party decision and all other members belong to the cost key.
        token = (tuple(q[1] for q in entry), plan, ref)
        if not cross:
            owner = 1 if day == "2A" else 2
            token += (tuple(q[0] for i, q in enumerate(entry) if i != owner),)
        groups[token].append((card, prod(q[2] for q in entry)))
    require(
        sum(m for group in groups.values() for _, m in group) == S**4, "wrong team mass"
    )
    return list(groups.values())


if __name__ == "__main__":
    import sys

    work = Path(sys.argv[1])
    for day, idx, policy in [
        ("2A", 0, "brief"),
        ("2A", 96, "brief"),
        ("3A", 500, "team"),
    ]:
        f = compile_cards(cards(work, day), day)
        print(
            day,
            idx,
            {k: len({q[1] for q in lst}) for k, lst in f.items()},
            [len(group(f, day, (idx,), policy, cross=flag)) for flag in (False, True)],
        )
