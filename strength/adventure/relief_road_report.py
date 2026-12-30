"""Departure before the station. Keep four travelers and the three patrol members distinct."""

import itertools
from collections import Counter, defaultdict

from . import grid_policy as grid
from . import relief_patrol as next_turn
from . import relief_road as sim
from . import relief_trials as rest
from . import secure_checks, timely_trials
from .chain_catalog import require
from .fort_map import cells, ray
from .validation import digest
from .watch_trail import TRACK

RULES = (*sim.PLANS, "call", "rally")
COMPARE = (
    ("stay", "standard"),
    ("standard", "first"),
    ("last", "standard"),
    ("reserve", "standard"),
    ("stay", "last"),
    ("together", "call"),
    ("together", "rally"),
    ("rally", "call"),
    ("standard", "call"),
)
METRICS = ("safe", "dead", "open", "allSafe", "personal", "others", "militia", "militiaDead", "joined")


def distance(mode, a, b):
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return 5 * (max(dx, dy) + (min(dx, dy) // 2 if mode == "alternating" else 0))


def check(mode, key, offer):
    if offer is None:
        return
    turn, actor, hp, slots, move, phase, (points, fare, last), _window, position, targets, passengers = offer
    require(
        0 <= actor < 4
        and len(targets) in (4, 7)
        and actor in passengers
        and hp[actor] > 0
        and turn >= 1
        and len(slots) == 9
        and len(hp) == 4
        and set(passengers) <= set(range(4))
        and len(set(passengers)) == len(passengers),
        "missing group",
    )
    origin = tuple(position)
    grid.consistent(origin == tuple(targets[actor]) and origin in TRACK, "wrong arrival")
    spent = 0
    for a, b in itertools.pairwise(points):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        grid.consistent(max(dx, dy) == 1 and tuple(a) in TRACK and tuple(b) in TRACK, "wall or skipped cell")
        spent += 5
        if dx and dy:
            grid.consistent({(a[0], b[1]), (b[0], a[1])} <= TRACK, "rock corner")
            if mode == "alternating":
                spent += phase * 5
                phase ^= 1
    grid.consistent(phase == last and spent == fare <= move, "unpaid assembly")
    for i, t in enumerate(targets):
        grid.consistent(
            any(
                distance(mode, origin, c) <= 10 and ray(origin, c, TRACK) is not None
                for c in cells(tuple(t), 2 if i == 6 else 1)
            ),
            "missing sight or reach",
        )


def validate(row, offer, follow, policy):
    fields = (*sim.FIELDS, *next_turn.EXTRA) if policy in ("call", "rally") else sim.FIELDS
    z = dict(zip(fields, row, strict=True))
    require(
        z["roadTrip"] == int(bool(offer))
        and z["slot"] + z["spentScroll"] == z["home"] <= 1
        and z["roadTrip"] + z["dispatch"] <= 1
        and z["joined"] <= z["dispatch"]
        and not (z["joined"] and z["home"])
        and z["intercepted"] <= z["walk"] <= z["seen"]
        and z["dying"] <= z["carried"] <= 4
        and z["safe"] | z["dead"] <= 15
        and not z["safe"] & z["dead"],
        "unearned arrival",
    )
    if offer:
        require(
            z["roadTrip"] == z["home"]
            and z["carried"] == len(offer[-1])
            and z["when"] == offer[0]
            and z["actor"] == offer[1] + 1
            and z["safe"] | z["dead"] == 15
            and not z["safe"] & ~sum(1 << j for j in offer[-1]),
            "unpaid travel",
        )
        if z["slot"]:
            require(offer[3][6] > 0, "no level seven slot")
        if policy == "reserve":
            require(not z["spentScroll"], "reserved scroll used early")
        if policy in ("together", "call", "rally"):
            require(z["militia"] == z["agreedInRange"] == 7 and len(offer[-2]) == 7, "missing patrol")
        else:
            require(follow and not z["militia"], "abandoned patrol unobserved")
    if policy in ("call", "rally"):
        require(
            z["dash"] + z["disengage"] <= z["moves"]
            and (not z["moves"] or z["signal"])
            and (not offer or not z["signal"] or z["when"] >= z["signal"]),
            "free assistance",
        )
    if follow:
        t = dict(zip(next_turn.FIELDS, follow, strict=True))
        require(
            t["end"] in ("cleared", "fallen", "window")
            and (t["end"] == "cleared" or not t["safe"])
            and not z["militiaDead"] & ~t["dead"]
            and 0 <= t["rounds"] <= 60 - z["when"],
            "unearned patrol safety",
        )
        z.update(
            militia=t["safe"],
            militiaDead=t["dead"],
            patrolClear=int(t["end"] == "cleared"),
            patrolWindow=int(t["end"] == "window"),
            laterHits=t["attacks"],
        )
    require(z["militia"] | z["militiaDead"] <= 7 and not z["militia"] & z["militiaDead"], "invalid militia")
    return Counter(z)


def add(d, z, h, old):
    s = z["safe"]
    k = z["dead"]
    a = old["safe"]
    b = old["dead"]
    p = z["militia"].bit_count()
    q = z["militiaDead"].bit_count()
    d.update(
        n=1,
        safe=s.bit_count(),
        dead=k.bit_count(),
        open=4 - s.bit_count() - k.bit_count(),
        personal=s >> h & 1,
        others=s.bit_count() - (s >> h & 1),
        allSafe=int(s == 15),
        militia=p,
        militiaDead=q,
        militiaOpen=3 - p - q,
        won=int(z["joined"] and not old["joined"]),
        lost=int(old["joined"] and not z["joined"]),
        improved=(s & ~a).bit_count(),
        worse=(a & ~s).bit_count(),
        wasDead=(s & b).bit_count(),
        wasOpen=(s & ~(a | b)).bit_count(),
        droppedPatrol=(old["militia"] & ~z["militia"]).bit_count(),
        newPatrol=(z["militia"] & ~old["militia"]).bit_count(),
        abandonedToDead=(old["militia"] & z["militiaDead"]).bit_count(),
        atOnce=int(bool(z["agreedInRange"])),
        costScroll=z["spentScroll"] * z["roadTrip"],
        costSlot=z["slot"] * z["roadTrip"],
        called=int(bool(z["signal"])),
        carrierSelf=int(z["actor"] == h + 1),
        spots=int(z["seen"] > 0),
        empty=int(z["seen"] and not z["roadTrip"]),
        least=int(z["screened"] == 1),
        travelDeath=z["roadTrip"] * (z["carried"] - s.bit_count()),
    )
    for col in (
        "joined",
        "slots",
        "home",
        "spentScroll",
        "slot",
        "dispatch",
        "stayed",
        "walk",
        "intercepted",
        "roadTrip",
        "carried",
        "saves",
        "dying",
        "moves",
        "feet",
        "dash",
        "disengage",
        "patrolClear",
        "patrolWindow",
        "laterHits",
        "allDown",
        "cost",
    ):
        d[col] += z[col]


def report(tables, raw, tails, prior, group):
    groups = defaultdict(Counter)
    checks = {m: {} for m in grid.MODES}
    for (seed, h, records), (s, after), (other, hero, ref), (batch, control) in zip(
        raw, tails, prior, group, strict=True
    ):
        regroup = {(k, m): x for k, m, x in control}
        require(len(regroup) == len(control) and seed == batch, "reused signal")
        require(seed == s == other and h == hero and len(records) == 30, "wrong sample")
        b = seed // 10000
        for (name, m, rows, proofs), (role, unit, follow, call, claim), (who, measure, _, previous) in zip(
            records, after, ref, strict=True
        ):
            require(
                name == role == who
                and m == unit == measure
                and len(rows) == len(sim.PLANS)
                and set(follow) == set(proofs) & set(next_turn.CONTINUE),
                "missing route",
            )
            standard = dict(zip(rest.FIELDS, previous[0], strict=True))
            reference = dict(zip(sim.FIELDS, rows[0], strict=True))
            require(
                all(
                    reference[k] == standard[k]
                    for k in ("safe", "dead", "joined", "slots", "home", "slot", "spentScroll")
                )
                and reference["dispatch"] == standard["active"],
                "road changed before the choice",
            )
            rallied = regroup.pop((name, m)) if call[len(sim.FIELDS)] else call
            proofs = {**proofs, "call": claim, "rally": None if call[len(sim.FIELDS)] else claim}
            require(rallied[len(sim.FIELDS)] == call[len(sim.FIELDS)], "different rally")
            for method, r in zip(RULES, [*rows, call, rallied], strict=True):
                offer = proofs.get(method)
                z = validate(r, offer, follow.get(method), method)
                checks[m][seed, name, method] = offer
                add(groups[name, method, m, b], z, h, reference)
                if name != "Ref" and "/" not in name:
                    add(groups["13", method, m, b], z, h, reference)
                if offer or z["signal"] or z["intercepted"]:
                    tables["returns"].append(
                        {
                            "seed": seed,
                            "identity": name,
                            "mode": m,
                            "rule": method,
                            "hero": hero,
                            "signal": z["signal"],
                            "intercepted": z["intercepted"],
                            "round": z["when"],
                            "reader": z["actor"] - 1,
                            "cost": z["cost"],
                            "slots": z["slots"],
                            "scroll": z["spentScroll"],
                            "travellers": z["carried"],
                            "saves": z["saves"],
                            "agreedInRange": z["agreedInRange"],
                            "safe": z["safe"],
                            "dead": z["dead"],
                            "patrol": z["militia"],
                            "patrolDead": z["militiaDead"],
                            "patrolEnd": follow[method][5] if method in follow else "",
                            "alliance": z["joined"],
                            "noTripSafe": reference["safe"],
                            "noTripMilitia": reference["militia"],
                            "noTripJoined": reference["joined"],
                        }
                    )
        require(not regroup, "unreviewed signal")
    for sample, batches in (("old", timely_trials.prior.FRESH), ("new", timely_trials.FRESH)):
        section = {k: v for k, v in groups.items() if k[-1] in batches and k[0] != "13"}
        secure_checks.direction(tables, "relief-road-" + sample, section, "Ref", COMPARE, METRICS, batches)
        for name, rule, m, b in sorted(groups):
            if b != batches[0]:
                continue
            z = groups[name, rule, m, b] + groups[name, rule, m, batches[1]]
            ref = groups["Ref", rule, m, b] + groups["Ref", rule, m, batches[1]]
            # Counter addition discards zeros. Emit every known field.
            count = 13 if name == "13" else 1
            require(
                z["n"] == count * 572
                and z["safe"] + z["dead"] + z["open"] == z["n"] * 4
                and z["militia"] + z["militiaDead"] + z["militiaOpen"] == z["n"] * 3
                and z["improved"] == z["wasOpen"] + z["wasDead"],
                "exposure mismatch",
            )
            keys = groups[name, rule, m, b]
            net = {k + "Net": z[k] - ref[k] * count for k in METRICS}
            tables["road"].append(
                {
                    "sample": sample,
                    "identity": name,
                    "mode": m,
                    "rule": rule,
                    **{k: z[k] for k in keys},
                    **net,
                    "partyPP": round(25 * net["safeNet"] / z["n"], 6),
                    "militiaPP": round(100 * net["militiaNet"] / (3 * z["n"]), 6),
                    "taskPP": round(100 * net["joinedNet"] / z["n"], 6),
                }
            )
    return {
        "grid": grid.choose(checks, check),
        "assembly": digest(group),
        "records": digest(raw),
        "follow": digest(tails),
    }
