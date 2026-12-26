"""Audit the out-of-sample encounters on the existing, independently paired openings."""

import json
from fractions import Fraction as F

from . import slot_evidence as verify
from . import slot_excavation as site
from . import slot_report as earlier
from . import slot_trials as prev
from . import turn_cave as cave
from . import turn_ledger as health
from . import turn_pair as pair
from . import turn_town as street
from .chain_catalog import require
from .validation import digest, verify_bundle


def normalize(current, original, room):
    # The recorded role policy might have reused an identical sequence.
    # Require all requested choices, not the source condition's explanation.
    if room == "b6":
        require(
            all(
                current[k] == original[k]
                for k in original
                if k not in ("budget", "tape")
            ),
            "cave changed",
        )
        old = original["budget"]
        require(
            current["budget"]
            == old
            | {
                "choices": [
                    t | {"reason": verify.reason("two", t)} for t in old["choices"]
                ]
            },
            "different payment",
        )
    else:
        require(all(original[k] == current[k] for k in original), "town changed")


def metrics(q, y, label):
    is_cave = q["day"] == "1B"
    states, outcome = verify.outcome(q, y)
    verify.verify_cost(q, "two" if is_cave else "spend", y)
    verify.town.archive.verify_words(q, "separate", y["words"])
    team = verify.life(states, 0 if is_cave else 1)
    charges = sum(x[1] == "Healing Word" for _, _, b in y["paid"] for x in b)
    standard = dict(
        role=label, receipt=digest(y), life=states, charges=charges, **outcome, **team
    )
    if is_cave:
        standard.update(
            score=35 * outcome["vent"]
            + F(65, 2) * (outcome["cleared"] + outcome["gift"])
        )
    return standard


def compare(room, q, original, observations, moves, case):
    current = observations["current"]
    later = observations["later"]
    normalize(current, original, room)
    selected = pair.mark(current, room)
    require(
        not current["deferred"] and bool(later) == bool(selected),
        "lost or retrospective option",
    )
    items = {}
    falls = []
    events = {}
    for label, t in (("now", current), ("wait", later)):
        if t is None:
            continue
        base = metrics(q, t, label)
        base["receipt"] = digest([q, case, label, base["receipt"]])
        if room == "street":
            site.verify(q["mode"], t)
            moves.append({"input": q, "arm": label, "observation": t})
        ev = health.episodes(t)
        items[label] = base | pair.effects(t, ev)
        events[label] = ev
        falls.extend(pair.episode(base["receipt"], v) for v in ev)
    match = (
        pair.link(current, later, selected, events["now"], events["wait"])
        if selected
        else None
    )
    return items, falls, match


def source(work, root, day, meta):
    base = work / ("runs/1B" if day == "1B" else "higher")
    target = root / ("fungi" if day == "1B" else "town")
    if day == "1B":
        require(
            (target / "observe.mjs").read_text() == cave.script(),
            "changed cave capture",
        )
        codes = cave.make(work, target)
        require(
            all(
                k[1] == meta["1B"]["versions"][tag][1]
                for tag, k in json.loads(
                    (work / "engines/1B/manifest.json").read_bytes()
                ).items()
            ),
            "unverified parent",
        )
    else:
        require(
            (target / "capture.mjs").read_text() == street.script(),
            "changed town capture",
        )
        codes = street.make(work, root)
        require(
            street.high.build(work) == meta["higher"]["register"], "unverified parent"
        )
    for h in codes.values():
        verify_bundle(target / h, h)
    return base, target, codes


def collect(work, root, day):
    old = earlier.verified()
    base, target, codes = source(work, root, day, old)
    rows = []
    events = []
    opportunities = []
    stamps = []
    physical = []
    geo = {}
    for q in prev.queries(day):
        raw = prev.readout(base, q)
        stamps.append(digest(raw))
        play = prev.readout(target, q)
        require(play["edition"] == codes[prev.actor(q)], "different roster")
        if day == "1B":
            histories = [
                (
                    raw["rows"][raw["reuse"].get("two", "two")],
                    play,
                    {
                        "site": "/".join((q["geometry"], q["policy"])),
                        "config": q["key"] + str(int(q["armor"])),
                    },
                )
            ]
        else:
            require(
                set(play["observations"]) == set(street.MODES),
                "missing upper-rank condition",
            )
            histories = [
                (
                    raw["plays"][k],
                    play["observations"][k],
                    {
                        "site": q["mode"] + "/" + k,
                        "config": "ref" if q["control"] else "party",
                    },
                )
                for k in street.MODES
            ]
        for original, pairing, case in histories:
            cases, damage, choice = compare(
                "b6" if day == "1B" else "street", q, original, pairing, physical, case
            )
            key = dict(day=day, part=q["block"], seed=q["seed"], **case)
            for label, t in cases.items():
                rows.append(key | t)
                if day == "2A":
                    physical[-len(cases) + list(cases).index(label)]["arm"] = (
                        key["site"].split("/")[1] + "/" + label
                    )
            events.extend(damage)
            if choice:
                opportunities.append(
                    key
                    | {
                        "regularKey": cases["now"]["receipt"],
                        "laterKey": cases["wait"]["receipt"],
                    }
                    | choice
                )
    require(
        digest(stamps) == (old["1B"]["stamp"] if day == "1B" else old["higher"]["raw"]),
        "incomplete source",
    )
    geo = verify.grid(physical) if day == "2A" else old["1B"]["geometry"]
    return (
        rows,
        events,
        opportunities,
        {"geometry": geo, "versions": codes, "parent": digest(stamps)},
    )
