"""Supplementary comparisons. Keep the common denominator and actual prices."""

from collections import Counter, defaultdict
from itertools import product

from . import secure_checks
from . import timely_cost as cost
from . import timely_gate as gate
from . import timely_review as review
from . import timely_trials as study
from .chain_catalog import require
from .secure_people import rate


def paid(record):
    require(
        len(record) == review.SIZE + len(cost.COST) and all(type(i) is int and i >= 0 for i in record),
        "missing expenditure",
    )
    r = review.status(bytes(record[: review.SIZE]))
    a = dict(zip(cost.COST, record[review.SIZE :], strict=True))
    slots = cost.COST[9:15]
    require(
        a["high"]
        == a["bonusPaid"] + a["mainPaid"]
        == sum(a[x] for x in ("lay", "word", "touch", "heal"))
        == a["lay"] + a["stoppedHeal"] + sum(a[x] for x in slots)
        and sum(i * a[x] for i, x in enumerate(slots, 1)) == a["rank"]
        and sum(a[x] for x in slots) <= r[3]
        and a["focal"] <= a["high"] <= a["watch"]
        and a["lay"] <= a["poolSize"] <= a["lay"] * 65,
        "unpriced recovery",
    )
    return r, a


def investment(records, main, alt, modes, tables):
    prior = {}
    for seed, n, rows in main + alt:
        for k, m, plans, _ in rows:
            prior[seed, k, m] = bytes(plans["standard"])
    choices = [("standard", p) for p in (*cost.BUDGET, "estimate") if p != "standard"]
    expected = set(product(study.study.CANDIDATES, modes))
    index = dict(records)
    for sample in ("old", "new"):
        stats = review.Summary("cost-" + sample, choices)
        usage = defaultdict(Counter)
        for seed, seats, _ in study.cases(sample):
            ongoing = index.pop(seed)
            require(
                len(ongoing) == len(expected) and {(k, m) for k, m, _ in ongoing} == expected,
                "wrong comparison",
            )
            for k, m, arms in ongoing:
                require(arms.keys() == set(cost.BUDGET) | {"estimate"}, "missing ceiling")
                group = {}
                initial = prior.pop((seed, k, m))
                for p, rec in arms.items():
                    r, price = paid(rec)
                    if p == "standard":
                        require(initial == r and not any(price.values()), "changed decision")
                    if not price["high"]:
                        require(initial == r, "unexplained effect")
                    group[p] = r
                    u = usage[k, m, p, seed // 10000]
                    u.update(price)
                    u.update(
                        cases=1,
                        used=int(bool(price["high"])),
                        gained=(r[0] & ~initial[0]).bit_count(),
                        lost=(initial[0] & ~r[0]).bit_count(),
                        won=int(r[2] > initial[2]),
                        missed=int(r[2] < initial[2]),
                    )
                stats.collect(review.entrant(k), m, seed, seats.index(0), group)
        for (k, m, p, b), a in sorted(usage.items()):
            tables["costs"].append({"sample": sample, "identity": k, "mode": m, "plan": p, "batch": b, **a})
        stats.emit(tables)
    require(not prior and not index and len(records) == 1144, "absent roster")


def sentinel(records, modes, tables):
    expected = set(product(study.study.CANDIDATES, modes))
    sums = defaultdict(Counter)
    for (s, seats, trio), (seed, rows) in zip(sorted(study.base.independent()), records, strict=True):
        require(
            seed == s and len(rows) == len(expected) and {(k, m) for k, m, _ in rows} == expected,
            "wrong encounter",
        )
        review.opening(tables, "giant", s, seats, trio)
        for k, m, encoded in rows:
            sets = gate.decode(encoded)
            require(
                len({(r["released"], r["qualified"]) for r in sets.values()}) == 1, "different starting point"
            )
            for plan, r in sets.items():
                require(
                    r["paid"] == r["source"] + r["otherSource"] == r["arrived"] + r["fizzled"]
                    and r["stage"] + r["arrived"] <= r["qualified"] <= r["released"] <= 1
                    and r["early"] + int(bool(r["ward"])) == r["qualified"]
                    and r["remaining"] + r["stageTurns"] == 9 * r["stage"]
                    and r["departedDown"] <= r["passengersDown"]
                    and r["gotTurn"] & ~r["raised"] == r["healedTooLate"] & ~r["raised"] == 0
                    and (not r["passengersDown"] or plan == "agreed"),
                    "unpaid or duplicated departure",
                )
                a = sums[k, plan, m, s // 10000]
                a.update({x: v.bit_count() if x in gate.MASKS else v for x, v in r.items()})
                a.update(
                    cases=1,
                    medical=int(bool(r["raised"])),
                    unresolved=r["qualified"] - r["arrived"] - r["stage"],
                )
                if plan != "initiative":
                    base = sets["initiative"]
                    a.update(
                        gained=int(r["arrived"] > base["arrived"]), lost=int(r["arrived"] < base["arrived"])
                    )
                else:
                    a.update(gained=0, lost=0)
    metrics = ("qualified", "early", "arrived", "fallen", "raised", "gotTurn", "stage")
    for (k, p, m, b), r in sorted(sums.items()):
        ref = sums["Ref", p, m, b]
        require(
            r["cases"] == ref["cases"] == 286
            and r["arrived"] - sums[k, "initiative", m, b]["arrived"] == r["gained"] - r["lost"],
            "different samples",
        )
        net = {name + "Net": r[name] - ref[name] for name in metrics}
        tables["giant"].append(
            {
                "identity": k,
                "mode": m,
                "plan": p,
                "batch": b,
                **r,
                **net,
                "arrivalPP": rate(net["arrivedNet"], r["cases"]),
            }
        )
    secure_checks.direction(
        tables,
        "timely-giant",
        sums,
        "Ref",
        [
            ("forced", "initiative"),
            ("initiative", "recover"),
            ("recover", "again"),
            ("again", "agreed"),
            ("unwarned", "again"),
        ],
        metrics,
        study.base.HOLD,
    )


def followup(log, costs, tables):
    from .timely_follow import outcome

    sums = defaultdict(Counter)
    required = {
        (s, k, m, p)
        for s, rows in costs
        for k, m, plans in rows
        for p, v in plans.items()
        if v[len(study.FIELDS) + cost.COST.index("high")]
    }
    require([s for s, _ in log] == [s for s, _ in costs], "different openings")
    windows = 0
    for seed, records in log:
        for k, m, p, case, old, new in records:
            require(
                (seed, k, m, p) in required
                and case["hp"][case["target"]] == 0
                and case["hp"][case["actor"]] > 0
                and case["price"] > 0,
                "different patient",
            )
            required.remove((seed, k, m, p))
            windows += 1
            r = sums[k, m, p, seed // 10000]
            a = outcome(old)
            b = outcome(new)
            r.update(
                n=1,
                gain=int(b["active"] > a["active"]),
                loss=int(b["active"] < a["active"]),
                rescued=int(a["unavailable"] and b["active"]),
                reverse=int(b["unavailable"] and a["active"]),
                both=int(a["active"] and b["active"]),
                changed=int(old != new),
            )
            for tag, c in (("prior", a), ("next", b)):
                r.update({tag + "_" + key: v for key, v in c.items()})
    require(not required, "unobserved expense")
    used = {(r["identity"], r["mode"], r["plan"], r["batch"]): r["used"] for r in tables["costs"]}
    for key, r in sorted(sums.items()):
        k, m, p, b = key
        require(
            r["n"] == used[key]
            and r["gain"] - r["loss"] == r["next_active"] - r["prior_active"]
            and all(
                sum(r[tag + "_" + t] for t in ("active", "unavailable", "left", "closed")) == r["n"]
                for tag in ("prior", "next")
            ),
            "patient counted twice",
        )
        tables["patients"].append({"identity": k, "mode": m, "plan": p, "batch": b, **r})
    return windows


def estimates(screen, observations, variant):
    # Without a qualifying sixth-level-ceiling opportunity, the two
    # rules could not yet have diverged. All such rows remain in scope.
    high = review.SIZE + cost.COST.index("high")
    for (s, rows), (t, events), (u, priced) in zip(screen, observations, variant, strict=True):
        require(s == t == u, "changed comparison")
        changes = {(k, m): v for k, m, *v in priced}
        require(len(priced) == len(changes), "two side trials")
        for k, m, plans in rows:
            if not plans["sixth"][high]:
                plans["estimate"] = plans["standard"]
                continue
            data, case, before, after = changes.pop((k, m))
            plans["estimate"] = data
            require(bool(case) == bool(data[high]), "unmatched payment")
            if case:
                require(0 < case["need"] <= 1 + sum(case["witnessed"].values()), "unwitnessed harm")
                events.append([k, m, "estimate", case, before, after])
        require(not changes, "unknown customer")


def interaction(records, main, alt, spending, tables):
    from .timely_joint import MIX

    index = dict(records)
    require(len(index) == len(records) == 1144, "missing joint observations")
    prices = dict(spending)
    changes = [
        ("protect", "protect-estimate"),
        ("protect", "protect-sixth"),
        ("estimate", "protect-estimate"),
        ("sixth", "protect-sixth"),
        ("protect-estimate", "protect-sixth"),
    ]
    for label, reference in (("old", main), ("new", alt)):
        stats = review.Summary("cross-" + label, changes)
        usage = defaultdict(Counter)
        cases = sorted(study.cases(label))
        for (seed, seats, trio), (s, _, original) in zip(cases, reference, strict=True):
            require(seed == s, "mixed opening")
            expected = {(k, m): a for k, m, a in prices.pop(s)}
            seen = {(k, m): batch for k, m, batch in index.pop(s)}
            for k, m, policies, _ in original:
                plain = policies["standard"]
                earlier = policies["protect"]
                invest = expected[k, m]
                cells = {}
                if plain[4]:
                    batch = seen.pop((k, m))
                    require(
                        batch[0][: review.SIZE] == plain
                        and batch[1][: review.SIZE] == earlier
                        and batch[2][: review.SIZE] == invest["estimate"][: review.SIZE]
                        and batch[4] == invest["sixth"],
                        "failed independent cross-check",
                    )
                else:
                    require(plain == earlier, "off-site switch")
                    batch = [plain + [0] * len(cost.COST)] * len(MIX)
                for (method, policy), v in zip(MIX, batch, strict=True):
                    name = (
                        policy
                        if method == "plain"
                        else method
                        if policy == "standard"
                        else "protect-" + method
                    )
                    outcome, expense = paid(v)
                    if not expense["high"]:
                        require(outcome == bytes(policies[policy]), "effect without treatment")
                    cells[name] = outcome
                    u = usage[k, m, s // 10000, name]
                    u.update(expense)
                    u.update(used=int(bool(expense["high"])), cases=1)
                stats.collect(review.entrant(k), m, s, seats.index(0), cells)
            require(not seen, "extra joint observation")
        for (k, m, b, p), r in sorted(usage.items()):
            tables["combined"].append({"sample": label, "identity": k, "mode": m, "batch": b, "plan": p, **r})
        stats.emit(tables)
    require(not index and not prices, "unverified crew")


def preparation(records, hand, main, alt, giant, modes, other_modes, tables):
    from . import timely_prepared as swap

    tables["loadouts"] = swap.evidence(hand)
    reference = {}
    for seed, rows in giant:
        for k, m, v in rows:
            z = gate.decode(v)["again"]
            reference[seed, k, m] = [
                z[f] for f in ("released", "qualified", "paid", "arrived", "source", "otherSource")
            ]
    for seed, n, rows in main + alt:
        for k, m, arms, _ in rows:
            z = dict(zip(study.FIELDS, arms["standard"], strict=True))
            reference[seed, k, m] = [
                z[f] for f in ("active", "slot", "home", "spentScroll", "safe", "dead", "joined", "slots")
            ]
    analyses = (
        ("original", "ownBard"),
        ("original", "peers"),
        ("peers", "allBards"),
        ("original", "allBards"),
        ("original", "suppressOwn"),
    )
    cases = dict(records)
    require(len(cases) == len(records) == 3 * 572, "absent spell trials")
    for label, series, boards in (
        ("giant", list(study.base.independent()), other_modes),
        ("old", study.cases("old"), modes),
        ("new", study.cases("new"), modes),
    ):
        expected = set(product(swap.FOCAL, boards))
        sums = defaultdict(Counter)
        for seed, seats, trio in series:
            rows = cases.pop(seed)
            require(
                len(rows) == len(expected) and {(k, m) for k, m, _ in rows} == expected, "different peers"
            )
            for k, m, txt in rows:
                values = bytes.fromhex(txt)
                w = len(swap.COLUMN)
                require(len(values) == w * len(swap.CHOICES), "truncated condition")
                for j, p in enumerate(swap.CHOICES):
                    row = values[j * w : (j + 1) * w]
                    r = dict(zip(swap.COLUMN, row, strict=True))
                    require(
                        r["paid"] == r["personal"] + r["ally"]
                        and r["eligible"] <= r["trigger"] <= 1
                        and not r["safe"] & r["dead"],
                        "extra slot or retroactive response",
                    )
                    if j == 0:
                        original = row
                        check = (
                            list(row[:6]) if label == "giant" else [row[i] for i in (0, 2, 3, 6, 7, 8, 9, 10)]
                        )
                        require(check == reference[seed, k, m], "changed original strategy")
                    if (
                        p == "ownBard"
                        and k != "Bard"
                        or p == "suppressOwn"
                        and k not in ("Wizard", "Sorcerer")
                        or p == "peers"
                        and "Bard" not in trio
                    ):
                        require(row == original, "changed another build")
                    if label != "giant":
                        require(r["arrived"] == r["paid"] + r["scroll"], "transfer without payment")
                    u = sums[k, p, m, seed // 10000]
                    u.update(r | {"safe": r["safe"].bit_count(), "dead": r["dead"].bit_count()})
                    u.update(cases=1, gained=int(row[3] > original[3]), lost=int(row[3] < original[3]))
        signals = (
            ("arrived", "paid", "eligible")
            if label == "giant"
            else ("arrived", "safe", "dead", "joined", "paid")
        )
        for (k, p, m, b), r in sorted(sums.items()):
            require(r["cases"] == 286, "different openings")
            ref = sums["Ref", p, m, b]
            tables["prepared"].append(
                {
                    "sample": label,
                    "identity": k,
                    "mode": m,
                    "batch": b,
                    "plan": p,
                    **r,
                    **{
                        t + "Net": r[t] - ref[t]
                        for t in ("arrived", "safe", "dead", "joined", "paid", "eligible")
                    },
                }
            )
        secure_checks.direction(
            tables,
            "timely-spell-" + label,
            sums,
            "Ref",
            analyses,
            signals,
            sorted({s // 10000 for s, _, _ in series}),
        )
    require(not cases, "extra batch")
