"""Bind the paired 1A observations to the road roster and the original H3 records."""

import json

from . import fork_audit as audit
from . import fork_courier as courier
from . import fork_lamps as lamps
from . import responder_report as previous
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

c = lamps.c
f = c.f
v = audit.v
places = ("road", "bank", "post", "west", "den", "chief", "last", "horizon")


def parent_index():
    return {
        (i["side"], i["case"], int(i["level"]), int(i["seed"]), i["grid"]): i
        for i in previous.read(previous.PUBLIC / "executions.csv.gz")
        if i["roll"] == i["face"] and i["option"] in ("common", "join-reserve") and i["arm"] != "fill"
    }


def original(x, witness):
    require(
        x["cargo"] == int(witness["freightAt"])
        and x["cut"] == int(witness["cut"])
        and int(x["delivered"]) == int(witness["delivered"])
        and x["q"]["driver"] == witness["driver"]
        and (v.wave(x)["asked"] or 0) == int(witness["roll"])
        and sum(t[2] for t in x["crew"]) == int(witness["deaths"])
        and x["contact"]["operation"]["stop"] == (witness["stop"] or None)
        and (x["parley"] or x["stop"]) == witness["outcome"],
        "old split result changed",
    )


def track(x):
    points = {r["label"]: r["body"] for r in x["marks"]}
    frame = [t for t in x["trace"] if t["type"] == "contact" and t["room"] == "h8"]
    if frame:
        points["chief"] = frame[0]["group"]
    if "before-choice" in points:
        points["road"] = points["before-choice"]
    life = audit.status(x)
    where = []
    for i, k in enumerate(life):
        if k != "D":
            where.append("-")
            continue
        when = next(label for label in places if label in points and points[label][i][1])
        where.append(str(places.index(when)))
    return "".join(where)


def outcome(x):
    r = audit.outcome(x)
    if r == "delivered":
        return "village"
    if r == "returned-without-hostage":
        return "return"
    if r == "no-response":
        return "den"
    if r in ("down", "back", "post-limit", "dead-party-member"):
        return r
    if x.get("chief"):
        return "chief"
    if x.get("h6"):
        return "talk"
    if x.get("west"):
        return "west"
    if not x["contact"]:
        return "road"
    return "outside"


def record(x, g, signature, cast=None):
    q = x["q"]
    arm, case, side, level = g
    roster = f.roads()[side, *v.address(x)]
    stop = x.get("exit")
    s = audit.status(x)
    w = v.wave(x) if x["contact"] else {}
    wave = w.get("asked") or 0
    nd = w.get("rolled", wave)
    cost = x["cut"]
    goal = x["delivered"]
    touch = x.get("rendezvous") or {}
    bend = x.get("bend") or {}
    used = bool(bend.get("value"))
    back = x.get("withdraw")
    after = x["marks"][-1]
    require(
        (roster["won"] == "1") == bool(x["road"]["finished"] and not x["road"].get("lost")),
        "different ambush",
    )
    return {
        "arm": arm,
        "case": case,
        "side": side,
        "level": level,
        "source": roster["source"],
        "seed": q["seed"],
        "grid": q["grid"],
        "regular": roster["regular"],
        "without": roster["noSplit"],
        "route": q["route"],
        "driver": q["driver"] or "",
        "roll": nd,
        "face": wave,
        "called": int(bool(wave)),
        "postAt": x["contact"]["at"] if x["contact"] else None,
        "postExit": (stop["stop"] or "limit") if stop else "",
        "postDeaths": sum(t[1] for t in stop["body"]) if stop else 0,
        "postDown": int(bool(stop) and stop["stop"] == "down"),
        "rejoined": int(bool(x["meeting"])),
        "alone": int(bool(touch)),
        "returnTime": touch.get("reached"),
        "camp": int(used),
        "slot": int(used and bend["before"][0]["slots"] != bend["after"][0]["slots"]),
        "pact": int(used and bend["before"][2]["slots"] != bend["after"][2]["slots"]),
        "dice": sum(a["hd"] - b["hd"] for a, b in zip(bend["before"], bend["after"], strict=True))
        if used
        else 0,
        "light": cast[1] if cast else None,
        "west": int(bool(x.get("west"))),
        "carry": int(bool(back)),
        "wake": back["awake"] if back else None,
        "den": int(bool(x.get("h6"))),
        "chief": int(bool(x.get("chief"))),
        "status": outcome(x),
        "reason": audit.outcome(x),
        "cut": cost,
        "cargo": int(bool(x["cargo"])),
        "cargoAt": x["cargo"],
        "hostage": int(goal),
        "guideAt": x["legs"][-1]["at"] if goal else None,
        "scores": 75 * int(bool(x["cargo"])) + 25 * int(goal),
        "guideDead": int(x["guide"]["dead"]),
        "life": s,
        "diedBy": track(x),
        "deaths": s.count("D"),
        "village": s.count("V"),
        "unknown": s.count("?"),
        "subject": int(s[0] == "V"),
        "partners": s[1:].count("V"),
        "subjectDead": int(s[0] == "D"),
        "all": int(s == "VVVV"),
        "none": int(s == "DDDD"),
        "together": int(goal and s == "VVVV"),
        "lostLater": s.count("D") - sum(t[2] for t in x["crew"]),
        "lastZone": " ".join(p[1] for p in after["people"]),
        "basis": signature,
        "trace": digest(x),
    }


