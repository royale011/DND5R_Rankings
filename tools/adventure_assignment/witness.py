"""Validate current inputs and every paired receipt before reporting a decision."""

import csv
import gzip
import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import exit_masks
from strength.adventure import volunteer_exit as exp
from strength.adventure import volunteer_outcomes as signed
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest

from custody import Ready, decide
from decisions import FOCUS, proof

D = ROOT / "docs/work-notes"
OLDER = D / "volunteers-20261225"
PANEL = D / "volunteer-confirm-20261225"
EXIT = D / "volunteer-exit-20261225"


def read(p):
    return json.loads(p.read_bytes())


def table(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def records(folder, file):
    ev = read(folder / "evidence.json")
    pin = ev.get(file, ev.get("tape"))
    require(sha((folder / file).read_bytes()) == pin, "old source mismatch")
    with lzma.open(folder / file) as tape:
        for row in tape:
            yield json.loads(row)


def rows(kind):
    old = kind == "old"
    members = table(OLDER / "parties.csv")
    roster = table((OLDER / "roster.csv") if old else (PANEL / "rotation.csv"))
    order = read(EXIT / "evidence.json")
    require(
        order["fields"] == list(exp.OUTPUT) and order["order"] == list(exp.CASES),
        "old columns",
    )
    movements = records(EXIT, "movements.jsonl.xz")
    legacy = (
        records(OLDER, "trials.jsonl.xz") if old else records(PANEL, "confirm.jsonl.xz")
    )
    if not old:
        for i in range(1144):
            next(movements)
        for i in range(572):
            next(legacy)
    for j, r in enumerate(roster):
        case = [int(r["seed"]), list(map(int, r["order"])), r["party"].split("/")]
        require(
            int(r["ordinal"]) == j and case[1].index(0) == int(r["seat"]), "old party"
        )
        seed, seen = next(movements)
        require(seed == case[0], "wrong seed")
        paired = {}
        for i, g, outcomes in seen:
            require((i, g) not in paired, "duplicate move")
            arms = (
                exp.CASES
                if old and i == 24
                else exp.CASES[:8]
                if old
                else ("same", "fast")
            )
            paired[i, g] = dict(zip(arms, outcomes, strict=True))
        if old:
            s, early, _, late = next(legacy)
        else:
            cohort, s, actual = next(legacy)
            require(cohort == "confirmation", "old rules")
        require(s == seed, "mixed event")
        deals = {}
        for k in FOCUS if old else range(41):
            for m, g in enumerate(MODES):
                p = members[k]
                if old:
                    if k == 0:
                        who, hand, task, mode, v = early[2 + m]
                        r0 = v[-1][:26]
                        require(who == "Ref", "wrong helper")
                    else:
                        key, hand, task, mode, v, *_ = late[4 * (k - 14) + 2 + m]
                        require(
                            key == [p["identity"], p["role"], p["variant"]],
                            "different role",
                        )
                        r0 = v[0]
                else:
                    hand, task, mode, v, _, _ = actual[4 * k + 2 + m]
                    r0 = v[0]
                require(
                    task == "colossus" and mode == g and len(r0) == 26, "wrong history"
                )
                deals[k, g] = (hand, r0, paired.get((k, g), {}))
        require(len(paired) == (6 if old else 82), "archive incomplete")
        yield j, case, deals


def view(f, g):
    values = [Ready(*v) for v in f["view"]]
    require(len(values) == len(f["resources"]) == 4, "missing witness")
    start, middle, spare = f["route"]
    require(
        sorted(start) == sorted([[0, 5, 85], [5, 5, 85], [-5, 10, 85], [10, 10, 85]])
        and len(set(map(tuple, middle))) == 4
        and len(spare) == 4
        and min(spare) >= 0,
        "meeting",
    )
    for i, (p, q) in enumerate(zip(start, middle, strict=True)):
        require(
            p[1:] == q[1:]
            and p[2] == 85
            and abs(p[0] - q[0]) <= 5
            and q[0] in (0, 5)
            and values[i].speed >= 10,
            "movement",
        )
    s = sorted(range(4), key=lambda i: (-values[i].wisdom, -values[i].hp))
    require(s == f["base"] and f["key"] in s, "first volunteer")
    priority = lambda x: (x.speed * (1 + x.swift), x.wall, x.climb, x.hp, x.wisdom)
    fast = max(s, key=lambda i: priority(values[i]))
    require(fast == f["quick"], "choice before touch")
    # The prior bearer has already budgeted the second segment. On a
    # handoff even the full extra four pounds must fit at the new owner.
    require(
        all(i == f["key"] or spare[i] >= 400 for i in (s[0], fast)),
        "overloaded recipient",
    )
    options = []
    ready = []
    for i, (_, stock, pool, spells, bonus, inrange, unavailable, spent) in enumerate(
        f["resources"]
    ):
        require(
            stock >= 0
            and all(s >= 0 for s in pool)
            and 0 < values[i].hp <= values[i].maximum,
            "unfunded",
        )
        possible = [l for l, n in enumerate(pool, 1) if n and l >= 3 and not spent]
        if possible and "Dispel Magic" in spells and bonus is not None:
            options.append((possible[0], -bonus, i))
    slot, _, who = min(options) if options else (0, 0, -1)
    require(f["payer"] == [who, slot], "wrong reserved slot")
    for i, (_, stock, pool, spells, bonus, inrange, unavailable, spent) in enumerate(
        f["resources"]
    ):
        if (
            "Teleport" in spells
            and inrange
            and not unavailable
            and sum(pool[6:]) > int(who == i and slot >= 7)
        ):
            ready.append(i)
    require(ready == f["teleport"], "ineligible transport")
    a, b = values[s[0]], values[fast]
    rule = "same-person" if fast == s[0] else decide(a, b, bool(ready))
    if fast == s[0]:
        expected = "same-person"
    elif priority(b)[:3] == priority(a)[:3]:
        expected = "same-pace"
    elif 2 * b.hp <= b.maximum and not (2 * a.hp <= a.maximum and b.hp > a.hp):
        expected = "wound"
    elif ready and (a.wisdom > b.wisdom or a.inspired and not b.inspired):
        expected = "transport"
    else:
        expected = "switch"
    require(rule == f["reason"] == expected, "future-dependent action")
    return s, fast


def settlement(opening, ended, witness, action, total, ledger):
    prior, charged, after = ledger
    require(
        len(prior) == len(after) == 4 and sum(t[1] for t in after) == total,
        "terminal slots",
    )
    public = [q for q in charged if q[2] in ("Teleport", "Dispel Magic", "Shield")]
    require(public == action, "omitted room spell")
    for seat, ((before, n), (finish, cost)) in enumerate(
        zip(prior, after, strict=True)
    ):
        if witness:
            require(before == witness["resources"][seat][2], "foreign starting slots")
        pending = list(before)
        expected = n
        times = []
        for at, person, name, rank in charged:
            require(
                person in range(4) and opening <= at <= ended and name, "outside action"
            )
            if person != seat:
                continue
            require(
                1 <= rank <= len(pending) and pending[rank - 1] >= 1, "unfunded ability"
            )
            pending[rank - 1] -= 1
            expected += 1
            times.append(at)
        require(
            expected == cost and pending == finish and times == sorted(times),
            "wrong balance",
        )


def verify(case, row, paid):
    i, mode, h, stamp, began, locked, witness, actions = row
    index, prior, existing = paid
    slot = case[1].index(0)
    require(
        h == index and len(stamp) == len(locked) == 64 and isinstance(began, int),
        "old hand",
    )
    options = bool(witness)
    if options:
        s, f = view(witness, mode)
        require(witness["at"] >= began and not prior[21] and prior[24], "missing duty")
        expected = {"same", "fast", "key", "touch"} if f != s[0] else {"same", "fast"}
    else:
        expected = {"same"}
    require(set(actions) == expected, "missing assignment")
    count = Counter()
    info = {}
    for tag, arm in actions.items():
        original, masks, allocation, payments, ended, ledger = arm
        z = signed.valid(original)
        state = exit_masks.verify(masks, slot, z)
        # A passenger can leave the blast radius and die before crossing
        # the oval. The two events never imply one another.
        outside, alive, stable, dead, portal, absent = masks
        safe = outside & (alive | stable)
        require(
            (not outside & dead or z["arrived"])
            and (not portal & ~safe)
            and not (absent & outside),
            "not a living evacuee",
        )
        require(
            state["selfSafe"] + state["friends"] == safe.bit_count()
            and z["engine"] == prior[24]
            and z["short"] == prior[21]
            and z["totalSlots"] >= sum(1 for _ in payments),
            "payer or entry",
        )
        require(bool(z["engine"] and not z["short"]) == options, "wrong membership")
        if tag == "same":
            require(
                [
                    z[n]
                    for n in (
                        "acquired",
                        "delivered",
                        "crossed",
                        "dead",
                        "totalSlots",
                        "paid",
                        "pieceOut",
                        "takenBy",
                        "atDoor",
                        "engine",
                    )
                ]
                == [prior[j] for j in (6, 7, 8, 9, 11, 15, 18, 20, 23, 24)],
                "first-route mismatch",
            )
        if options:
            a, b, k, v, order = allocation
            expect_first = f if tag in ("fast", "touch") else s[0]
            expect_key = f if tag in ("fast", "key") else s[0]
            require(
                a == witness["at"]
                and k == witness["key"]
                and v == expect_key
                and b == a + int(k != v)
                and order == [expect_first] + [j for j in s if j != expect_first]
                and b <= ended,
                "unpaid handoff",
            )
            payer, rank = witness["payer"]
            require(
                [q for q in payments if q[2] == "Dispel Magic"]
                == ([[b, payer, "Dispel Magic", rank]] if rank else []),
                "spell timing",
            )
            require(
                all(
                    b <= r[0] <= ended and r[1] in range(4) and r[3] >= 1
                    for r in payments
                ),
                "early payment",
            )
            for actor in range(4):
                stock = list(witness["resources"][actor][2])
                for at, seat, spell, level in payments:
                    if seat != actor:
                        continue
                    require(
                        1 <= level <= len(stock) and stock[level - 1] > 0,
                        "unfunded spell",
                    )
                    stock[level - 1] -= 1
            require(
                sum(1 for _, _, ability, _ in payments if ability == "Teleport")
                == z["paid"],
                "unpaid escape",
            )
            if tag in ("key", "fast"):
                require(
                    z["exchange"] == int(k != v)
                    and z["who"] == 1 + f
                    and z["assigned"] == int(f != s[0]),
                    "assignment flags",
                )
        else:
            require(allocation is None, "ineligible")
        settlement(
            witness["at"] if witness else began,
            ended,
            witness,
            payments,
            z["totalSlots"],
            ledger,
        )
        info[tag] = dict(
            z,
            **state,
            aliveOutside=safe.bit_count(),
            deadOutside=(outside & dead).bit_count(),
            exchangeTime=int(bool(allocation) and allocation[0] != allocation[1]),
        )
    for tag in ("same", "fast", "key"):
        if tag not in existing:
            continue
        actual = actions.get(tag, actions["same"] if not options else actions["fast"])
        require(actual[0] == existing[tag], ("archived outcome", i, mode, tag))
        count["archived-" + tag] += 1
    if options and f == s[0]:
        require(
            actions["same"][1:] == actions["fast"][1:], "same recipient changed world"
        )
    if "key" in actions:
        for a, b in (("same", "key"), ("touch", "fast")):
            for field in ("acquired", "takenBy", "droppedOnTouch", "touched"):
                require(info[a][field] == info[b][field], "holder changed first touch")
    count["rows"] += 1
    return info, count


def inspect(path):
    manifest = read(path / "done.json")
    require(
        not manifest["eligible"]
        and not manifest["sample"]
        and manifest["protocol"] == proof(),
        "stale policy",
    )
    out = Counter()
    old = rows(manifest["kind"])
    shift = manifest["wave"] * 286
    for j in range(shift):
        next(old)
    require(len(manifest["receipts"]) == 286, "wave length")
    for (j, h), (k, case, deals) in zip(manifest["receipts"], old):
        q = json.loads(gzip.decompress((path / f"{j}.gz").read_bytes()))
        require(
            q[:2] == [j, case]
            and k == j
            and digest(q) == h
            and len(q[2]) == len(deals),
            "case",
        )
        for r in q[2]:
            try:
                _, n = verify(case, r, deals.pop(tuple(r[:2])))
            except Exception:
                print(j, r[:3], flush=True)
                raise
            out.update(n)
        require(not deals, "unpaired")
    require(
        out["rows"] == (286 * 2 * (5 if manifest["kind"] == "old" else 41)),
        "missing openings",
    )
    print(path.name, out)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        inspect(Path(p))
