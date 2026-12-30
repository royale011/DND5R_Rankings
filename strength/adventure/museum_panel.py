"""Nested comparisons. A repeated approach is not a new independent opening."""

from collections import Counter

from . import grid_policy
from . import museum_flight as fight
from . import museum_lane as lane
from . import museum_outfit as gear
from .chain_catalog import require

RUNS = 128
GROUPS = ("Ref", "Fighter", "Artificer", "Rogue")
FIRST = ("appear", "care", "fly", "sprint", "avoid")
CONDITIONS = (
    "class",
    "cash",
    "owned",
    "three-tries",
    "ten-tries",
    "skill",
    "short",
    "no-catch",
    "flex",
    "flex-cash",
)
CELLS = (
    "opening",
    "rig",
    "inTime",
    "got",
    "vent",
    "otherSide",
    "turn",
    "attic",
    "out",
    "street",
    "drop",
    "blocked",
    "ready13",
    "shot12",
)


def plans(q):
    names = fight.HUMAN + (fight.BIRD if q["team"] == "learned" else ())
    for method in names:
        for stock in CONDITIONS if method in FIRST else ("class", "cash"):
            for mode in grid_policy.MODES:
                yield method, stock, mode


def inspect(v, bird, alt, kind):
    odd = False
    course = fight.path(bird, *fight.grid.course_for(kind))
    i = 0
    weapons = set()
    for t, op, *r in v["events"]:
        require(
            (
                7506 <= t <= v["at"]
                or (
                    t == 7500
                    and (
                        (
                            op == "warned-post"
                            and kind in ("alarmed", "warned", "two-sentries")
                        )
                        or (op == "second-post" and kind == "two-sentries")
                        or (
                            op == "return-in-passage"
                            and kind in ("fly", "late", "ready", "warned", "halt")
                        )
                    )
                )
            ),
            "out of order",
        )
        if op == "spear":
            g, origin, aim, trigger, distance, faces, hit = r
            require(
                g not in weapons
                and bird
                and len(faces) == 1 + int(distance > 20)
                and hit == (min(faces) + 3 >= 11),
                "fictitious attack",
            )
            grid_policy.consistent(
                distance == lane.span(origin, aim, alt) and distance <= 60, "range"
            )
            weapons.add(g)
        if op != "move" or type(r[0]) is not int:
            continue
        begin, last, available, used, point = r
        require(
            begin == i and last >= begin and available <= (120 if bird else 60),
            "bad turn",
        )
        cost = 0
        odd = False
        for j in range(begin, last):
            a = lane.INSIDE if j == 0 else course[j - 1].to
            b = course[j]
            diag = sum(x != y for x, y in zip(a, b.to, strict=True)) >= 2
            if b.part != "drop":
                cost += 5 * (2 if alt and diag and odd else 1) * b.factor
            odd = odd != diag
        grid_policy.consistent(
            cost == used <= available
            and tuple(point) == (course[last - 1].to if last else lane.INSIDE),
            "route debit",
        )
        i = last
    if v["stop"] == "street":
        require(
            i == len(course)
            and v["location"] == lane.GARDEN
            and {"take", "emerge", "V15", "skylight", "edge"} <= set(v["reached"]),
            "skipped rooms",
        )
    if v["stop"].startswith("dropped-"):
        require(weapons and v["events"][-1][1] == "drop", "missing cause")


