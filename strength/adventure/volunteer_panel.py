"""Whole panels only. No point estimate for unobserved continuations."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from strength.adventure import repeated_scoring as tree
from strength.adventure.chain_catalog import require

if __package__:
    from . import volunteer_ledger as ledger
else:
    import volunteer_ledger as ledger

check = ledger.checks
base = ledger.base
crew = ledger.crew
REF = check.REF


def compare(z, v, book, labels):
    if z is None:
        book["blocked"] += 1
        return
    book["n"] += 1
    for k in labels:
        if z[k] != v[k]:
            book[k + "Different"] += 1
            book[k + "Delta"] += v[k] - z[k]


def named(stats, mode, x):
    t, values, late = x
    counts = dict(zip(crew.METRICS, values, strict=True))
    result = check.entry(stats, mode, t, values, late, resolved=True)
    require(not counts["generated"] or not counts["opportunity"], "duplicate bolt")
    return result


def audit_groups(cases):
    require(len(cases) == 572 and len({c[0] for c in cases}) == 572, "wrong trials")
    for group in (cases[:286], cases[286:]):
        require(
            len({tuple(sorted(t)) for s, m, t in group}) == 286
            and all(
                sorted(m) == [0, 1, 2, 3] and len(set(t)) == 3 for s, m, t in group
            ),
            "bad trios",
        )
        require(
            set(Counter(k for _, _, items in group for k in items).values()) == {66},
            "unbalanced roster",
        )
    return [
        {
            "ordinal": i,
            "seed": s,
            "seat": slots.index(0),
            "party": "/".join(t),
            "order": "".join(map(str, slots)),
        }
        for i, (s, slots, t) in enumerate(cases)
    ]


def measurements(deck, receive, meetings):
    earlier = check.retained()
    cases = base.groups.cases("fresh")
    roster = audit_groups(cases)
    rows = ledger.bundles(deck)
    order = [key for key, _ in rows.values()]
    counts = defaultdict(Counter)
    load = defaultdict(Counter)
    stage = defaultdict(Counter)
    first = set()
    calls = {}
    testimony = {}
    for t in meetings:
        key = t["seed"], t["index"], t["grid"]
        require(
            key not in testimony
            and t["nor"] > 0
            and t["opponents"] == 7
            and (t["court"] or t["office"])
            and t["count"] >= 2,
            "no surviving witness",
        )
        require(
            t["recipient"] in range(4)
            and t["carrier"] == t["holder"]
            and bool(t["recovered"]) == (t["recipient"] != t["carrier"]),
            "transfer mismatch",
        )
        testimony[key] = t
    raw = Counter()
    for ordinal, case in enumerate(cases):
        seed, places, _trio = case
        hero = places.index(0)
        part = "a" if ordinal < 286 else "b"
        actual, a, b, c = receive(case)
        require(seed == actual and len(a) == 56 and len(c) == 108, "incomplete crew")
        follow = {(who, m): value for who, m, value in b}
        require(len(follow) == len(b), "duplicate meeting")
        ix = iter(a + c)
        for position, (k, idx, plan) in enumerate(ledger.assigned(case, rows)):
            name, role, _variant = k
            cargo, floor, uncertain = ledger.cargo_record(plan)
            item = load[position]
            item.update(cargo)
            item["min"] = min(item.get("min", floor), floor)
            if uncertain is not None:
                item["conditional"] = min(item.get("conditional", uncertain), uncertain)
            for day, m in product(check.DAYS, check.MODES):
                row = next(ix)
                require(row[1:4] == [idx, day, m], "wrong hand or order")
                if position < 14:
                    require(row[0] == name, "changed order")
                    before, paid, spent = row[4]
                    ok = day != "colossus" or ledger.orig(
                        tuple(z.name for z in plan.equipment)
                    )
                    require(ok == (before is not None), "unexpected pressure")
                    x = check.details(before[: len(base.DETAIL)]) if ok else None
                    y, z = [check.details(u[: len(base.DETAIL)]) for u in (paid, spent)]
                    if name in ("Ref", "Wizard"):
                        archived = earlier.pop((seed, name, day, m))
                        require(
                            archived
                            == before[: len(base.tr.METRICS)]
                            + before[len(base.DETAIL) :],
                            "different baseline",
                        )
                    if day == "station":
                        require(x == y, "different equipment in road control")
                    if "Sorcerer" not in {a.name for a in plan.equipment}:
                        require(paid == spent, "unpaid branch changed")
                    for label, l, r in (("packs", x, y), ("armor", y, z)):
                        compare(
                            l,
                            r,
                            stage[name, m, day, label],
                            (
                                "patrol",
                                "task",
                                "acquired",
                                "slots",
                                "late",
                                "safe",
                                "dead",
                                "confirmed",
                                "loss",
                            ),
                        )
                    if not ok:
                        first.add((seed, position))
                    prior = follow.pop((name, m), None) if day == "station" else None
                    live = check.entry(
                        day, hero, spent[: len(base.DETAIL)], after=prior, resolved=True
                    )
                    controls = {}
                else:
                    require(tuple(row[0]) == k, "wrong manuscript")
                    live, without, partial = row[4:]
                    signed = (
                        name in crew.roles_loadout.SUBS
                        or name in crew.roles_loadout.BUILDS
                    )
                    require(
                        signed == (without is not None)
                        and (partial is not None)
                        == (
                            role == "build"
                            and name in crew.roles_loadout.BUILDS
                            and name != crew.roles_loadout.EXPERT
                        ),
                        "ability coverage",
                    )
                    live = named(day, hero, live)
                    controls = {
                        arm: named(day, hero, q)
                        for arm, q in (("without", without), ("separate", partial))
                        if q
                    }
                if day == "station" and live["finish"]:
                    witness = testimony.pop((seed, position, m))
                    require(
                        (witness["when"] == "late") == bool(live["late"])
                        and (
                            not live["late"]
                            or (
                                witness["delay"] == live["delay"]
                                and witness["woke"] == live["woke"]
                            )
                        ),
                        "different delivery",
                    )
                for arm, s in (("live", live), *controls.items()):
                    raw[arm] += 1
                    require(
                        0 <= s["first"] <= 3
                        and s["finish"] in (0, 1)
                        and 0 <= s["residual"] <= 3,
                        "bad milestone",
                    )
                    for label in (part, "all"):
                        counts[label, m, day, k, arm].update(s)
                    if arm != "live":
                        for label in (part, "all"):
                            agg = counts[label, m, day, k, arm]
                            agg["gain"] += int(live["finish"] > s["finish"])
                            agg["lost"] += int(live["finish"] < s["finish"])
                if m == "square" and position in (0, 1, 8, 13):
                    calls.setdefault((day, k), []).append(
                        (live["finish"], live["open"])
                    )
        require(not follow, "unknown late return")
    require(not earlier and not testimony, "unmatched history")
    require(
        dict(raw) == {"live": 93808, "without": 48048, "separate": 6864},
        "changed observation count",
    )
    # Source IDs exceed uint32. Use a registered ordinal only for diagnostics.
    # It is never sent to the dice stream and remains bijective in roster.csv.
    for (d, k), samples in calls.items():
        if k == REF:
            continue

        def leaf(i, arm, data):
            low, _ = data
            return tree.Leaf(f"{arm}/{cases[i][0]}", F(low), F(1))

        observed = [
            tree.Pair(i, leaf(i, "own", a), leaf(i, "ref", b))
            for i, (a, b) in enumerate(zip(samples, calls[d, REF], strict=True))
        ]
        result = tree.cohort(tree.Design(()), range(572), observed)
        require(
            sum(r.confirmed for r in result)
            == counts["all", "square", d, k, "live"]["finish"]
            - counts["all", "square", d, REF, "live"]["finish"],
            "different paired count",
        )
    report = check.report(counts, order)
    keys = list(dict.fromkeys(col for r in report for col in r))
    for r in report:
        for col in keys:
            r.setdefault(col, 0)
    changes = []
    for (name, m, day, label), y in sorted(stage.items()):
        line = {
            "index": order.index(
                (name, "replacement" if name == "Ref" else "base", "")
            ),
            "grid": m,
            "day": day,
            "condition": label,
        }
        require(y["n"] + y["blocked"] == 572, "lost opening")
        line.update(n=y["n"], blocked=y["blocked"])
        for k in (
            "patrol",
            "task",
            "acquired",
            "slots",
            "late",
            "safe",
            "dead",
            "confirmed",
            "loss",
        ):
            for end in ("Different", "Delta"):
                line[k + end] = y[k + end]
        changes.append(line)
    manifest = []
    for i, key in enumerate(order):
        if "conditional" not in load[i]:
            load[i]["conditional"] = ""
        manifest.append(
            dict(index=i, identity=key[0], role=key[1], variant=key[2], **load[i])
        )
    return {
        "roster": roster,
        "parties": manifest,
        "outcomes": report,
        "supply": changes,
        "crossings": check.sensitivity(counts, order),
        "directions": check.switches(counts, order),
    }, dict(raw, blocked=len(first))
