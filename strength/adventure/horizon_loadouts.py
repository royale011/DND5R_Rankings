"""One learned portfolio, one ordinary list, one actual opportunity to replace a spell.

We measure feasibility only. These are not additional arms in the fixed party.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .school_capacity import ARCHIVE, opportunities
from .school_receipts import ACTORS
from .validation import digest

LEVEL = 10
EYE, LOCK, DOOR = "Arcane Eye", "Knock", "Dimension Door"
CASTS = {EYE: (4,), LOCK: (2, 2), DOOR: (4, 4)}
DESIRED = frozenset(CASTS)


def slot_plan(slots, requests):
    """Cheapest adequate slot for each demand, highest demand first. Slot-only check."""
    slots, requests = tuple(slots), tuple(requests)
    if not all(type(v) is int and v >= 0 for v in slots) or len(slots) > 9:
        raise ValueError("invalid slots")
    if not all(type(v) is int and 1 <= v <= 9 for v in requests):
        raise ValueError("invalid demand")
    left = list(slots)
    for need in sorted(requests, reverse=True):
        for i in range(need - 1, len(left)):
            if left[i]:
                left[i] -= 1
                break
        else:
            return None
    return tuple(left)


def reachable(ordinary, fixed, book, wanted, *, rest):
    """At most one swap at short rest, never a free fill or a fixed-spell swap."""
    require(not ordinary & fixed and ordinary <= book, "invalid ordinary preparation")
    missing = wanted - ordinary - fixed
    if not missing:
        return True
    return bool(rest and len(missing) == 1 and missing <= book and ordinary - wanted)


def openings(ordinary, fixed, book, free):
    """Alternative *prior* openings. Never substitute a later choice retroactively."""
    require(type(free) is int and free >= 0, "negative capacity")
    candidates = sorted((DESIRED & book) - ordinary - fixed)
    for n in range(min(free, len(candidates)) + 1):
        for option in combinations(candidates, n):
            yield ordinary.union(option)


def scope(history, journal, profile, identity):
    fixed = set(history["fixedByClass"]) | set(history["alwaysFromFeat"])
    base = set(history["ordinary"])
    owned = {
        name
        for row in journal["journal"]
        if row["level"] <= LEVEL
        for name in row["class"] + row["school"]
    }
    free = history["unused"]
    # The Third Eye is a conditional use. Its registry name occupies
    # neither an ordinary slot nor a book entry on these Diviner cards.
    third_eye = {"See Invisibility"} if identity == "Wizard/Diviner/XPHB" else set()
    require(
        third_eye <= set(profile["free"]) and not third_eye & (base | fixed),
        "changed Third Eye grant",
    )
    require(
        base | fixed | third_eye == set(profile["known"])
        and len(base) + free == history["capacity"],
        "preparation drift",
    )
    require(
        (owned - base - fixed) & DESIRED == set(profile["shortBook"]) & DESIRED,
        "short-rest eligibility drift",
    )
    prior = list(openings(base, fixed, owned, free))

    def possible(wanted):
        return reachable(base, fixed, owned, wanted, rest=True)

    def joint(row, rest):
        return reachable(row, fixed, owned, DESIRED, rest=rest)

    # Frozen ordinary preselection of a scouting spell, no claim everyone
    # chooses it. Preserve all starting preparations or pay a named exchange.
    eye_prior = base | {EYE} if free else (base - {"Invisibility"}) | {EYE}
    require(
        EYE in owned
        and EYE not in fixed
        and "Invisibility" in base
        and EYE not in base,
        "need a new scouting policy for this card",
    )
    day = [rank for spell in DESIRED for rank in CASTS[spell]]
    left = slot_plan(profile["slots"], day)
    return dict(
        free=free,
        owned=DESIRED <= owned,
        door=DOOR in base | fixed,
        eye=EYE in base | fixed,
        lock=LOCK in base | fixed,
        oneEye=possible({EYE, DOOR}),
        oneLock=possible({LOCK, DOOR}),
        both=joint(base, True),
        preBoth=any(joint(p, False) for p in prior),
        preOneThenSwap=any(joint(p, True) for p in prior),
        scoutingPriorThenSwap=joint(eye_prior, True),
        paidOpening=not free,
        preserveInvisibility=reachable(
            eye_prior, fixed, owned, DESIRED | {"Invisibility"}, rest=True
        ),
        fitsAll=left is not None,
        slotsAfter=left,
    )


def render(cards):
    grant = json.loads(
        (ROOT / "5etools-src/data/class/class-wizard.json").read_bytes()
    )["subclassFeature"][136]
    require(
        digest(grant)
        == "57ca9202a31878bd6733a6b0d810311a5d2cad603d7368ffb2f44a37a4843ed0",
        "changed Diviner exception",
    )
    report = json.loads((ARCHIVE / "report.json").read_bytes())
    ledger = json.loads((ARCHIVE / "books.json").read_bytes())
    rows = list(map(json.loads, (ARCHIVE / "options.jsonl").read_bytes().splitlines()))
    require(
        report["rankingEligible"] is False
        and report["paymentAuthority"] is False
        and sha(ACTORS.read_bytes()) == report["actors"]
        and digest(ledger) == report["journals"]
        and digest(rows) == report["records"],
        "unreviewed histories",
    )
    books = {r["sha256"]: r["path"] for r in ledger["books"]}
    require(
        len(books) == len(ledger["books"])
        and all(digest(v) == k for k, v in books.items()),
        "changed journal",
    )
    raw = (cards / str(LEVEL) / "cards.jsonl").read_bytes()
    require(
        [sha(raw)]
        == [
            x["sha256"]
            for x in json.loads(ACTORS.read_bytes())["levels"]
            if x["level"] == LEVEL
        ],
        "different character sheets",
    )
    pending = {
        (r["identity"], r["family"], r["alternative"]): r
        for r in rows
        if r["level"] == LEVEL
    }
    require(len(pending) == sum(r["level"] == LEVEL for r in rows), "duplicate option")
    groups = defaultdict(list)
    details = []
    for prof in map(json.loads, raw.splitlines()):
        if prof["key"] not in report["classes"]:
            continue
        key = (prof["key"], prof["f"], prof["a"])
        require(
            key in pending and prof["a"] == 0, "unmatched or unweighted alternative"
        )
        option = pending.pop(key)
        opportunities(option, prof, books)
        results = [
            scope(h, books[h["journal"]], prof["profile"], prof["key"])
            for h in option["histories"]
        ]
        require(
            results and all(r == results[0] for r in results),
            "conflicting opportunity histories",
        )
        values = results[0]
        weight = F(str(prof["weight"]))
        require(weight > 0, "invalid weight")
        groups[key[0]].append((weight, values))
        details.append([*key, weight, prof["digest"], *values.values()])
    require(
        not pending and set(groups) == set(report["classes"]), "incomplete selection"
    )
    fields = list(values)
    details.insert(0, ["key", "family", "alternative", "weight", "profile", *fields])
    totals = [["key", "n", *fields[:-1]]]
    for name, options in sorted(groups.items()):
        total = sum(w for w, _ in options)
        require(abs(total - 1) < F(1, 10**8), "incomplete group")
        totals.append(
            [
                name,
                len(options),
                *(sum(w * v[k] for w, v in options) / total for k in fields[:-1]),
            ]
        )
    return table(details), table(totals)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cards", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    require(not args.out.exists(), "new directory required")
    details, totals = render(args.cards)
    write(args.out / "loadouts.csv", details)
    write(args.out / "choices.csv", totals)
