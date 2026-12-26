"""Same-opening comparisons. Count continuations at the stage where they were observed."""

from collections import Counter, defaultdict

from . import grid_policy
from . import museum_floor as floor
from . import museum_path as path
from . import museum_sill as sill
from . import museum_threshold as gate
from .chain_catalog import require

N = 128
# Two fixed groups of new local action rolls within each opening. Never
# call these independent adventures, nor blend different room rulings.
ARM = (
    "silent",
    "muffled",
    "words",
    "known",
    "chase",
    "combined",
    "cordon",
    "unmatched",
)
COUNTS = (
    "n",
    "lower",
    "entered",
    "word",
    "match",
    "seen",
    "early",
    "set",
    "grab",
    "got",
    "clean",
    "door",
    "blocked",
    "latched",
    "sill",
    "pulled",
    "stillHeld",
)


def ident(q):
    return q["subject"], q["team"], q["seed"]


def contact(p, c, arm):
    # Change one channel at a time. In the visual comparison a fixed
    # pursuit is replayed on both sides of the observer boundary.
    voice = (
        "blocked"
        if arm == "silent"
        else "muffled"
        if arm in ("muffled", "chase")
        else "clear"
    )
    return floor.signal(
        p,
        c,
        voice,
        look=arm in ("chase", "combined", "cordon"),
        known=arm in ("known", "cordon"),
        distinct=arm != "unmatched",
        cordon=arm == "cordon",
    )


def check_actions(b, p, alt):
    budgets = set()
    ready = set()
    for t, op, *items in b["events"]:
        require(t <= b["end"], "post-cut action")
        if op == "move":
            name, origin, end, cost = items
            grid_policy.consistent(
                0 < cost <= 30
                and cost >= 5 * max(abs(u - v) for u, v in zip(origin, end)),
                "invalid guard move",
            )
        elif op == "prepare":
            name, origin, end, cost = items
            require((name, t) not in budgets and cost <= 30, "second preparation")
            budgets.add((name, t))
            ready.add(name)
        elif op == "grapple":
            name, why, slot, origin, end, escaped = items
            require(
                max(abs(u - v) for u, v in zip(origin, end)) <= 1, "grab outside reach"
            )
            if slot == "action":
                require((name, t) not in budgets, "double attack")
                budgets.add((name, t))
            else:
                require((name, t, slot) not in budgets, "duplicate reaction")
                require(why != "ready" or name in ready, "free ready")
                budgets.add((name, t, slot))
        elif op == "pull":
            _, origin, end, pre, post, prior, feet = items
            grid_policy.consistent(
                prior + feet <= 30 and feet == 10 and post == origin and post != end,
                "free drag",
            )
        elif op == "walk-in":
            grid_policy.consistent(
                items[0] == path.debit(alt, b["pause"])[0], "wrong start"
            )
        elif op == "sill-step" and t == b["at"]:
            grid_policy.consistent(
                sum(path.debit(alt, b["pause"])) <= 30, "diagonal reset"
            )
    require(not b["door"] or b["got"] and b["clean"], "walked through lock")


def one(p, n, alt, visit, old):
    results = []

    def add(tag, arm, case=None, response=None, contact=None):
        entry = response is not None
        row = Counter(n=1, entered=int(entry), lower=int(not entry))
        if not entry:
            results.append((tag, arm, row, case["stop"]))
            return
        check_actions(response, p, alt)
        b = response
        details = [s for _, s in contact["facts"]] if contact else []
        row.update(
            dict(
                word=int(
                    "warning" in details
                    or "identified" in details
                    or "hold-exit" in details
                ),
                match=int("identified" in details or "hold-exit" in details),
                seen=int("chase" in details),
                early=int(b["early"]),
                set=int(b["ready"]),
                grab=int(b["gripped"]),
                got=int(b["got"]),
                clean=int(b["clean"]),
                door=int(b["door"]),
                blocked=int(b["stop"] == "route-occupied"),
                latched=int(b["stop"] == "locked-with-egg"),
                sill=int(b["stop"] == "at-open-window"),
                pulled=int(b["stop"] == "pulled-from-sill"),
                stillHeld=int(b["stop"] == "at-open-window" and b["hold"]),
            )
        )
        results.append((tag, arm, row, b["stop"]))

    def door(name, c, arms=ARM, rush=True):
        for arm in arms:
            if c["stop"]:
                add(name, arm, c)
                continue
            r = contact(p, c, arm)
            b = gate.cross(p, n, c, r, alt=alt, rush=rush)
            add(name, arm, c, b, r)

    if visit == "pair":
        original = floor.legacy(p, old)
        door(
            "prior-clock",
            original,
            ("silent", "muffled", "words", "known", "unmatched"),
        )
        door(
            "prior-pause", original, ("silent", "muffled", "words", "unmatched"), False
        )
        for policy in ("hold", "pull", "pause", "caution", "assist"):
            add("window", policy, response=sill.direct(p, n, alt, policy))
    current = floor.cabinet(p, n, "middle", alt=alt)
    name = "reassigned" if visit == "relay" else "original"
    door(name, current)
    door(
        name + "-pause",
        current,
        ("silent", "muffled", "chase", "words", "combined", "cordon"),
        False,
    )
    if visit == "pair":
        for location in ("side", "corner"):
            door(
                location,
                floor.cabinet(p, n, location, alt=alt),
                ("muffled", "combined"),
            )
        door(
            "same-turn",
            floor.cabinet(p, n, "middle", "same", alt=alt),
            ("muffled", "combined"),
        )
        door(
            "no-pursuit",
            floor.cabinet(p, n, "middle", alt=alt, pursue=False),
            ("muffled", "words", "known"),
        )
    return results


