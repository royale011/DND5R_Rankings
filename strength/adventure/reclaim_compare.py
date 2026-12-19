"""Conditional repairs do not change the denominator of a career contrast."""

import itertools
from collections import Counter, defaultdict
from fractions import Fraction

from .chain_catalog import require
from .reclaim_split import CASES, CONTROL, KEEP
from .secure_checks import direction

PAIRS = (
    ("same", "walk"),
    ("same", "wait"),
    ("walk", "wait"),
    ("same", "wounded"),
    ("wait", "magic"),
    ("wait", "pair"),
    ("wait", "both"),
    ("same", "both"),
)
FIELDS = (
    "delivered",
    "returned",
    "acquired",
    "outside",
    "dead",
    "selfSafe",
    "otherSafe",
    "selfDead",
    "otherDead",
    "passed",
    "totalSlots",
)


def vector(data, hero):
    posted, cost, magic, one, *row = data
    v = dict(zip(KEEP, row, strict=True))
    require(
        0 <= posted < 16
        and not posted & ~v["restored"]
        and not posted & ~v["outside"]
        and not v["passed"] & ~v["outside"]
        and not v["dead"] & v["outside"]
        and v["delivered"] == int(bool(v["passed"]))
        and v["returned"] == int(v["passed"] == 15)
        and v["delivered"] <= v["atDoor"] <= v["acquired"]
        and bool(cost) == bool(posted)
        and not (posted and v["arrived"]),
        "unwitnessed return",
    )
    v.update(
        staged=int(posted > 0),
        people=posted.bit_count(),
        time=cost,
        noMagic=magic,
        single=one,
        revivedSafe=(v["restored"] & v["outside"]).bit_count(),
        revivedDead=(v["restored"] & v["dead"]).bit_count(),
        otherLoss=(v["dead"] & ~v["restored"]).bit_count(),
        selfSafe=int(v["outside"] >> hero & 1),
        selfDead=int(v["dead"] >> hero & 1),
    )
    for k in ("outside", "passed", "dead", "restored", "home"):
        v[k] = v[k].bit_count()
    v.update(otherSafe=v["outside"] - v["selfSafe"], otherDead=v["dead"] - v["selfDead"])
    return v


