"""Two explicit planning questions before contact. Never grant a cast or an encounter result."""

import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from math import prod
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.inputs import full_vocabulary
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

S = 10**12
SPELLS = {
    1: ("Aid", "3661289f26a3cbb6d51fcbdd463eba50c8368dc9cdcc3fe3b55b6dea0e15a044"),
    180: (
        "Healing Word",
        "741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7",
    ),
    220: (
        "Magic Missile",
        "19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d",
    ),
    304: ("Shield", "181c80566240abc9bf959575073673925771b692927c47f2617164df0c97f86f"),
}


def verify_sources():
    for i, (name, stamp) in SPELLS.items():
        x = read("spells/spells-xphb.json", "/spell/" + str(i))
        require(x["name"] == name and digest(x) == stamp, "spell changed")
    h = read("class/class-warlock.json", "/subclassFeature/80")
    require(
        digest(h) == "f85d1f2e86aae87f51c5b1832281db5da78ff0dfea7c92220379085da4c8eeb3",
        "changed ability",
    )


def available(n, actor):
    # A full opening with a free hand and ordinary, non-priced materials.
    # Both spells must be separately affordable for this *declaration*.
    known = set(actor["known"])
    hp = actor["hp"]
    slots = actor["slots"]
    word = hp > 0 and "Healing Word" in known and slots[0] > 0
    both = word and "Aid" in known and slots[1] > 0
    missile = hp > 0 and {"Shield", "Magic Missile"} <= known and slots[0] > 0
    if word:
        require(actor["cls"] in ("Bard", "Cleric", "Druid"), "unverified grant")
    if both:
        require(actor["cls"] == "Cleric", "new dual grant")
    if n == 5:
        return int(both), int(missile)
    return int(word), 0


def decision(n, own, partners, evidence):
    # The three partners are roles, not omniscient actor objects. The list of
    # declarations represents what was said before separating.
    if n == 5:
        if not own[1]:
            return ("no-offensive-choice",)
        return ("spend" if any(partners) and evidence else "last",)
    if not evidence:
        return ("stay",)
    # Look at each possible partner for the Warlock. Cover for *both* pairs
    # is required by this one conservative alternative. We do not move anyone.
    pool = own[0]
    offers = tuple(
        i
        for i, h in enumerate(partners)
        if (pool or h) and any(t for j, t in enumerate(partners) if j != i)
    )
    return ("offer", *offers) if offers else ("stay",)


def summarize(n, crew, subject):
    labels = sorted(set(crew) - {"featured"})
    require(
        len(labels) == 13 and len(list(combinations(labels, 3))) == 286, "other roster"
    )
    out = []
    for friends in combinations(labels, 3):
        groups = defaultdict(int)
        base = Counter()
        total = 0
        for cards in product(crew[subject], *(crew[q] for q in friends)):
            mass = prod(t[0] for t in cards)
            inputs = tuple(t[1] for t in cards)
            companions = tuple(v[0] for v in inputs[1:])
            state = (inputs[0], companions)
            answer = decision(n, *state, True)
            no_info = decision(n, *state, False)
            groups[state] += mass
            base[answer] += mass
            total += 1
            require(no_info == decision(n, inputs[0], (0, 0, 0), False), "leaked plans")
        require(sum(base.values()) == S**4, "hand weight")
        out.append(
            [friends, total, [[a, b, mass] for (a, b), mass in sorted(groups.items())]]
        )
    return out


def compact(n, crew, subject):
    """First fold *local* options with the same commitment, then multiply
    the original shares. Never split a weight over the number of variants."""
    labels = sorted(set(crew) - {"featured"})
    signals = {}
    for role, cards in crew.items():
        q = Counter()
        for mass, state in cards:
            q[state[0]] += mass
        signals[role] = q
    hero = Counter()
    for mass, state in crew[subject]:
        hero[state] += mass
    result = []
    for friends in combinations(labels, 3):
        units = []
        for focus in sorted(hero):
            for allies in product(*(sorted(signals[p]) for p in friends)):
                mass = hero[focus] * prod(
                    signals[name][flag]
                    for name, flag in zip(friends, allies, strict=True)
                )
                units.append([focus, allies, mass])
        count = prod(len(crew[k]) for k in (subject, *friends))
        result.append([friends, count, units])
    return result


def analyze(n, rows):
    require(n in (5, 11), "no decision rule")
    counts = Counter()
    shared = {}
    omissions = defaultdict(set)
    crews = set()
    for friends, positions, units in rows:
        require(
            tuple(friends) not in crews
            and len(friends) == len(set(friends)) == 3
            and positions > 0,
            "overlap",
        )
        crews.add(tuple(friends))
        counts["positions"] += positions
        counts["local"] += len(units)
        require(sum(v[-1] for v in units) == S**4, "omitted cards")
        for focus, companions, mass in units:
            key = tuple(focus), tuple(companions)
            action = decision(n, *key, True)
            require(shared.setdefault(key, action) == action, "shared action differs")
            omissions[key[0]].add(action)
            no = decision(n, *key, False)
            if no != action:
                counts["influence"] += mass
            if n == 11 and decision(n, (0, 0), key[1], True) != action:
                counts["pool"] += mass
            if any(
                decision(n, key[0], key[1][:j] + (0,) + key[1][j + 1 :], True) != action
                for j in range(3)
            ):
                counts["one"] += mass
    labels = sorted({c for t in crews for c in t})
    require(
        len(labels) == 13 and crews == set(combinations(labels, 3)), "missing teams"
    )
    return {
        "level": n,
        "teams": len(crews),
        "positions": counts["positions"],
        "localKeys": counts["local"],
        "teamKeys": len(shared),
        "selfOnlyConflicts": sum(len(v) > 1 for v in omissions.values()),
        "different": str(Fraction(counts["influence"], 286 * S**4)),
        "one": str(Fraction(counts["one"], 286 * S**4)),
        "pool": str(Fraction(counts["pool"], 286 * S**4)),
        "rankEligible": False,
    }


def generate(dest):
    from strength.adventure.watch_teams import CLASSES

    verify_sources()
    evidence = []
    with full_vocabulary():
        for n, subject in [(5, "Wizard"), (11, "Warlock")]:
            crew = {}
            sources = {}
            for c in CLASSES:
                profiles = options(c, n, 0, 0)
                sources[c] = digest(profiles)
                group = []
                for weight, (p,) in profiles:
                    state = available(n, p)
                    if n == 11 and c == subject:
                        # Only the focal seat is offered a real positive pool.
                        # Its ordinary copy amongst teammates has no such grant.
                        require(not state[0] and p["level"] == 11, "verify warlock")
                    group.append([round(weight * S), state])
                require(sum(k for k, v in group) == S, "unbalanced input")
                crew[c] = group

            # At this node the proposed Warlock has 12 dice. The comparison
            # with none uses exactly the same actor and the same information.
            if n == 11:
                # Set the first bit only for the protagonist.
                initial = crew[subject]
                subject = "featured"
                crew = {**crew, subject: [[m, (1, 0)] for m, _ in initial]}
            rows = compact(n, crew, subject)
            require(
                rows == summarize(n, crew, subject), "hand or mass lost under grouping"
            )
            summary = analyze(n, rows)
            print(summary, flush=True)
            evidence.append([sources, rows, summary])
    dest.write_bytes(encode(evidence))


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
