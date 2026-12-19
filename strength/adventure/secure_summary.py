"""Person-matched observations. A new exposure updates a person, never duplicates a rescue."""

from collections import Counter, defaultdict
from itertools import product

from . import secure_extend as after
from . import secure_features as more
from . import secure_focus as focus
from . import secure_pairs as match
from . import secure_trials as trials
from .chain_catalog import require
from .roles_loadout import choose
from .secure_day import FIELDS, STOPS
from .secure_people import Status

REF = trials.REF


def identity(k):
    return dict(zip(("identity", "role", "variant"), k, strict=True))


def unpack(raw):
    row = dict(zip(FIELDS, raw, strict=True))
    end = Status.reconcile(15, row["safe"], row["dead"])
    initial = Status.reconcile(15, row["roadSafe"], row["roadDead"])
    require(not end.safe & ~initial.safe and not initial.dead & ~end.dead, "unsupported change")
    require(
        not row["dying"] & ~end.open
        and not row["stable"] & (row["ready"] | row["dead"] | row["dying"])
        and not row["ready"] & (row["dead"] | row["dying"]),
        "injury conflict",
    )
    require(
        not row["held"] & ~15 and (initial.safe & row["held"]) == (end.safe & row["held"]), "offsite action"
    )
    require(
        row["joined"] <= row["roof"] <= row["court"] <= row["dispatch"] <= 1
        and row["ownSlots"] <= row["slots"],
        "broken transition",
    )
    require(not row["extra"] > row["care"] * 2 and 0 <= row["stop"] < len(STOPS), "action cost")
    require(
        not row["patrolSafe"] & ~row["patrol"]
        and not row["patrolSafe"] & row["patrolDead"]
        and not row["patrolBack"] & ~row["patrol"],
        "lost patrol",
    )
    require(not row["stationSafe"] & row["stationDead"], "contradictory evidence")
    return row, initial, end


def place(row):
    # The assigned PC cohort is stable across all custody decisions.
    if row["dispatch"]:
        return (0, row["held"], 15 & ~row["held"])
    return 15, 0, 0


LOCATIONS = ("stopped", "held", "went")


def encounters(a, b):
    sa, da = a.safe, a.dead
    sb, db = b.safe, b.dead
    return (
        (sa & sb).bit_count(),
        (sa & db).bit_count(),
        (sa & b.open).bit_count(),
        (da & sb).bit_count(),
        (da & db).bit_count(),
        (da & b.open).bit_count(),
        (a.open & sb).bit_count(),
        (a.open & db).bit_count(),
        (a.open & b.open).bit_count(),
    )


def record(d, s, hero, other):
    r, early, end = s
    ref, first, final = other
    who = 1 << hero
    d["n"] += 1
    for k in (
        "dispatch",
        "court",
        "roof",
        "joined",
        "window",
        "slots",
        "ownSlots",
        "care",
        "extra",
        "minute",
    ):
        d[k] += r[k]
    for k in (
        "stable",
        "dying",
        "ready",
        "revived",
        "stationSafe",
        "stationDead",
        "patrol",
        "patrolSafe",
        "patrolDead",
        "patrolBack",
    ):
        d[k] += r[k].bit_count()
    for k, u, v in (("first", early, first), ("final", end, final)):
        d[k + "Safe"] += u.safe.bit_count()
        d[k + "Dead"] += u.dead.bit_count()
        d[k + "Open"] += u.open.bit_count()
        d[k + "All"] += u.safe == 15
        for field, x in zip(
            ("SS", "SD", "SU", "DS", "DD", "DU", "US", "UD", "UU"), encounters(u, v), strict=True
        ):
            d[k + field] += x
        d[k + "Self"] += bool(u.safe & who)
        d[k + "SelfDead"] += bool(u.dead & who)
        d[k + "SelfOpen"] += bool(u.open & who)
        d[k + "SelfNet"] += bool(u.safe & who) - bool(v.safe & who)
    d["lostLater"] += (early.safe & end.dead).bit_count()
    d["uncertainLater"] += (early.safe & end.open).bit_count()
    for key, mask in zip(LOCATIONS, place(r), strict=True):
        d[key + "N"] += mask.bit_count()
        d[key + "Safe"] += (end.safe & mask).bit_count()
        d[key + "Dead"] += (end.dead & mask).bit_count()
        d[key + "Open"] += (end.open & mask).bit_count()
    deployed = place(r)[2]
    theirs = place(ref)[2]
    d["newExposure"] += (deployed & ~theirs).bit_count()
    d["avoidedExposure"] += (theirs & ~deployed).bit_count()
    shared = deployed & theirs
    d["together"] += shared.bit_count()
    d["sharedSafeNet"] += (shared & end.safe).bit_count() - (shared & final.safe).bit_count()
    d["stoppedTogether"] += (~(deployed | theirs) & 15).bit_count()
    d["sharedStopNet"] += (~(deployed | theirs) & end.safe).bit_count() - (
        ~(deployed | theirs) & final.safe
    ).bit_count()
    d["onlyOneWentNet"] += ((deployed ^ theirs) & end.safe).bit_count() - (
        (deployed ^ theirs) & final.safe
    ).bit_count()