def summarize(entries, cases, tally, group, tables, plans):
    seat = {seed: seats.index(0) for seed, seats, _ in cases}
    batches = sorted({seed // 10000 for seed in seat})
    conditional = defaultdict(Counter)
    totals = {}
    changed = defaultdict(Counter)
    for (name, policy, m, b), v in tally.items():
        if policy in CASES:
            for tag in CONTROL:
                totals[name, policy + "/" + tag, m, b] = Counter({key: v[key] for key in FIELDS})
    for seed, name, m, plans_in in entries:
        if seed not in seat:
            continue
        for policy, rows in plans_in:
            stats = {tag: vector(row, seat[seed]) for tag, row in zip(CONTROL, rows, strict=True)}
            same = stats["same"]
            require(all(x["restored"] == same["restored"] for x in stats.values()), "changed who returned")
            for tag, v in stats.items():
                key = (name, policy, m, tag)
                diff = totals[name, policy + "/" + tag, m, seed // 10000]
                conditional[key].update(v)
                conditional[key]["n"] += 1
                for k in FIELDS:
                    diff[k] += v[k] - same[k]
            for a, b in PAIRS:
                left, right = stats[a], stats[b]
                c = changed[name, policy, m, a, b]
                c["gain"] += int(right["delivered"] > left["delivered"])
                c["loss"] += int(right["delivered"] < left["delivered"])
                c["pickupGain"] += int(right["acquired"] > left["acquired"])
                c["pickupLoss"] += int(right["acquired"] < left["acquired"])
                c["lostCaster"] += int(right["acquired"] < left["acquired"] and right["noMagic"])
                c["lostSolo"] += int(right["acquired"] < left["acquired"] and right["single"])
                c["moreDead"] += int(right["otherLoss"] > left["otherLoss"])
                c["lessDead"] += int(right["otherLoss"] < left["otherLoss"])
                c["moreOut"] += int(right["outside"] > left["outside"])
                c["lessOut"] += int(right["outside"] < left["outside"])
    for (name, p, m, t), v in sorted(conditional.items()):
        tables["return"].append({"sample": group, "path": name, "mode": m, "plan": p, "choice": t, **v})
    for (name, p, m, a, b), v in sorted(changed.items()):
        tables["duty"].append({"sample": group, "path": name, "mode": m, "plan": p, "from": a, "to": b, **v})
    for p in CASES:
        for j in range(0, len(batches), 2):
            arm_pairs = tuple((p + "/" + a, p + "/" + b) for a, b in PAIRS)
            direction(
                tables,
                "reclaim-split-" + str(batches[j]) + "-" + p,
                totals,
                "Ref",
                arm_pairs,
                FIELDS,
                batches[j : j + 2],
            )
    for name, p, m in sorted({k[:3] for k in totals}):
        base, tag = p.split("/")
        v = Counter()
        for b in batches:
            v.update(totals[name, p, m, b])
        require(
            tally[name, base, m, batches[0]]["regained"] >= 0
            and sum(tally[name, base, m, b]["regained"] for b in batches)
            == conditional[name, base, m, tag]["n"],
            "partial replays",
        )
        tables["whole"].append(
            {"sample": group, "path": name, "mode": m, "plan": base, "choice": tag, "n": len(cases), **v}
        )
    for p, m in sorted({k[1:3] for k in totals}):
        base, tag = p.split("/")
        for metric in FIELDS:
            scale = Fraction(
                1 if metric == "totalSlots" else 100,
                len(cases)
                * {"outside": 4, "passed": 4, "dead": 4, "otherSafe": 3, "otherDead": 3}.get(metric, 1),
            )

            def mean(name, p=p, m=m, metric=metric, scale=scale):
                return sum(totals[name, p, m, b][metric] for b in batches) * scale

            for person, schedule in plans.items():
                ref = mean("Ref")
                r = schedule.describe({k: mean(k) - ref for k in schedule.paths})
                tables["split"].append(
                    {
                        "sample": group,
                        "mode": m,
                        "plan": base,
                        "choice": tag,
                        "identity": person,
                        "n": len(cases),
                        "metric": metric,
                        "ref": float(ref),
                        "net": float(r.point),
                        "low": float(r.low),
                        "high": float(r.high),
                    }
                )

    return totals


def retries(entries, split, cases, tally, group, tables, plans, prior):
    from .reclaim_retry import BASES, RULES

    follow = {}
    seat = {seed: seats.index(0) for seed, seats, _ in cases}
    batches = sorted({seed // 10000 for seed in seat})
    groups = [(p, a) for p in BASES for a in (("same", "wait") if p in CASES else ("same",))]
    for (name, p, m, b), v in tally.items():
        if p not in BASES:
            continue
        for a in ("same", "wait") if p in CASES else ("same",):
            data = prior[name, p + "/" + a, m, b] if p in CASES else v
            for rule in ("original", *RULES):
                follow[name, p + "/" + a + "/" + rule, m, b] = Counter({key: data[key] for key in FIELDS})
    records = {(s, k, m, p): v for s, k, m, z in split for p, v in z if s in seat}
    used = set()
    summary = defaultdict(Counter)
    for s, k, m, rows in entries:
        if s not in seat:
            continue
        for p, tag, before, log in rows:
            prior_arms = records.get((s, k, m, p))
            rear = prior_arms[CONTROL.index("wait")] if prior_arms else None
            if tag == "wait":
                require(rear and rear[0], "did not split")
            if prior_arms:
                require(before == prior_arms[CONTROL.index(tag)][4:], "different split")
            tags = [tag]
            if tag == "same" and p in CASES and (not rear or not rear[0]):
                tags.append("wait")
            before_data = vector([0, 0, 0, 0, *before], seat[s])
            require(not before_data["acquired"], "repeated success")
            for a in tags:
                ident = (s, k, m, p, a)
                require(ident not in used, "duplicate trial")
                used.add(ident)
                for rule, (v, steps, down, duration) in zip(RULES, log, strict=True):
                    row = vector([*(rear[:4] if a == "wait" and rear else [0, 0, 0, 0]), *v], seat[s])
                    names = (k, p + "/" + a + "/" + rule, m, s // 10000)
                    for metric in FIELDS:
                        follow[names][metric] += row[metric] - before_data[metric]
                    casts = sum(t[2] > 0 for t in steps)
                    contacts = len(steps) - casts
                    require(
                        casts <= int(rule == "slot")
                        and (not steps or rule != "resolve")
                        and all(b[0] > z[0] for z, b in itertools.pairwise(steps))
                        and sum(t[4] for t in steps if not t[2]) == row["acquired"]
                        and all(not (t[4] and not t[2]) for t in steps[:-1])
                        and all(t[1] in range(4) and t[2] in (0, 3, 4, 5) and 0 <= t[3] <= 20 for t in steps),
                        "improper retry",
                    )
                    c = summary[k, m, p, a, rule]
                    c.update(
                        n=1,
                        down=down,
                        actions=duration,
                        contacts=contacts,
                        casts=casts,
                        damage=sum(t[3] for t in steps),
                        acquired=row["acquired"],
                        delivered=row["delivered"],
                        returned=row["returned"],
                        outChange=row["outside"] - before_data["outside"],
                        extraDead=row["dead"] - before_data["dead"],
                        cost=row["totalSlots"] - before_data["totalSlots"],
                    )
                    # Addresses per volunteer, not one global sequence of saves.
                    if a == tag and rule == "slot" and steps:
                        for idx, (tick, actor, rank, harm, success) in enumerate(steps):
                            tables["touch"].append(
                                {
                                    "seed": s,
                                    "path": k,
                                    "mode": m,
                                    "plan": p,
                                    "choice": a,
                                    "step": idx,
                                    "round": tick,
                                    "seat": actor,
                                    "slot": rank,
                                    "cost": harm,
                                    "success": success,
                                    "delivered": row["delivered"],
                                }
                            )
    for (k, m, p, a, rule), v in sorted(summary.items()):
        tables["attempts"].append(
            {"sample": group, "path": k, "mode": m, "plan": p, "choice": a, "policy": rule, **v}
        )
    pairs = []
    for p, a in groups:
        t = p + "/" + a + "/"
        pairs.extend(
            (t + x, t + y)
            for x, y in (("original", "resolve"), ("resolve", "fit"), ("fit", "slot"), ("original", "slot"))
        )
        if a == "wait":
            pairs.extend((p + "/same/" + rule, t + rule) for rule in RULES)
    for j in range(0, len(batches), 2):
        direction(
            tables, "reclaim-retry-" + str(batches[j]), follow, "Ref", pairs, FIELDS, batches[j : j + 2]
        )
    full = {}
    for name, decision, m in sorted({k[:3] for k in follow}):
        p, a, rule = decision.split("/")
        vals = Counter()
        for b in batches:
            vals.update(follow[name, decision, m, b])
        if rule != "original":
            n = sum(
                tally[name, p, m, b]["engine"] - follow[name, p + "/" + a + "/original", m, b]["acquired"]
                for b in batches
            )
            require(summary[name, m, p, a, rule]["n"] == n, "missed a failed touch")
        require(
            0 <= vals["returned"] <= vals["delivered"] <= vals["acquired"] <= len(cases)
            and vals["passed"] <= vals["outside"] <= 4 * len(cases) - vals["dead"],
            "unreachable outcome",
        )
        full[name, decision, m] = vals
        tables["adjusted"].append(
            {
                "sample": group,
                "path": name,
                "mode": m,
                "plan": p,
                "choice": a,
                "policy": rule,
                "n": len(cases),
                **vals,
            }
        )
    for decision, m in sorted({k[1:] for k in full}):
        p, a, rule = decision.split("/")
        for metric in FIELDS:
            scale = Fraction(
                1 if metric == "totalSlots" else 100,
                len(cases)
                * {"outside": 4, "passed": 4, "dead": 4, "otherSafe": 3, "otherDead": 3}.get(metric, 1),
            )
            ref = full["Ref", decision, m][metric]
            for person, schedule in plans.items():
                result = schedule.describe(
                    {k: (full[k, decision, m][metric] - ref) * scale for k in schedule.paths}
                )
                tables["score"].append(
                    {
                        "sample": group,
                        "mode": m,
                        "plan": p,
                        "choice": a,
                        "policy": rule,
                        "identity": person,
                        "metric": metric,
                        "n": len(cases),
                        "ref": float(ref * scale),
                        "mean": float(result.point + ref * scale),
                        "net": float(result.point),
                        "low": float(result.low),
                        "high": float(result.high),
                    }
                )

    return full


def orders(raw, cases, group, plans, modes, paths, adjusted, tables):
    from .reclaim_duty import KEYS, ORDERS, PLANS

    pairs = (
        ("together", "walk"),
        ("together", "injuries"),
        ("together", "solo"),
        ("together", "duo"),
        ("together", "trio"),
        ("together", "portal"),
        ("walk", "duo"),
        ("duo", "portal"),
        ("duo", "trio"),
    )
    comparisons = tuple((p + "/" + a, p + "/" + b) for a, b in pairs for p in PLANS)
    batches = sorted({seed // 10000 for seed, _, _ in cases})
    totals = defaultdict(Counter)
    matched = defaultdict(Counter)
    changes = defaultdict(Counter)
    for (seed, seats, trio), (s, rows) in zip(sorted(cases), raw, strict=True):
        require(
            s == seed
            and len(rows) == len(paths) * len(modes)
            and {(k, m) for k, m, obs in rows} == {(k, m) for k in paths for m in modes},
            "missing order",
        )
        hero = seats.index(0)
        for k, m, arms in rows:
            for p, obs in zip(PLANS, arms, strict=True):
                states = {}
                for tag, data in zip(ORDERS, obs, strict=True):
                    v = dict(zip(KEYS, data, strict=True))
                    rear, out, passed, lost, active = (
                        v[j] for j in ("rear", "outside", "passed", "dead", "exposed")
                    )
                    require(
                        all(0 <= x < 16 for x in (rear, out, passed, lost, active))
                        and not rear & active
                        and not rear & ~out
                        and not out & lost
                        and not passed & ~out
                        and not (v["arrived"] and rear)
                        and (tag not in ("walk", "together") or not rear)
                        and v["delivered"] == int(bool(passed))
                        and v["returned"] == int(passed == 15)
                        and v["delivered"] <= v["acquired"] <= int(bool(active))
                        and bool(v["extra"]) == bool(rear),
                        "invalid split or visible threat",
                    )
                    v.update(
                        selfSafe=(out >> hero) & 1,
                        selfDead=(lost >> hero) & 1,
                        othersLeft=int(bool(rear)),
                        activeDead=(active & lost).bit_count(),
                        activeSafe=(active & out).bit_count(),
                        partyOut=int(out == 15),
                        onlyOne=int(active.bit_count() == 1),
                        unsafeAfterPickup=int(v["acquired"] and not v["delivered"]),
                        onlyBearer=int(active.bit_count() == 1 and v["acquired"] and not v["delivered"]),
                    )
                    if rear:
                        for ref in ("together", "walk"):
                            u = dict(zip(KEYS, obs[ORDERS.index(ref)], strict=True))
                            require(active | rear == u["exposed"], "different decision population")
                            for lane, persons in (("entry", active), ("outside", rear)):
                                pivot = matched[k, m, p, tag, ref, lane]
                                start = u["dead"] & persons
                                end = lost & persons
                                a = u["outside"] & persons
                                b = out & persons
                                pivot.update(
                                    cases=1,
                                    people=persons.bit_count(),
                                    hero=int(bool(persons & (1 << hero))),
                                    priorDead=start.bit_count(),
                                    nowDead=end.bit_count(),
                                    extra=(end & ~start).bit_count(),
                                    averted=(start & ~end).bit_count(),
                                    priorSafe=a.bit_count(),
                                    nowSafe=b.bit_count(),
                                    gained=(b & ~a).bit_count(),
                                    lost=(a & ~b).bit_count(),
                                    priorDelivered=u["delivered"],
                                    nowDelivered=v["delivered"],
                                    priorReturned=u["returned"],
                                    nowReturned=v["returned"],
                                    priorUnresolved=(persons & ~(a | start)).bit_count(),
                                    nowUnresolved=(persons & ~(b | end)).bit_count(),
                                )
                    for x in ("rear", "outside", "passed", "dead", "exposed"):
                        v[x] = v[x].bit_count()
                    v.update(otherSafe=v["outside"] - v["selfSafe"], otherDead=v["dead"] - v["selfDead"])
                    states[tag] = v
                    totals[k, p + "/" + tag, m, s // 10000].update(v)
                for a, b in pairs:
                    before, after = states[a], states[b]
                    change = changes[k, p, m, a, b]
                    change["gained"] += int(after["delivered"] > before["delivered"])
                    change["lost"] += int(after["delivered"] < before["delivered"])
                    change["moreDeaths"] += int(after["dead"] > before["dead"])
                    change["fewerDeaths"] += int(after["dead"] < before["dead"])
                    change["moreSafe"] += int(after["outside"] > before["outside"])
                    change["fewerSafe"] += int(after["outside"] < before["outside"])
                    change["moreActiveDead"] += int(after["activeDead"] > before["activeDead"])
                    change["fewerActiveDead"] += int(after["activeDead"] < before["activeDead"])
    for (k, m, p, tag, ref, lane), c in sorted(matched.items()):
        tables["exposure"].append(
            {"sample": group, "path": k, "mode": m, "plan": p, "choice": tag, "base": ref, "side": lane, **c}
        )
    for j in range(0, len(batches), 2):
        direction(
            tables,
            "reclaim-orders-" + str(batches[j]),
            totals,
            "Ref",
            comparisons,
            FIELDS,
            batches[j : j + 2],
        )
    for (k, p, m, a, b), delta in sorted(changes.items()):
        tables["trade"].append(
            {
                "sample": group,
                "mode": m,
                "path": k,
                "plan": p,
                "base": a,
                "choice": b,
                "n": len(cases),
                **delta,
            }
        )
    full = {}
    for k, decision, m in sorted({x[:3] for x in totals}):
        p, a = decision.split("/")
        v = Counter()
        for b in batches:
            v.update(totals[k, decision, m, b])
        if a == "together":
            require(
                all(adjusted[k, p + "/same/slot", m][key] == v[key] for key in FIELDS),
                "unmatched earlier recovery",
            )
        full[k, decision, m] = v
        tables["orders"].append(
            {"sample": group, "mode": m, "path": k, "plan": p, "choice": a, "n": len(cases), **v}
        )
    for decision, m in sorted({x[1:] for x in full}):
        p, a = decision.split("/")
        for metric in (*FIELDS, "partyOut", "activeDead"):
            scale = Fraction(
                1 if metric == "totalSlots" else 100,
                len(cases)
                * {"outside": 4, "passed": 4, "dead": 4, "otherSafe": 3, "otherDead": 3, "activeDead": 4}.get(
                    metric, 1
                ),
            )
            ref = full["Ref", decision, m][metric]
            for person, schedule in plans.items():
                result = schedule.describe(
                    {k: (full[k, decision, m][metric] - ref) * scale for k in schedule.paths}
                )
                tables["net"].append(
                    {
                        "sample": group,
                        "mode": m,
                        "plan": p,
                        "choice": a,
                        "identity": person,
                        "metric": metric,
                        "n": len(cases),
                        "ref": float(ref * scale),
                        "mean": float(result.point + ref * scale),
                        "net": float(result.point),
                        "low": float(result.low),
                        "high": float(result.high),
                    }
                )
