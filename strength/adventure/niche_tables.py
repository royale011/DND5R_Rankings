"""Only complete paired departures enter the comparison. A fourth d4 face is not a new day."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import niche_play as sim
from . import turn_population_report as old
from . import turn_tables as turns
from .chain_catalog import require

PRIMARY = ("listen-regular", "embers-regular")
DETAIL = tuple("-".join(z) for z in sim.LABELS)
METRICS = (
    "close",
    "offered",
    "heard",
    "vocal",
    "detected",
    "seen",
    "seenCount",
    "sawAmbush",
    "withdraw",
    "contact",
    "hidden",
    "forced",
    "waited",
    "damage",
    "lossOnWayBack",
    "fullReturn",
    "early",
    "headWait",
    "slowBelow",
    "loudBelow",
    "noticedBelow",
    "canReach",
    "upper",
    "late",
    "alreadyWarned",
)
LABELS = (
    "cargo",
    "hostage",
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "openHostage",
    "openCargo",
    "score",
)
ARMS = ("first", "more", *PRIMARY, *("more/" + k for k in PRIMARY))
COMPARISONS = (
    ("listen-first", "first"),
    ("listen-first", "listen-regular"),
    ("listen-first", "embers-regular"),
    ("more/listen-first", "listen-first"),
    ("more/listen-first", "more"),
    ("more", "first"),
    ("listen-regular", "first"),
    ("embers-regular", "first"),
    ("embers-regular", "listen-regular"),
    *(("more/" + k, "more") for k in PRIMARY),
    *(("more/" + k, k) for k in PRIMARY),
)
LEAD = ("first", "listen-regular", "embers-regular", "embers-press")
POSTS = tuple(name + k for name in ("", "lead/") for k in ("first", *PRIMARY))
ALSO = (
    ("lead/listen-first", "lead/first"),
    ("lead/listen-first", "lead/embers-regular"),
    ("lead/listen-first", "listen-first"),
    ("wolf/listen-first", "listen-first"),
    ("wolf/lead/listen-first", "lead/listen-first"),
    ("wolf/lead/listen-first", "wolf/listen-first"),
    *(("wolf/" + k, k) for k in POSTS),
    ("wolf/lead/embers-regular", "wolf/embers-regular"),
    ("wolf/lead/first", "wolf/first"),
    ("wolf/lead/listen-regular", "wolf/listen-regular"),
    ("wolf/embers-regular", "wolf/first"),
    ("wolf/lead/embers-regular", "wolf/lead/first"),
    *(("lead/" + p, p) for p in LEAD),
    ("lead/embers-regular", "lead/first"),
    ("lead/embers-regular", "lead/listen-regular"),
    ("lead/embers-regular", "lead/embers-press"),
    ("warm-regular", "embers-regular"),
    ("show-regular", "first"),
    ("silent-regular", "listen-regular"),
    ("direct-condition", "first"),
    ("embers-careful", "embers-regular"),
    ("embers-regular", "embers-press"),
    ("listen-regular", "listen-press"),
    ("blind-regular", "first"),
    ("embers-regular", "blind-regular"),
)


def stage(info):
    if info["detected"]:
        return "found"
    if info["seen"]:
        return "sighted"
    if info["heard"]:
        return "sound"
    return "none"


def panel(rows, small, entry, rotated, investigations):
    original = sim.prior.selected()
    refs = {x["receipt"]: x for x in old.rows("receipts") if x["mode"] == "more"}
    tag = {s: p for p in ("A", "B") for s in turns.town_tables.seeds[p]}
    sample = sim.panel()
    target = DETAIL if small else PRIMARY
    scope = "conditions" if small else "whole"
    applicable = ARMS + tuple(k for k in DETAIL if k not in PRIMARY) if small else ARMS
    if small:
        applicable += tuple("lead/" + p for p in LEAD) + tuple(
            "wolf/" + p for p in POSTS
        )
    variants = ("", "more/", "lead/", "wolf/", "wolf/lead/") if small else ("", "more/")
    applicable += tuple(p + "listen-first" for p in variants)
    comparisons = COMPARISONS + (ALSO if small else ())
    changed = defaultdict(dict)
    for row in rows:
        k = row["leaf"]
        require(k in original, "foreign departure")
        if small and int(original[k]["seed"]) not in sample:
            continue
        if not small and row["choice"] not in target:
            continue
        if row["stage"] == "extra" and row["choice"] not in PRIMARY:
            continue
        label = ("more/" if row["stage"] == "extra" else "") + row["choice"]
        require(label not in changed[k], "duplicate policy")
        changed[k][label] = row
    pairs = defaultdict(Counter)
    docs = defaultdict(dict)
    reason = defaultdict(Counter)
    extra = defaultdict(Counter)
    for k, t in original.items():
        a = refs[k]
        seed = int(t["seed"])
        lv = int(t["level"])
        g = t["grid"]
        seat = t["side"]
        f = int(t["face"])
        if small and seed not in sample:
            continue
        key = lv, g, seed, seat
        require(f not in docs[key], "duplicate branch")
        docs[key][f] = t
        w = turns.dose(f)
        first = old.values(t) | {
            "contact": int(k in entry),
            "fullReturn": int(t["life"] == "VVVV"),
        }
        more = old.values(a) | {
            "contact": int(a["breach"]) if int(a["tries"]) else int(k in entry),
            "fullReturn": int(a["life"] == "VVVV"),
        }
        q = changed.pop(k, {})
        require(
            {i for i in q if not i.startswith(("more/", "lead/", "wolf/"))}
            == (set(target) if entry.get(k) else set()),
            "partial scenario",
        )
        require(
            {i for i in q if i.startswith("more/")}
            == ({"more/" + z for z in PRIMARY} if int(a["breach"]) else set()),
            "new contact omitted",
        )
        if small:
            require(
                {i for i in q if i.startswith("lead/")}
                == ({"lead/" + p for p in LEAD} if k in rotated else set()),
                "missing scout",
            )
        plans = {"first": first, "more": more}
        for i in target:
            plans[i] = q.get(i, first)
        for i in PRIMARY:
            plans["more/" + i] = q.get(
                "more/" + i, more if int(a["tries"]) else plans[i]
            )
        if small:
            for label in LEAD:
                plans["lead/" + label] = q.get("lead/" + label, plans[label])
            for label in POSTS:
                # If the first member is already the best eligible scout,
                # changing that assignment does not create a new patrol.
                stem = "lead/" if label.startswith("lead/") else ""
                alternate = (
                    label.removeprefix(stem) if stem and k not in rotated else label
                )
                branch = "wolf/" + alternate
                require(
                    (branch in q)
                    == (
                        k
                        in investigations[
                            "roles" if alternate.startswith("lead/") else "sample"
                        ]
                    ),
                    "missing investigation",
                )
                plans["wolf/" + label] = q.get(branch, plans[label])
        for prefix in variants:
            listen = plans[prefix + "listen-regular"]
            peek = plans[prefix + "embers-regular"]
            if int(listen.get("offered", 0)):
                require(
                    all(
                        listen[k] == peek[k]
                        for k in ("clock", "fit", "healer", "heard", "head")
                    ),
                    "look influenced earlier choice",
                )
                risk = int(listen["fit"]) < 3 or not int(listen["healer"])
                choice = peek if risk and not int(listen["heard"]) else listen
                require(not int(choice["forced"]), "ignored earlier withdrawal")
            else:
                require(
                    listen is peek
                    or (
                        listen["life"] == peek["life"]
                        and all(listen[t] == peek[t] for t in old.OUT)
                    ),
                    "unseen intervention",
                )
                choice = listen
            plans[prefix + "listen-first"] = choice
        for i in applicable:
            item = plans[i]
            v = pairs[lv, g, seed, seat, i]
            v["n"] += w
            for field in (*METRICS, *old.OUT):
                v[field] += w * F(item.get(field, 0))
            require(
                F(item["score"]) == 75 * F(item["cargo"]) + 25 * F(item["hostage"]),
                "hidden scoring term",
            )
        for name, item in q.items():
            if name.startswith("more/"):
                continue
            for p in ("all", tag[seed]):
                # These subsets are descriptive. No outcome label is read by the player.
                for status in (
                    "all",
                    stage({z: int(item[z]) for z in ("detected", "seen", "heard")}),
                ):
                    v = reason[lv, g, p, seat, name, status]
                    v["n"] += w
                    for field in METRICS:
                        v[field] += w * F(item[field])
                    for field in LABELS:
                        v["change_" + field] += w * (F(item[field]) - first[field])
                    v["signedLater"] += w * int(
                        bool(item["signed"])
                        and int(item["signed"]) > int(item["clock"] or 0)
                    )
        if not small and int(a["tries"]):
            for name in ("more", "more/listen-first", *("more/" + i for i in PRIMARY)):
                out = plans[name]
                v = extra[lv, g, seat, name]
                v["n"] += w
                v["reached"] += w * int(a["breach"])
                for field in METRICS:
                    v[field] += w * F(out.get(field, 0))
                for field in LABELS:
                    v["change_" + field] += w * (F(out[field]) - first[field])
    require(not changed, "foreign decision")
    for d in docs.values():
        turns.branch_tables.domains(d)
    n = 128 if small else 512
    require(
        len(docs) == n * 8
        and len(sample) == 128
        and len(pairs) == n * 8 * len(applicable),
        "bad enrollment",
    )
    groups = defaultdict(Counter)
    details = []
    for (lv, g, seed, seat, i), v in sorted(pairs.items()):
        require(
            v["n"] == 1 and v["safe"] + v["dead"] + v["unknown"] == 4,
            "unresolved opening",
        )
        for p in ("all", tag[seed]):
            groups[lv, g, p, seat, i].update(v)
        details.append(
            dict(
                scope=scope,
                level=lv,
                grid=g,
                seed=seed,
                part=tag[seed],
                side=seat,
                plan=i,
                **v,
            )
        )
    summary = []
    control = {
        (int(t["level"]), t["grid"], t["part"], t["side"], t["mode"]): t
        for t in old.rows("totals")
        if t["mode"] in ("first", "more")
    }
    for (lv, g, p, side, i), v in sorted(groups.items()):
        require(v["n"] == (n if p == "all" else n // 2), "wrong block")
        if not small and i in ("first", "more"):
            require(
                all(v[k] == F(control[lv, g, p, side, i][k]) for k in old.OUT),
                "baseline did not reproduce",
            )
        summary.append(
            dict(
                scope=scope,
                level=lv,
                grid=g,
                part=p,
                side=side,
                plan=i,
                average=v["score"] / v["n"],
                **v,
            )
        )
    shifts = []
    for (lv, g, p, seat, i), x in sorted(groups.items()):
        if seat != "full":
            continue
        for chosen, base in comparisons:
            if i != chosen:
                continue
            m = x["n"]
            y = groups[lv, g, p, "ref", chosen]
            a = groups[lv, g, p, "full", base]
            b = groups[lv, g, p, "ref", base]
            full = (x["score"] - a["score"]) / m
            ref = (y["score"] - b["score"]) / m
            net = (x["score"] - y["score"]) / m
            prior = (a["score"] - b["score"]) / m
            require(net - prior == full - ref, "wrong subtraction")

            def difference(s, lv=lv, g=g, chosen=chosen, base=base):
                return sum(
                    (1 if team == "full" else -1)
                    * (
                        pairs[lv, g, s, team, chosen]["score"]
                        - pairs[lv, g, s, team, base]["score"]
                    )
                    for team in old.SEATS
                )

            deltas = [
                difference(s)
                for s, part in tag.items()
                if (not small or s in sample) and p in ("all", part)
            ]
            amount = sum(deltas)
            require(len(deltas) == m and amount == m * (net - prior), "lost opening")
            shifts.append(
                dict(
                    scope=scope,
                    level=lv,
                    grid=g,
                    part=p,
                    plan=chosen,
                    base=base,
                    n=m,
                    full=full,
                    ref=ref,
                    net=net,
                    prior=prior,
                    change=full - ref,
                    changed=sum(bool(z) for z in deltas),
                    low=(amount - max(deltas)) / (m - 1),
                    high=(amount - min(deltas)) / (m - 1),
                    direction=turns.classify((full, full), (ref, ref)),
                    **{k + "Full": x[k] - a[k] for k in LABELS},
                    **{k + "Ref": y[k] - b[k] for k in LABELS},
                )
            )
    cases = [
        dict(
            scope=scope,
            level=lv,
            grid=g,
            part=p,
            side=seat,
            plan=plan,
            state=status,
            **c,
        )
        for (lv, g, p, seat, plan, status), c in sorted(reason.items())
    ]
    trials = [
        dict(level=lv, grid=g, side=seat, plan=name, **v)
        for (lv, g, seat, name), v in sorted(extra.items())
    ]
    return summary, shifts, cases, trials, details


def reduce(rows, entry, rotated, investigations):
    a, b, c, e, t = panel(rows, False, entry, rotated, investigations)
    sa, sb, sc, _, st = panel(rows, True, entry, rotated, investigations)
    history = old.rows("history")
    for i, j in COMPARISONS:
        stats = Counter(
            x["direction"]
            for x in b
            if x["plan"] == i and x["base"] == j and x["part"] != "all"
        )
        history.append(
            dict(
                scope=f"H8-{i}-{j}",
                n=sum(stats.values()),
                **turns.counts(stats, turns.LABELS),
            )
        )
    for i, j in ALSO:
        stats = Counter(
            x["direction"]
            for x in sb
            if x["plan"] == i and x["base"] == j and x["part"] != "all"
        )
        history.append(
            dict(
                scope=f"H8-sample-{i}-{j}",
                n=sum(stats.values()),
                **turns.counts(stats, turns.LABELS),
            )
        )
    return {
        "totals": a + sa,
        "net": b + sb,
        "contacts": c + sc,
        "attempts": e,
        "starts": t + st,
        "history": history,
    }