def batch(v, old, cards):
    q = v["q"]
    p = floor.party(v, cards)
    key = ident(q)
    stats = defaultdict(Counter)
    stop = defaultdict(Counter)
    for n in range(N):
        both = []
        for mode in grid_policy.MODES:
            points = one(p, n, mode == "alternating", q["visit"], old)
            both.append(points)
            for tag, arm, row, cut in points:
                k = mode, tag, arm, n // (N // 2)
                stats[k].update(row)
                stop[k][cut] += 1
        for a, b in zip(*both, strict=True):
            require(a[:2] == b[:2], "different player choices")
            if a[0] != "window":
                require(a[2] == b[2] and a[3] == b[3], "check change in position")
            if a[2]["sill"] != b[2]["sill"]:
                stats["square", *a[:2], n // (N // 2)][
                    "squareOnly" if a[2]["sill"] else "alternateOnly"
                ] += 1
    return [
        dict(
            subject=key[0],
            team=key[1],
            seed=key[2],
            glass=int(not p.kit),
            mode=k[0],
            scene=k[1],
            rule=k[2],
            repeat=k[3],
            **{f: g[f] for f in (*COUNTS, "squareOnly", "alternateOnly")},
            stops=" ".join(t + "=" + str(r) for t, r in sorted(stop[k].items())),
        )
        for k, g in sorted(stats.items())
    ]


def summary(rows):
    groups = defaultdict(Counter)
    batches = {k: {} for k in grid_policy.MODES}
    for r in rows:
        entry = (r["subject"], r["team"], r["seed"], r["scene"], r["rule"], r["repeat"])
        m = r["mode"]
        require(entry not in batches[m], "duplicate opening")
        batches[m][entry] = r
        tags = [
            "all",
            "glass" if r["glass"] else "kit",
            "A" if r["seed"] < 30000000 else "B",
            r["subject"],
        ]
        for part in tags:
            g = groups[r["scene"], r["rule"], part, m]
            g.update({k: r[k] for k in (*COUNTS, "squareOnly", "alternateOnly")})

    def check(m, k, r):
        require(
            r["n"] == N // 2
            and r["entered"] + r["lower"] == r["n"]
            and r["door"] <= r["clean"] <= r["got"] <= r["entered"],
            "invalid counts",
        )
        if r["scene"] == "window":
            paused = r["rule"] in ("pause", "caution", "assist")
            alt = m == "alternating"
            # Independent accounting and shortest path through the two tasks.
            base = path.SOUTH[int(paused) :]
            chain = (*base, path.SILL)
            diags = sum(x[0] != y[0] and x[1] != y[1] for x, y in zip(chain, chain[1:]))
            debit = 5 * (len(chain) - 1 + diags // 2 * int(alt))
            grid_policy.consistent(
                debit == sum(path.debit(alt, paused)) == path.shortest(base[0], alt)[0],
                "shorter or mischarged",
            )

    ruling = grid_policy.choose(batches, check)
    require(
        ruling == {"primary": "square", "quarantined": {}}, "reopen this whole batch"
    )
    return [
        dict(scene=k[0], rule=k[1], part=k[2], mode=k[3], **g)
        for k, g in sorted(groups.items())
    ], ruling
