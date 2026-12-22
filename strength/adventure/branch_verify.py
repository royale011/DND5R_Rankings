"""Recheck the event boundary, expenses and randomness before reducing a tree."""

from itertools import pairwise

from . import branch_replay as replay
from . import custody_verify as physical
from . import fork_audit as day
from . import responder_verify as guards
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest


def west(x, node, copy):
    """Repeat the West checks with the actual addressed branch, including H4."""
    seed = x["q"]["seed"]
    prefix = (
        ("paired-suffix-v1", node, copy) if node in ("west", "post") and copy else ()
    )

    def die(n, *key):
        return roll(seed, n, *prefix, "west", *key)

    for area in (x.get("firstWest"), x.get("west")):
        if not area:
            continue
        crew = area["crew"]
        require(
            len(crew) == len(set(crew)) and set(crew) <= set(guards.SOURCE),
            "invalid West roster",
        )
        passed = set()
        support = False
        for e in area["log"]:
            k = e["kind"]
            if k == "cross":
                require(
                    e["id"] not in passed and e["position"] == len(passed) + 1,
                    "duplicate crossing",
                )
                passed.add(e["id"])
            if k in ("cross", "held") and e["test"]:
                t = e["test"]
                require(
                    t["face"] == die(20, "balance", e["id"])
                    and ("harm" in t) == (t["face"] + t["mod"] < 10),
                    "balance",
                )
                if "harm" in t:
                    require(
                        t["harm"] == sum(die(6, "rock", e["id"], i) for i in range(2)),
                        "rubble",
                    )
            if k == "bite":
                require(
                    e["faces"]
                    == [die(20, "bite", e["round"], e["id"], j) for j in range(2)],
                    "snake",
                )
            if k == "aid":
                require(e["passed"] == (e["kit"] or e["roll"] + e["mod"] >= 10), "aid")
            if k == "relay":
                require(
                    e["to"] in crew and area["receipt"]["round"] == e["round"], "signal"
                )
            if k == "loosen":
                require(
                    area["receipt"]
                    and area["receipt"]["round"] + 1 == e["round"]
                    and area["receipt"]["to"] == e["id"],
                    "support",
                )
                support = True
            if k == "flood":
                require(
                    support
                    and area["receipt"]["round"] + 2 == e["round"]
                    and all(t["id"] not in passed for t in e["group"]),
                    "flood",
                )
        require(set(area["passed"]) == passed, "missing passage")


def tail(x, node, copy):
    q = x["q"]
    if not copy or node == "den":
        day.basic(x)
    else:
        last = day.mark(x, "last")
        end = day.mark(x, "horizon")
        require(
            not x["rankEligible"]
            and x["cut"] == last["at"] <= end["at"] == day.END
            and all(a["at"] <= b["at"] for a, b in pairwise(x["marks"])),
            "time",
        )
        for m in x["marks"]:
            require(
                tuple(r[0] for r in m["people"]) == day.PEOPLE
                and len(m["body"]) == 4
                and m["marchTime"] <= 8 * day.H,
                "wrong roster or travel",
            )
        for i, (name, hp, dead, slots, stable) in enumerate(x["crew"]):
            t = last["body"][i]
            require(
                name == day.PEOPLE[i]
                and [hp, dead, slots, stable] == [t[0], t[1], t[3], t[4]]
                and (not dead or end["body"][i][1]),
                "late resurrection",
            )
        for r in x["legs"]:
            require(
                r["at"] <= x["cut"]
                and r["spent"] <= 8 * day.H
                and len(set(r["roster"])) == len(r["roster"]),
                "travel",
            )
        for place, _, finish, _, crew in x["rest"]:
            require(
                place in ("junction", "village")
                and len(crew) == 4
                and finish <= x["cut"],
                "false recovery",
            )
        if x.get("meeting"):
            m = x["meeting"]
            require(
                m["start"] + 4 * day.H == m["at"]
                and m["member"] == q["driver"]
                and x["cargo"] <= x["rest"][0][1],
                "unfunded return",
            )
        if q["route"] == "split" and x.get("west"):
            require(
                x["meeting"] and x["meeting"]["at"] + 6000 <= x["west"]["at"], "unmet"
            )
        if x["h6"]:
            require(
                x["west"]["done"]
                and x["west"]["done"] <= x["h6"]
                and set(x["west"]["passed"]) == set(day.PEOPLE),
                "skipped gate",
            )
        if guards.wave(x)["join"]:
            day.space.audit_arrival(x)
            roster = dict(guards.SOURCE)
            for at, i, a, b, _ in x["move"]:
                require(
                    at >= guards.op(x)["pack"]["alarm"]["at"]
                    and roster[i] == a
                    and a != b,
                    "duplicate guard",
                )
                roster[i] = b
            require(
                roster == {i: room for i, room, _, _ in guards.wave(x)["end"]},
                "guard misplaced",
            )
            if x["h6"]:
                require(
                    x["opponents"]
                    == [i for i in guards.DENS if roster[i] == "h6"]
                    + ["Errk", "Yeemik"],
                    "H6 roster",
                )
            if x["chief"]:
                start = next(
                    r
                    for _, r in x["roomLog"]
                    if r["action"] == "inner-entry" and r["room"] == "h8"
                )
                require(
                    set(start["active"]) & set(guards.TOP)
                    == {i for i in guards.TOP if roster[i] == "h8"},
                    "H8 roster",
                )
        west(x, node, copy)
    if x["contact"]:
        physical.clock(x)
    cargo, guide = x["objectives"]
    require(
        cargo[:2] == ["cargo", [75, 1]]
        and guide[:2] == ["guide", [25, 1]]
        and bool(x["cargo"]) == (cargo[2] is True)
        and x["delivered"] == (guide[2] is True),
        "wrong payoffs",
    )
    sales = [s for s in x["receipts"] if s["id"] == "hand-over"]
    require(len(sales) == int(bool(x["cargo"])), "duplicate freight")
    if sales:
        sale = sales[0]
        require(
            sale["at"] == x["cargo"] <= day.END
            and sale["at"] - sale["start"] == 600
            and (sale["start"] + 7 * day.H) % (24 * day.H) <= 13 * day.H - 600,
            "shop not open",
        )
        if q["driver"]:
            require(
                q["driver"] == sale["who"] and x["start"] + 4 * day.H <= sale["start"],
                "driver",
            )
        else:
            require(
                any(
                    r["to"] == "village"
                    and r["at"] <= sale["start"]
                    and r["driver"] in day.PEOPLE
                    and {"ox-a", "ox-b", "supply-wagon"} <= set(r["roster"])
                    for r in x["legs"]
                ),
                "no wagon",
            )
    require(
        x["delivered"] == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "hostage",
    )
    if x["delivered"]:
        r = x["legs"][-1]
        require(
            x["h6"] <= x["guide"]["rescuedAt"] <= r["at"] <= x["cut"]
            and "guide" in r["roster"]
            and r["to"] == "village"
            and "V" in day.status(x),
            "no escort",
        )
    if x["contact"]:
        wave = guards.wave(x)
        if wave["asked"]:
            root = ("paired-suffix-v1", node, copy) if node == "post" and copy else ()
            native = roll(q["seed"], 4, *root, "post-entry", "H3", "investigators")
            require(
                wave.get("rolled", wave["asked"]) == native
                and wave["asked"] == q.get("d4", native),
                "changed d4",
            )
        else:
            require("d4" not in q, "unasked d4")