def summarize(d, peer):
    q = dict(d)
    n = d["n"]
    require(n == peer["n"] and n > 0, "unmatched reserve")
    for k in ("first", "final"):
        require(d[k + "Dead"] + d[k + "Open"] + d[k + "Safe"] == 4 * n, "missing evidence")
        q[k + "Others"] = d[k + "Safe"] - d[k + "Self"]
        q[k + "OthersDead"] = d[k + "Dead"] - d[k + "SelfDead"]
        q[k + "OthersOpen"] = d[k + "Open"] - d[k + "SelfOpen"]
        delta = q[k + "Net"] = d[k + "Safe"] - peer[k + "Safe"]
        q[k + "OthersNet"] = delta - d[k + "SelfNet"]
        q[k + "AllNet"] = d[k + "All"] - peer[k + "All"]
        q[k + "NetPP"] = match.rate(delta, 4 * n)
        q[k + "LowPP"] = match.rate(delta - peer[k + "Open"], 4 * n)
        q[k + "HighPP"] = match.rate(delta + d[k + "Open"], 4 * n)
        q[k + "SelfPP"] = match.rate(d[k + "SelfNet"], n)
        q[k + "OthersPP"] = match.rate(q[k + "OthersNet"], 3 * n)
    require(d["firstSafe"] == d["lostLater"] + d["uncertainLater"] + d["finalSafe"], "unexplained losses")
    for k in ("Safe", "Dead", "Open"):
        require(sum(d[name + k] for name in LOCATIONS) == d["final" + k], "unplaced member")
    require(
        d["sharedSafeNet"] + d["sharedStopNet"] + d["onlyOneWentNet"] == q["finalNet"], "different comparison"
    )
    q.update(eligible=0, joinedNet=d["joined"] - peer["joined"], rescueNet=d["patrol"] - peer["patrol"])
    return q


def combine(d):
    totals = defaultdict(Counter)
    for (k, m, b), r in d.items():
        totals[k, m].update(r)
    return totals


def patch(records, rows, mode_set, actions, changes, b):
    keys = set(product(more.PACKAGES, mode_set))
    require(len(keys) == len(rows), "wrong choices")
    for name, m, off, on, log, remaining in rows:
        keys.remove((name, m))
        key = (name, "subclass", "")
        index = (key, "flurry", m)
        require(records[index] == bytes.fromhex(off), "unexplained changes in disabled actions")
        before = unpack(records[index])
        records[index] = bytes.fromhex(on)
        new = unpack(records[index])
        cell = changes[key, m, b]
        cell.update(
            n=1,
            changed=on != off,
            safe=new[2].safe.bit_count() - before[2].safe.bit_count(),
            dead=new[2].dead.bit_count() - before[2].dead.bit_count(),
            saved=new[0]["patrol"].bit_count() - before[0]["patrol"].bit_count(),
            joined=new[0]["joined"] - before[0]["joined"],
        )
        require(
            len(remaining) == 4
            and min(remaining) >= 0
            and log.get("pass/spentPsi", 0) + log.get("fort/spentPsi", 0) <= 11,
            "overdraft",
        )
        actions[key, m, b].update(log)
    require(not keys, "missing upgrade")


def projected(cards, prices, tables):
    old = defaultdict(list)
    new = defaultdict(list)
    for label, weights in sorted(cards.items()):
        k = label[:3]

        def signature(h, name=k[0]):
            return more.prepared(name, h) if name in more.PACKAGES else choose(name, h)

        old[tuple((trials.t.hand_group(h, prices, choose(k[0], h)), w) for h, w in weights.items())].append(k)
        new[tuple((trials.t.hand_group(h, prices, signature(h)), w) for h, w in weights.items())].append(k)
    require(
        len(old) == 440 and sum(len(g) for g in old.values() if len(g) > 1) == 132, "old equivalence changed"
    )
    for g in new.values():
        for k in g:
            tables["coverage"].append(
                {**identity(k), "group": g[0][0], "size": len(g), "clause": more.PACKAGES.get(k[0], "")}
            )
    return len(new)


