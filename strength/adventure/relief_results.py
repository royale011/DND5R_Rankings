"""Reconstruct tax-station outcomes including parties that never reached the station."""

from collections import Counter, defaultdict
from itertools import pairwise, product

from . import grid_policy as grid
from . import relief_roster as roster
from . import relief_station as station
from . import relief_trials as run
from . import timely_review as prior
from .chain_catalog import require
from .fort_map import DEBRIS, ROCKS

PAIRS = tuple(("stay", p) for p in station.PLANS[1:]) + (("known", "public"), ("once", "break"))
NEXT = ("missing", "ready", "unconscious", "disabled", "died", "evacuated", "cleared", "notReached")


def audit_step(mode, _, v):
    if not v:
        return
    phase = v["phase"]
    cost = 0
    points = [tuple(p) for p in v["path"]]
    require(2 <= len(points) <= 4 and len(set(points)) == len(points), "broken path")
    for a, b in pairwise(points):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        grid.consistent(max(dx, dy) == 1, "jump")
        cost += 5 * (1 + int(b in DEBRIS | ROCKS))
        if mode == "alternating" and dx * dy:
            cost += 5 * phase
            phase ^= 1
    x, y = (abs(d - e) for d, e in zip(points[-1], v["at"], strict=True))
    i, j = (abs(d - e) for d, e in zip(points[0], v["at"], strict=True))

    def cells(a, b):
        return max(a, b) + (min(a, b) // 2 if mode == "alternating" else 0)

    grid.consistent(cost == v["cost"] <= v["move"] and phase == v["end"], "unpaid step")
    grid.consistent(cells(x, y) <= max(2, cells(i, j)), "out of support")


def validate(first, rows):
    require(len(rows) == (len(station.PLANS) if first else 1), "partial response")
    result = {}
    for policy, row in zip(station.PLANS, rows if first else rows * len(station.PLANS), strict=True):
        r = dict(zip(run.FIELDS, row, strict=True))
        require(
            r["walked"] + r["blocked"] == r["disengage"] <= r["opportunities"]
            and r["firstMove"] <= r["disengage"]
            and bool(r["next"]) == bool(first) == bool(r["opportunities"]),
            "invalid rescue",
        )
        require(
            r["joined"] + r["afterLoss"] <= r["clear"] and r["clear"] + r["home"] <= r["active"], "wrong end"
        )
        if first:
            window = first["public" if policy == "public" else "known"]
            require(
                first["method"] in ("word", "mass", "lay", "hands", "Healing Word", "initiate")
                and 0 <= first["helper"] < 4
                and 0 <= first["patient"] < 4
                and first["helper"] != first["patient"]
                and first["hp"] > 0
                and first["raised"] > 0
                and r["firstMove"]
                == station.choose(policy, first["hp"] * 2 <= first["maximum"], first["able"], window),
                "different evidence",
            )
            require(
                1 <= r["next"] < len(NEXT) and (policy != "once" or r["disengage"] == 1), "missing next turn"
            )
        result[policy] = prior.status(row[: prior.SIZE])
    return result


def count(tally, key, first, rows):
    if not first:
        return
    h, p = first["helper"], first["patient"]
    for plan, row in zip(station.PLANS, rows, strict=True):
        r = dict(zip(run.FIELDS, row, strict=True))
        safe = r["safe"]
        dead = r["dead"]
        a, b = safe >> h & 1, safe >> p & 1
        for cue in ("all", first["known"]):
            d = tally[*key, cue, plan]
            d.update(
                n=1,
                helper=a,
                patient=b,
                both=a * b,
                helperDead=dead >> h & 1,
                patientDead=dead >> p & 1,
                team=safe.bit_count(),
                dead=dead.bit_count(),
                joined=r["joined"],
                slots=r["slots"],
                home=r["home"],
                scroll=r["spentScroll"],
                moved=r["firstMove"],
                disengage=r["disengage"],
                blocked=r["blocked"],
                again=r["fellAgain"],
                unresolved=4 - safe.bit_count() - dead.bit_count(),
                clear=r["clear"],
                patrolDeaths=r["patrolDeaths"],
                afterLoss=r["afterLoss"],
            )
            for j, k in enumerate(NEXT[1:], 1):
                d[k] += int(r["next"] == j)


def incident(tables, label, seed, name, mode, first, rows, pair):
    h, p = first["helper"], first["patient"]
    for treatment, v, trail in zip(("stay", "once"), (rows[0], rows[-1]), pair, strict=True):
        r = dict(zip(run.FIELDS, v, strict=True))
        harm = [a for a in trail if a[2] == "harm"]
        wounds = [a for a in harm if a[3] == p]
        down = next((a for a in wounds if a[-1] == 0), None)
        require(bool(down) == bool(r["fellAgain"]), "not a witnessed fall")
        tables["attacks"].append(
            {
                "sample": label,
                "seed": seed,
                "identity": name,
                "mode": mode,
                "plan": treatment,
                "helper": h,
                "patient": p,
                "turn": first["turn"],
                "method": first["method"],
                "hp": first["hp"],
                "raised": first["raised"],
                "known": first["known"],
                "public": first["public"],
                "cost": first["cost"],
                "next": NEXT[r["next"]],
                "withAttack": int(any(a[2] == "attack" and a[3] == h for a in trail)),
                "withCast": int(any(a[2] == "cast" and a[3] == h for a in trail)),
                "threatened": int(any(a[2] == "attack" and a[4] == p for a in trail)),
                "helperWounds": sum(a[-2] - a[-1] for a in harm if a[3] == h and a[-2] > a[-1]),
                "patientWounds": sum(a[-2] - a[-1] for a in wounds if a[-2] > a[-1]),
                "source": down[4] if down else "",
                "owner": down[1] if down else "",
                "helperSafe": r["safe"] >> h & 1,
                "patientSafe": r["safe"] >> p & 1,
                "joined": r["joined"],
                "home": r["home"],
            }
        )


def subgroups(records, stories, ref, tables, tally, steps):
    cases = sorted(run.trial.cases("old") + run.trial.cases("new"))
    old = {seed: rows for sample in ref for seed, _, rows in sample}
    require(len(old) == len(cases) == 1144, "partial study")
    total = {k: prior.Summary("relief-" + k, PAIRS) for k in ("old", "new")}
    for (seed, seats, trio), (s, hero, batch), (v, paths) in zip(cases, records, stories, strict=True):
        label = "old" if seed // 10000 in run.trial.prior.FRESH else "new"
        require(seed == s == v and hero == seats.index(0) and len(batch) == 30, "late substitution")
        prior.opening(tables, label, seed, seats, trio)
        events = {(n, m): g for n, m, g in paths}
        require(len(events) == len(paths), "duplicate replay")
        for (name, mode, f, rows), (who, unit, met, _) in zip(batch, old.pop(seed), strict=True):
            require(
                (name, mode) == (who, unit) and rows[0][: prior.SIZE] == met["standard"], "prior seat changed"
            )
            rs = validate(f, rows)
            total[label].collect(prior.entrant(name), mode, seed, hero, rs)
            steps[mode][label, seed, name] = f
            group = name if name == "Ref" else "mercy" if "/" in name else "base"
            count(tally, (label, mode, group), f, rows)
            if f:
                incident(tables, label, seed, name, mode, f, rows, events.pop((name, mode)))
        require(not events, "extra logs")
    for summary in total.values():
        summary.emit(tables)


def whole(records, keys, tables, tally, steps):
    data = roster.archive()
    total = prior.Summary("relief-whole", PAIRS)
    n = paid = unshared = 0
    for (seed, seats, trio), (s, admitted, fresh, cells) in zip(
        sorted(run.trial.cases("whole")), records, strict=True
    ):
        require(s == seed and 0 <= fresh <= admitted <= len(keys) * 2, "missing opening")
        hero = seats.index(0)
        prior.opening(tables, "whole", seed, seats, trio)
        local = {(i, m): (f, z) for i, m, f, z in cells}
        require(len(local) == len(cells), "duplicate intervention")
        charge = 0
        for (i, key), mode in product(enumerate(keys), sorted(grid.MODES)):
            base = roster.prior(data, key, mode, s)
            charge += int(base[4] or s in run.trial.base.SAMPLE)
            n += base[4]
            if (i, mode) in local:
                f, blob = local.pop((i, mode))
                block = bytes.fromhex(blob)
                width = len(run.FIELDS)
                rows = [block[j : j + width] for j in range(0, len(block), width)]
                values = validate(f, rows)
                require(values["stay"] == base and base[4], "new admission")
                count(tally, ("whole", mode, key[1]), f, rows)
                steps[mode]["whole", s, i] = f
                tables["moves"].append(
                    {
                        "seed": s,
                        "mode": mode,
                        **prior.identity(key),
                        "helper": f["helper"],
                        "patient": f["patient"],
                        "known": f["known"],
                        "public": f["public"],
                        "turn": f["turn"],
                        "method": f["method"],
                        "cost": f["cost"],
                        "hp": f["hp"],
                        "maximum": f["maximum"],
                        "data": blob,
                    }
                )
            else:
                values = dict.fromkeys(station.PLANS, base)
            total.collect(key, mode, s, hero, values)
        require(not local and charge == admitted, "unaccounted station")
        if seed in run.trial.base.SAMPLE:
            require(fresh == admitted == len(keys) * 2, "shared control")
            unshared += 1
        paid += fresh
    require(unshared == 6 and len(keys) == 548, "census changed")
    total.emit(tables)
    return {"stationArrivals": n, "independentRuns": paid, "unshared": unshared}


def report(tables, panels, records, stories, controls, keys):
    tally = defaultdict(Counter)
    steps = {m: {} for m in grid.MODES}
    subgroups(records, stories, controls, tables, tally, steps)
    status = whole(panels, keys, tables, tally, steps)
    for (label, m, group, cue, plan), d in sorted(tally.items()):
        require(sum(d[k] for k in NEXT[1:]) == d["n"], "missing patient")
        tables["contacts"].append({"sample": label, "mode": m, "group": group, "cue": cue, "plan": plan, **d})
    # An opportunity itself can depend on geometry. Check the union,
    # not just entries that appeared with both rulers.
    union = set().union(*steps.values())
    status["localGrid"] = grid.choose(
        {m: {k: z.get(k) for k in sorted(union)} for m, z in steps.items()}, audit_step
    )
    return status