def collect(n, h):
    parent = previous.public()
    require(parent["programs"]["reserve"] == load(n / "reserve", "links"), "unknown roster")
    methods = [
        ("route", n, f.bind),
        ("care", n, c.versions),
        ("rest", h / "care", lamps.pause.binding),
        ("return", h / "care", courier.binding),
    ]
    methods.append(("lamps", h / "rest", lamps.binding))
    versions = {}
    for name, home, generate in methods:
        versions[name] = generate(home, h / name)
        for code in versions[name].values():
            verify_bundle(h / name / "programs" / code, code)
    floor = {
        tuple(pt)
        for pt in json.loads(
            (
                h / "route" / "programs" / versions["route"]["aid-main"] / "adventure/ambush-binding.json"
            ).read_text()
        )["floor"]["h8"]
    }
    anchors = parent_index()
    batches = {}
    masks = {}
    rows = []
    changes = []

    def check(stage, name, data, query):
        key = stage + "-" + name
        require([x["q"] for x in data] == query, "mistaken selection " + key)
        batches[key] = [len(data), digest(data)]
        if data:
            masks[key] = audit.geometry(data, floor)
            for x in data:
                audit.basic(x)

    for g in f.groups():
        arm, case, side, _l = g
        key = c.name(g)
        orig = load(h / "route", key)
        check("route", key, orig, f.requests(*g))
        initial = {v.address(x): x for x in orig}
        require(len(orig) == len(initial), "duplicate opening")
        if arm == "split":
            for x in orig:
                original(x, anchors.pop((side, case, *v.address(x))))
        for phase in ("care", "faces"):
            name = phase + "-" + key
            data = load(h / "care", name)
            check("care", name, data, c.selection(orig, phase))
            for x in data:
                before = initial[v.address(x)]
                audit.clocks(before, x)
                if phase == "care":
                    if c.calm(before):
                        require(
                            x["exit"]["stop"] == "tend" and v.op(x)["log"][:-1] == v.op(before)["log"],
                            "silence",
                        )
                    else:
                        # The old check used a snapshot taken before H6. The full day
                        # can now lose its driver after the meeting, or still deliver
                        # a parked wagon. Verify both, then compare the same instant.
                        snapshot = x.copy()
                        if x["cargo"] != before["cargo"]:
                            require(
                                not x["q"]["driver"]
                                and not before["cargo"]
                                and x.get("withdraw")
                                and x["cargo"] > x["withdraw"]["back"],
                                "changed prior wagon",
                            )
                            snapshot["cargo"] = None
                        if (x["meeting"] or {}).get("survivorsOnly"):
                            who = x["meeting"]["member"]
                            require(any(z[0] == who and z[2] for z in x["crew"]), "driver not lost")
                            snapshot["meeting"] = {
                                i: y for i, y in x["meeting"].items() if i != "survivorsOnly"
                            }
                        previous.cc.cover_check(before, snapshot)
        cohort = c.events(h, g)
        by_id = {audit.addr(x): x for x in cohort}
        require(len(by_id) == len(cohort), "overlapping dice")
        branch = "return" if arm == "split" else "rest"
        altered = {}
        for ty in ("aid", "faces"):
            label = key + "-" + ty
            after = load(h / branch, label)
            sample = [
                x
                for x in cohort
                if ("d4" in x["q"]) == (ty == "faces")
                and (courier.called(x) if arm == "split" else bool(x["west"]))
            ]
            expected = [x["q"] if arm == "split" else dict(x["q"], pauseAtBend=True) for x in sample]
            check(branch, label, after, expected)
            lig = load(h / "lamps", label) if arm != "split" else []
            if arm != "split":
                require(len(lig) == len(after), "missing exploration record")
                batches["lamps-" + label] = [len(lig), digest(lig)]
            for j, (before, x) in enumerate(zip(sample, after, strict=True)):
                cast = None
                if arm == "split":
                    audit.courier(before, x)
                else:
                    cast = lamps.inspect(x, lig[j])
                    audit.recharge(before, x)
                altered[audit.addr(x)] = x, cast
        for idx, x in by_id.items():
            raw = initial[v.address(x)]
            actual, cast = altered.get(idx, (x, None))
            first = actual if arm == "split" else x
            a = record(first, g, digest(raw))
            alt = record(actual, g, a["trace"], cast) if arm != "split" and idx in altered else a
            baseline = record(raw, g, a["basis"]) if a["roll"] == a["face"] else {}
            for col in (
                "status",
                "reason",
                "cargo",
                "hostage",
                "den",
                "chief",
                "life",
                "cut",
                "scores",
                "deaths",
                "village",
                "unknown",
            ):
                a["prior_" + col] = baseline.get(col)
            a["replayed"] = int(a["basis"] != a["trace"])
            rows.append(a)
            if arm != "split" and idx in altered:
                changes.append(alt)
    require(not anchors, "missing original history")
    return (
        rows,
        changes,
        {
            "programs": versions,
            "batches": batches,
            "geometry": masks,
            "primary": previous.prior.I.j.parent.prior.primary(parent, masks),
        },
    )
