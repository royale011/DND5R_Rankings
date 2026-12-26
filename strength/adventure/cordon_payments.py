"""Reconcile the routine choice with both older handoffs and a complete d4 integration."""

import json
from collections import Counter
from itertools import product

from . import afterguard_report as parent
from . import cordon_care as routine
from .afterguard_exact import UNIT
from .chain_catalog import require
from .sortie_results import rows
from .timely_review import REF, identity
from .validation import digest

CHARGES = ("met", "paid", "slots", "levels")
READINGS = ("retained", "integrated")


def index(key):
    return tuple(key[t] for t in ("identity", "role", "variant"))


def check_arm(record, arm):
    h, p, decided, used, payer, method, rank, end, ok = arm
    limit = int(record["clear"]) + 600 * h
    paid = used >= 0
    require(p in routine.PLANS and h in range(5) and (h or p == "standard"), "wrong assignment")
    require(bool(ok) == (not h or end <= limit) and end > int(record["clear"]), "wrong time")
    if paid:
        require(
            p != "wait"
            and int(record["clear"]) <= decided <= used - 2
            and end == used + 1 <= limit
            and payer in range(4),
            "unpaid action",
        )
        require((rank > 0) == (method in ("Healing Word", "Heal", "Cure Wounds")), "resource family")
        if p == "tight":
            require(limit == end, "late window")
        if p == "standard":
            require(0 <= limit - end <= 1, "avoidable early spending")
    else:
        require(payer == -1 and method == "none" and rank == 0, "unused treatment")
    return [ok, int(paid), int(rank > 0), rank]


def combine(work, tables):
    source = parent.PUBLIC
    # Have all 548 identities in both modes, even if no one got to the encounter.
    people = {(index(r), r["mode"]): r for r in rows(source / "roster.csv.gz") if r["plan"] == "actual"}
    require(len(people) == 1096, "missing whole day")
    totals = {}
    for (k, m), record in people.items():
        for h, p, kind in product(range(5), routine.PLANS, READINGS):
            if not h and p != "standard":
                continue
            joined = int(record["joined"])
            original = (
                joined * UNIT
                if not h
                else int(record["limit" + str(h)]) * UNIT
                if kind == "retained"
                else int(record["exact" + str(h)])
            )
            totals[k, m, h, p, kind] = Counter(met=original, previous=original, changed=0)
    raw = json.loads((work / "care/sums.json").read_bytes())
    exact = json.loads((work / "clock/sums.json").read_bytes())
    old = {
        (int(r["seed"]), index(r), r["mode"]): r
        for r in rows(source / "events.csv.gz")
        if r["plan"] == "actual"
    }
    focus = {
        t
        for t, r in old.items()
        if r["stage"] != "home" and any(i == int(r["nor"]) for i, *_ in json.loads(r["timeline"]))
    }
    require(len(focus) == len(raw) == len(exact) == 163, "wrong watch")
    expected = {}
    fixed = {}
    for s, tag, m, case in raw:
        k = tuple(tag)
        t = s, k, m
        focus.remove(t)
        r = old[t]
        if not case:
            continue
        step, payments = case
        require(
            len(payments) == len({(a[0], a[1]) for a in payments}) == 17
            and step[0] >= int(r["ready"])
            and step[0] <= step[1]
            and step[2] in range(4),
            "partial proposal",
        )
        for a in payments:
            h, p, decided, used, payer, method, rank, end, ok = a
            x = check_arm(r, a)
            was = int(r["limit" + str(h)] if h else r["met"])
            total = totals[k, m, h, p, "retained"]
            for name, value in zip(CHARGES, x, strict=True):
                total[name] += value * UNIT
            total["met"] -= was * UNIT
            total["changed"] += int(ok != was)
            require(ok >= was and (h or not x[1] and end <= int(r["finish"])), "regressed handoff")
            fixed[t, h, p] = (x, end)
            tables["treatment"].append(
                {
                    "seed": s,
                    **identity(k),
                    "mode": m,
                    "hours": h,
                    "plan": p,
                    "clear": r["clear"],
                    "before": r["finish"],
                    "start": step[0],
                    "atNor": step[1],
                    "runner": step[2],
                    "declare": decided,
                    "cast": used,
                    "payer": payer,
                    "method": method,
                    "rank": rank,
                    "finish": end,
                    "met": ok,
                }
            )
    require(not focus, "dropped cases")
    amount = 0
    for s, tag, m, n, arms in exact:
        k = tuple(tag)
        t = s, k, m
        r = old[t]
        require(
            t not in expected
            and n == int(r["combinations"])
            and UNIT % n == 0
            and len({(a[0], a[1]) for a in arms}) == len(arms) == 16,
            "bad enumeration",
        )
        expected[t] = True
        amount += n
        for h, p, met, paid, slots, levels in arms:
            require(
                0 <= slots <= paid <= UNIT
                and 0 <= met <= UNIT
                and slots <= levels <= slots * 9
                and all(v % (UNIT // n) == 0 for v in (met, paid, slots, levels)),
                "bad branch mass",
            )
            total = totals[k, m, h, p, "integrated"]
            previous = int(r["exact" + str(h)])
            total.update(
                met=met - previous, paid=paid, slots=slots, levels=levels, changed=int(met != previous)
            )
            require(p != "wait" or not paid, "spending on wait")
            tables["recovery"].append(
                {
                    "seed": s,
                    **identity(k),
                    "mode": m,
                    "hours": h,
                    "plan": p,
                    "combinations": n,
                    "prior": previous,
                    "met": met,
                    "paid": paid,
                    "slots": slots,
                    "levels": levels,
                }
            )
    for (k, m, h, p, kind), z in sorted(totals.items()):
        base = totals[REF, m, h, p, kind]
        require(
            0 <= z["met"] <= int(people[k, m]["joined"]) * UNIT and z["slots"] <= z["paid"], "overfull sample"
        )
        tables["station"].append(
            {
                **identity(k),
                "mode": m,
                "hours": h,
                "plan": p,
                "rolls": kind,
                "n": 572,
                **{a: z[a] for a in ("previous", *CHARGES, "changed")},
                "metNet": z["met"] - base["met"],
                "slotNet": z["slots"] - base["slots"],
            }
        )
    for m, h, p, kind in sorted({t[1:] for t in totals}):
        batch = Counter()
        for (k, mode, hour, action, version), z in totals.items():
            if (m, h, p, kind) == (mode, hour, action, version) and k != REF:
                batch.update(z)
        tables["time"].append(
            {
                "mode": m,
                "hours": h,
                "plan": p,
                "rolls": kind,
                "n": 547 * 572,
                **{a: batch[a] / UNIT for a in ("previous", *CHARGES)},
            }
        )
    return {
        "facts": digest(raw),
        "clocks": digest(exact),
        "combinations": amount,
        "unit": UNIT,
        "candidates": len(expected),
        "staged": len(fixed) // 17,
    }