def sample(job):
    q, crew = job
    out = []
    settings = list(plans(q))
    buckets = {
        (method, stock, mode, part): Counter()
        for method, stock, mode in settings
        for part in (0, 1)
    }
    stops = {k: Counter() for k in buckets}
    for j in range(RUNS):
        travel = {}
        room = {}
        for method, stock, mode in settings:
            bird = method in fight.BIRD
            alt = mode == "alternating"
            flexible = stock.startswith("flex")
            how = q | dict(rotate=True) if flexible else q
            if (method, mode, flexible) not in travel:
                v = fight.contest(how, j, crew, method, alt)
                inspect(v, bird, alt, method)
                travel[method, mode, flexible] = v
            v = travel[method, mode, flexible]
            if (bird, stock) not in room:
                env = (
                    stock
                    if stock not in ("three-tries", "ten-tries", "skill")
                    else "class"
                )
                env = {"flex": "class", "flex-cash": "cash"}.get(env, env)
                room[bird, stock] = gear.prepare(
                    how,
                    j,
                    crew,
                    env,
                    bird,
                    {"three-tries": 3, "ten-tries": 10}.get(stock),
                    stock == "skill",
                )
            x = room[bird, stock]
            ripe = x["status"] == "open"
            # A preregistered start, not the hidden outcome of the other
            # member's work. Count only a prepared hatch as an available exit.
            require(x["at"] <= 7506, "overlapping roof work")
            landed = ripe and v["stop"] == "street"
            seen = set(v["reached"])
            k = method, stock, mode, j // (RUNS // 2)
            g = buckets[k]
            g.update(
                dict(
                    opening=1,
                    rig=int(ripe),
                    inTime=int(ripe and x["at"] <= 7506),
                    got=int("take" in seen),
                    vent=int("duct" in seen),
                    otherSide=int("emerge" in seen),
                    turn=int("V14" in seen),
                    attic=int("attic" in seen),
                    out=int("outside" in seen and ripe),
                    street=int(landed),
                    drop=int(v["stop"].startswith("dropped-")),
                    blocked=int("outside" in seen and not ripe),
                    ready13=int(any(s[1] == "watch-stand" for s in v["events"])),
                    shot12=int(
                        any(s[1] == "spear" and s[2] == "aisle" for s in v["events"])
                    ),
                )
            )
            stops[k][
                "skylight-pending" if not ripe and "outside" in seen else v["stop"]
            ] += 1
    for (method, stock, mode, part), counts in buckets.items():
        why = stops[method, stock, mode, part]
        out.append(
            dict(
                subject=q["subject"],
                team=q["team"],
                seed=q["seed"],
                part=part,
                method=method,
                stock=stock,
                mode=mode,
                **counts,
                stops=" ".join(a + "=" + str(b) for a, b in sorted(why.items())),
            )
        )
    return out


def tables(raw):
    pairs = {m: {} for m in grid_policy.MODES}
    groups = {}
    for row in raw:
        k = tuple(
            row[s] for s in ("subject", "team", "seed", "part", "method", "stock")
        )
        mode = row["mode"]
        require(k not in pairs[mode], "duplicate unit")
        pairs[mode][k] = row
        for segment in ("all", "A" if row["seed"] < 30000000 else "B"):
            g = groups.setdefault(
                (
                    row["team"],
                    row["method"],
                    row["stock"],
                    mode,
                    segment,
                    row["subject"],
                ),
                Counter(),
            )
            g.update({k: row[k] for k in CELLS})

    def check(m, key, row):
        require(
            row["opening"] == RUNS // 2
            and row["street"] <= row["rig"]
            and row["out"] == row["street"]
            and row["got"]
            >= row["vent"]
            >= row["otherSide"]
            >= row["attic"]
            >= row["out"],
            "unearned outcome",
        )
        if m == "square":
            v = pairs["alternating"][key]
            require(
                [v[x] for x in ("rig", "got", "ready13")]
                == [row[x] for x in ("rig", "got", "ready13")],
                "changed earlier stage",
            )

    ruling = grid_policy.choose(pairs, check)
    results = []
    for (team, method, stock, mode, segment, name), g in sorted(groups.items()):
        b = groups[team, method, stock, mode, segment, "Ref"]
        require(
            g["opening"] == b["opening"] == (8 if segment == "all" else 4) * RUNS,
            "lost control",
        )
        results.append(
            dict(
                team=team,
                method=method,
                stock=stock,
                mode=mode,
                batch=segment,
                seat=name,
                **g,
                paired=g["street"] - b["street"],
            )
        )
    return results, ruling