def census(raw, updates, extra, uncached, jobs, maps, tables):
    results = defaultdict(Counter)
    evidence = defaultdict(bytearray)
    acts, changes = defaultdict(Counter), defaultdict(Counter)
    computed = refreshed = 0
    snapshots = {}
    for ((seed, seats, trio), count, data), update, (again, rows) in zip(
        trials.parse("all", raw, jobs, maps), updates, extra, strict=True
    ):
        require(seed == again, "mixed panel")
        if seed in uncached:
            first, second = uncached.pop(seed)
            require(
                first == data and second == after.restored(data, seed, update), "unshared control differs"
            )
        computed += count
        refreshed += update[1]
        batch = seed // 10000
        hero = seats.index(0)
        current_data = after.restored(data, seed, update)
        continued = dict(current_data)
        patch(current_data, rows, maps, acts, changes, batch)
        bases = {m: unpack(current_data[REF, "flurry", m]) for m in maps}
        openings = defaultdict(Counter)
        for (k, _, m), v in current_data.items():
            index = k, m, batch
            r = results[index]
            a = unpack(v)
            record(r, a, hero, bases[m])
            if k != REF:
                cell = openings[m]
                cell["joined"] += a[0]["joined"]
                cell["all"] += a[2].safe == 15
                cell["people"] += a[2].safe.bit_count()
                cell["before"] += a[1].safe.bit_count()
            if k[0] in more.PACKAGES and more.PACKAGES[k[0]] in focus.PROBES:
                snapshots[seed, k[0], m] = v.hex()
            evidence[index].extend(v)
            old = unpack(data[k, "flurry", m])
            actual = unpack(continued[k, "flurry", m])
            r.update(
                continuationSafe=actual[2].safe.bit_count(),
                continuationDead=actual[2].dead.bit_count(),
                continuationJoined=actual[0]["joined"],
                stop=int(old[0]["stop"] == after.LOSS),
                earlierJoined=old[0]["joined"],
                earlierSafe=old[2].safe.bit_count(),
                earlierDead=old[2].dead.bit_count(),
            )
        for m, d in openings.items():
            tables["openings"].append(dict(seed=seed, seat=hero, team="/".join(trio), mode=m, **d))
    require(not uncached, "unverified baselines")
    for k, m, b in results:
        row = results[k, m, b]
        require(row["earlierJoined"] == row["continuationJoined"], "post-mortem alliance")
    for (k, m, b), cell in sorted(results.items()):
        index = {**identity(k), "mode": m, "batch": b}
        require(cell["n"] == 286, "incomplete trio rotation")
        tables["batches"].append({**index, **summarize(cell, results[REF, m, b])})
        tables["seats"].append({**index, "data": bytes(evidence[k, m, b]).hex()})
    for (k, m, b), d in sorted(changes.items()):
        tables["clauses"].append({**identity(k), "mode": m, "batch": b, **d})
        for name, value in sorted(acts[k, m, b].items()):
            tables["use"].append({**identity(k), "mode": m, "batch": b, "action": name, "count": value})
    all_rows = combine(results)
    for (k, m), r in sorted(all_rows.items()):
        tables["routes"].append({**identity(k), "mode": m, **summarize(r, all_rows[REF, m])})
    return computed, refreshed, snapshots, results


def mercy(rows, updates, maps, tables):
    by = defaultdict(Counter)
    examples = {}
    for ((seed, seats, trio), n, d), update in zip(trials.parse("aid", rows, [], maps), updates, strict=True):
        hero = seats.index(0)
        final = after.restored(d, seed, update)
        for (k, tag, m), raw in final.items():
            ref = unpack(final[REF, "flurry", m])
            arm = "ordinary" if k == REF else tag
            r = by[arm, m, seed // 10000]
            v = unpack(raw)
            record(r, v, hero, ref)
            old = unpack(d[k, tag, m])
            r.update(
                stop=int(old[0]["stop"] == after.LOSS),
                earlierJoined=old[0]["joined"],
                earlierSafe=old[2].safe.bit_count(),
                earlierDead=old[2].dead.bit_count(),
            )
            if arm in ("ordinary", "flurry"):
                examples[seed, k[0], m] = v[2], v[0]["joined"], v[0]["slots"]
    for (arm, m, b), d in sorted(by.items()):
        require(d["n"] == 286, "missing Mercy case")
        tables["mercy"].append(dict(plan=arm, mode=m, batch=b, **summarize(d, by["ordinary", m, b])))
    return examples