def check_map(mode, floor, x):
    if x is None:
        return
    if x["contact"]:
        physical.geometry(mode, 0, x)
        if x.get("firstWest"):
            physical.geometry(mode, 1, dict(x, west=x["firstWest"]))
    day.interior.path_check(
        mode, floor, [r for _, r in x["roomLog"] if r.get("room") == "h8"]
    )


def measure(x, key, node="day", copy=0):
    q = x["q"]
    tail(x, node, copy)
    v = guards.wave(x) if x["contact"] else {}
    stamp = x.get("repeatAudit", {})
    r = x["objectives"]
    return {
        "level": q["level"],
        "side": "full" if key.endswith("main") else "ref",
        "seed": q["seed"],
        "grid": q["grid"],
        "site": node,
        "rep": copy,
        "arm": q["route"],
        "driver": q.get("driver") or "",
        "face": v.get("asked") or 0,
        "forced": int("d4" in q),
        "post": int(replay.hit(x, "post")),
        "west": int(replay.hit(x, "west")),
        "den": int(replay.hit(x, "den")),
        "at": stamp.get("at"),
        "prefix": stamp.get("origin", ""),
        "fixed": stamp.get("rd", 0),
        "future": stamp.get("n", 0),
        "known": stamp.get("reused", 0),
        "keys": stamp.get("digest", ""),
        "cargo": int(bool(x["cargo"])),
        "signedAt": x["cargo"] or "",
        "hostage": int(x["delivered"]),
        "guideDead": int(x["guide"]["dead"]),
        "openCargo": int(r[0][2] is None),
        "openHostage": int(r[1][2] is None),
        "life": day.status(x),
        "stop": day.outcome(x),
        "cut": x["cut"],
        "receipt": digest(x),
    }


def prefix(x, base, node):
    q = x["q"]
    stamp = x["repeatAudit"]
    require(
        stamp["n"] > 0
        and stamp["at"] <= x["cut"]
        and x["look"] == base["look"]
        and x["road"] == base["road"]
        and x["obstacles"] == base["obstacles"]
        and replay.hit(x, node),
        "changed road prefix",
    )
    for earlier, later in ((base, x), (x, base)):
        if earlier["cargo"] and earlier["cargo"] < stamp["at"]:
            require(later["cargo"] == earlier["cargo"], "changed earlier delivery")
    if node == "post":
        require(stamp["at"] == x["contact"]["at"], "wrong start")
    if node in ("west", "den"):
        require(
            x["contact"] == base["contact"] and x["exit"] == base["exit"],
            "changed post",
        )
        if node == "west":
            require(
                stamp["at"] == (x.get("firstWest") or x["west"])["at"], "west start"
            )
        if node == "den":
            require(
                x["west"] == base["west"]
                and x["h6"] == base["h6"]
                and x["firstWest"] == base["firstWest"],
                "changed approach",
            )
            entry = next(
                t
                for t, e in x["roomLog"]
                if e.get("room") == "h8" and e["action"] == "inner-entry"
            )
            require(stamp["at"] == entry, "H8 start")
    if q["trialCopy"] == 0:
        clean = {k: t for k, t in x.items() if k != "repeatAudit"}
        clean["q"] = {k: t for k, t in q.items() if k not in ("trialCopy", "trialNode")}
        require(clean == base, "original member changed")
