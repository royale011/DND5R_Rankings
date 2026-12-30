"""Resolve actual Lv13 companion cards by provenance, not the iteration order of profile hashes."""

import json
from collections import Counter
from fractions import Fraction as F

from strength.adventure.chain_catalog import require
from strength.adventure.landro_return import Stream
from strength.adventure.local_mix import published
from strength.adventure.social_roster import EXTRA
from strength.adventure.validation import digest, verify_bundle


def read(path):
    return json.loads(path.read_bytes())


LIFE = "Cleric/Life Domain/XPHB"
ROLES = ("Ref", "Cleric", LIFE)


def match(src, root):
    data = read(root / "full-queue.json")
    h = read(root / "bound.json")[12]
    require(h["level"] == 13, "wrong crew")
    folder = root / "bound" / h["version"]
    verify_bundle(folder, folder.name)
    packet = read(folder / "packet.json")
    lineup = read(folder / "adventure/lineup.json")
    selection = dict(packet["selections"])
    selection[lineup["picks"]["Ref"][0][0]] = packet["control"]
    options = {}
    records = {}
    for q in read(src / "hands/openings.json"):
        label = q["key"]
        if q["level"] != 13 or label not in data["cohort"]:
            continue
        hits = []
        for k, s in selection.items():
            c = s["profile"]
            if label != s["identity"]:
                continue
            if (
                q["scores"][: len(c["skills"])] != c["skills"]
                or [n for n in q["trained"] if n not in EXTRA] != c["trained"]
            ):
                continue
            if digest(dict(c, skills=q["scores"], trained=q["trained"])) == q["source"]:
                hits.append((k, digest(c)))
        require(len(hits) == 1, ("profile or skills mismatch", label, hits))
        k, token = hits[0]
        shares = dict(data["cohort"][label][12])
        require(
            k not in records and published(q["mass"]) == F(shares[token]),
            "opening weight",
        )
        records[k] = [label, q["source"], token, shares[token]]
        options.setdefault(label, []).append(k)
    require(len(records) == len(selection) == 80, "not all original 13th level roles")
    mismatches = Counter()
    for (s, order, trio), (seed, slot, hands) in zip(
        data["openings"], lineup["companions"], strict=True
    ):
        require(s == seed and order[slot] == 0 and hands[slot] is None, "other cohort")
        changed = 0
        for i, h in enumerate(hands):
            if h is None:
                continue
            label = trio[order[i] - 1]
            require(label == records[h][0], "wrong teammate")
            r = F(Stream(s).number(f"opening/{i}", 10**12), 10**12)
            for key in options[label]:
                r -= F(records[key][-1])
                if r <= 0:
                    break
            require(r <= 0, "uncovered draw")
            if h != key:
                mismatches[label] += 1
                changed += 1
        mismatches["atLeastOne"] += int(bool(changed))
        mismatches["changed"] += changed
    return dict(
        inputs=records,
        original=options,
        opening=lineup["companions"],
        world=data["openings"],
        version=folder.name,
        mismatches=dict(mismatches),
    )


def roster(src, root):
    from unittest.mock import patch

    import rotate13
    from strength.adventure import fort_cards

    meta = match(src, root)
    constructor = fort_cards.Combatant
    observed = []

    def bind(*a, **kw):
        card = constructor(*a, **kw)
        observed.append(card)
        return card

    with patch.object(fort_cards, "Combatant", bind):
        env, choices, paths, cases = rotate13.schedule(src)
    selected, prior, panels, cost = env
    labels = [q for q in read(src / "hands/openings.json") if q["level"] == 13]
    require(
        len(observed) == len(labels) and digest(cases) == digest(meta["world"]),
        "records",
    )
    cards = {(r["key"], r["source"]): h for r, h in zip(labels, observed, strict=True)}
    new_choices = {}
    old_to_card = {}
    work = Counter()
    for role, keys in meta["original"].items():
        old = choices[role]
        gear = {c: b for c, _, b in old}
        require(len(gear) == len(old), "merged actors")
        total = Counter()
        pool = []
        a = F()
        n = 0
        for key in sorted(keys, key=lambda k: int(k.split(":")[-2])):
            owner, ref, _, w = meta["inputs"][key]
            card = cards[owner, ref]
            require(role == owner and card in gear, "skill binding")
            total[card] += F(w)
            a += F(w)
            m = round(a * 10**12)
            pool.append((card, m - n, gear[card]))
            n = m
            old_to_card[key] = card
        require(
            a == 1
            and all(abs(total[c] - F(f, 10**12)) <= F(1, 10**12) for c, f, _ in old),
            "reweighted",
        )
        # Keep the old profile indices for the evaluated heroes. Teammates
        # use the actual opening declared in the new edition.
        new_choices[role] = tuple(pool)
    adjusted = {role: tuple((c, w) for c, w, _ in new_choices[role]) for role in prior}
    for (seed, order, trio), (_, slot, seats) in zip(
        cases, meta["opening"], strict=True
    ):
        diff = 0
        for i, n in enumerate(order):
            if not n:
                continue
            c = trio[n - 1]
            rng = Stream(seed)
            require(
                rng.hand(adjusted[c], i) == old_to_card[seats[i]],
                "wrong initial companion",
            )
            if rng.hand(prior[c], i) != old_to_card[seats[i]]:
                work[c] += 1
                diff += 1
        work["people"] += diff
        work["parties"] += int(bool(diff))
    meta["effects"] = dict(work)
    meta["byRole"] = {}
    for role in ROLES:
        lookup = {old_to_card[k]: k for k in meta["original"][role]}
        meta["byRole"][role] = [lookup[c] for c, _, _ in choices[role]]
    return (selected, adjusted, panels, cost), choices, new_choices, paths, cases, meta
