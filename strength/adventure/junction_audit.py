"""Audit public knowledge, paid rest and remedial actions without equating a clue with danger."""

from itertools import product

from . import junction_runs as stage
from .chain_catalog import require
from .cordon_grants import roll

report = stage.report
audit = report.audit
ids = audit.PEOPLE
PROFILES = ("regular", "cautious", "urgent")
RISKS = ("unknown", "injury", "immediate")


def independently(v, risk, style):
    require(v["phase"] in ("road", "rested") and style in PROFILES and risk in RISKS, "unknown model")
    members = v["members"]
    require(
        len(members) == 4 and all(t["able"] and 0 < t["hp"] <= t["max"] for t in members), "unfit traveler"
    )
    fast = any(t["word"] for t in members)
    bag = any(t["kit"] > 0 for t in members)
    low = sum(t["hp"] * 2 <= t["max"] for t in members)
    comfortable = not low and fast
    if style == "cautious":
        comfortable = comfortable and bag and all(4 * t["hp"] >= 3 * t["max"] for t in members)
    if style == "urgent":
        comfortable = min(t["hp"] for t in members) > 1 and low <= 1 and (fast or bag)
    if v["phase"] == "rested":
        return "pursue" if comfortable else "regroup"
    rush = risk == "immediate" or (risk == "injury" and style == "urgent")
    if not fast and not rush and style != "urgent":
        return "deliver"
    return "direct" if rush and comfortable else "short"


def state(v, body):
    return all(
        [m["hp"], False, m["hd"], m["slots"]] == p[:4] for m, p in zip(v["members"], body, strict=True)
    )


def declared(obs):
    choices = {}
    for step in obs["rules"]:
        name = step["profile"], step["danger"]
        require(name not in choices, "duplicate policy")
        style, risk = name
        start = independently(obs["pre"], risk, style)
        chosen = independently(obs["rested"], risk, style) if start == "short" else start
        require(step["route"] == chosen and start == step["start"], "lookahead or incorrect policy")
        choices[name] = chosen
    require(set(choices) == set(product(PROFILES, RISKS)), "incomplete treatment")
    return choices


def witness(o, delivery, quick):
    c = quick["checkpoint"]
    require(
        not o["coverage"]
        and o["won"] == (c["clear"] is not None)
        and o["q"] == quick["q"]
        and all(o[k] == c.get(k) == delivery["checkpoint"].get(k) for k in ("tracks", "location", "escort")),
        "clue mismatch",
    )
    if not o["won"]:
        require(
            not o["history"] and not o["rules"] and "pre" not in o and "rested" not in o, "fictional decision"
        )
        return {}
    for key, snap in (("pre", delivery["haul"]["rests"][0]["before"]), ("rested", c["ready"]["body"])):
        v = o[key]
        require(
            set(v) == {"at", "phase", "members", "dragged", "volunteer", "location"}
            and v["phase"] == ("road" if key == "pre" else "rested")
            and v["dragged"] == o["tracks"]["dragged"]
            and v["volunteer"] == (o["escort"] or {}).get("passed", False)
            and v["location"] == ("eating-cave" if (o["location"] or {}).get("passed") else None),
            "unobservable input",
        )
        require(state(v, snap), "rest mismatch")
        for i, m in enumerate(v["members"]):
            require(
                set(m) == {"id", "able", "hp", "max", "slots", "hd", "kit", "word"}
                and m["id"] == ids[i]
                and m["max"] == ([8, 10, 10, 10] if o["q"]["level"] == 1 else [14, 17, 17, 17])[i]
                and m["word"] == (1 if i == 1 and sum(m["slots"]) else None)
                and m["kit"] == (10 if i == 3 else 0),
                "unverified resource",
            )
    t = o["history"]
    require(
        len(t) == 4
        and all(r[2] == "short-rest" and r[1] == t[0][1] for r in t)
        and [r[0] for r in t] == ids
        and o["pre"]["at"] + 3720 <= t[0][1] <= o["rested"]["at"] == o["clock"] == c["ready"]["at"],
        "free short rest",
    )
    require(o["dice"] == quick["addressed"][: len(o["dice"])], "changed recovery roll")
    return declared(o)


def after_fall(x, old, side):
    c = x["checkpoint"]
    h = x["haul"]
    v = h["pitCare"]
    f = c["fall"]
    require(
        old["q"] == {k: v for k, v in x["q"].items() if k != "separate"}
        and old["checkpoint"]["fall"] == f
        and old["haul"]["pre"] == h["pre"]
        and all(c[k] == old["checkpoint"][k] for k in ("snare", "pit", "ready", "tracks", "blade")),
        "changed trap",
    )
    require(
        v["at"] == f["at"]
        and v["hp"] == f["after"] == max(0, f["before"] - f["damage"])
        and v["who"] == f["id"] == "cleric"
        and f["damage"] == roll(x["q"]["seed"], 6, "1A-road", "pit", "damage"),
        "injury",
    )
    # Reconstruct the actual die, not the number of restarts of the driver.
    rolled = [r for r in x["addressed"] if r[6] == "pit"]
    saves = [r[5] for r in rolled if r[9] == "post-death"]
    if not f["after"]:
        delayed = x["q"].get("separate", False)
        require(
            v["rescuer"] == "rogue"
            and v["movement"] == {"approach": 5, "climb": 20, "speed": 30}
            and v["below"] == v["at"] + 6 * int(delayed)
            and v["kit"] == 10
            and len(saves) == 1 + int(delayed),
            "unreachable rescue",
        )
        failures = sum(2 if d == 1 else int(d < 10) for d in saves)
        if failures >= 3:
            require(
                x["remaining"][1][2] and "applied" not in v and "arrival" not in c and not x["delivered"],
                "treatment after death",
            )
        else:
            (hours,) = [r[5] for r in rolled if r[9] == "wake"]
            require(
                v["applied"] == v["below"] + 6 == v["back"] - 6
                and v["kitLeft"] == 9
                and 0 <= v["awake"] - v["applied"] - 3600 * hours < 60
                and v["recovered"] == 1,
                "unpaid stabilization or early wake",
            )
    else:
        require(not rolled and v["kitLeft"] == v["kit"] and "applied" not in v, "unowed treatment")
    if "arrival" in c:
        require(
            f["at"] <= v["awake"] < c["climb"] <= v["from"] == v["to"] - 3600 < c["entered"]
            and v["after"] == c["arrival"]["body"]
            and all([who, v["to"], "short-rest"] in h["restored"] for who in ids),
            "recovery not carried",
        )
    require(h["settled"][0][2] == x["goals"][0] and h["settled"][1][2] == x["goals"][1], "wrong result")
    audit.record_cargo(h, x["goals"][0])
    audit.rest_and_travel(h, x, side)
    if h.get("retreat"):
        audit.withdraw(x)
    audit.group.audit_initiative(x)
    audit.base.well_streams.check_draws(x, "event")
    audit.base.geo.care_dice(x)
    return audit.base.geo.audit.inspect(x, side, "junction")[0]


def solo(x, old, side):
    c = x["checkpoint"]
    h = x["haul"]
    street = h["street"]
    (who,) = street["survivors"]
    anchor = x["q"]["snare"] == "anchor"
    require(
        {k: v for k, v in x["q"].items() if k != "snare"} == old["q"]
        and street["after"] == old["haul"]["street"]["after"]
        and h["received"] == old["haul"]["received"]
        and x["goals"][0] is True
        and c["snare"]["outcome"] == old["checkpoint"]["snare"]["outcome"],
        "denied cargo",
    )
    if c.get("cuts"):
        require(
            c["snare"]["outcome"] == "caught" and c["snare"]["id"] == who and street["handoff"]["to"] == who,
            "cutter unavailable",
        )
        for i, t in enumerate(c["cuts"], 1):
            seed = x["q"]["seed"]
            a = roll(seed, 20, "1A-road", "snare", "slash", i)
            b = None if anchor else roll(seed, 20, "1A-road", "snare", "restrained", i)
            d = a if anchor else min(a, b)
            mod = 0 if anchor else 2
            damage = (
                0
                if d != 20 and d + mod < 11
                else mod
                + roll(seed, 6, "1A-road", "snare", "cut", i)
                + (roll(seed, 6, "1A-road", "snare", "crit", i) if d == 20 else 0)
            )
            require(
                [t[k] for k in ("first", "second", "d", "bonus", "damage")] == [a, b, d, mod, damage]
                and t["who"] == ("bearer1" if anchor else who)
                and t["support"] == (["bearer2"] if anchor else ["bearer1", "bearer2"])
                and bool(damage) == (i == len(c["cuts"])),
                "incorrect cord attempt",
            )
        require(c["cuts"][-1]["at"] == c["lowered"] and c["released"] >= c["lowered"] + 9, "no release")
        if anchor:
            drop = c["drop"]
            require(
                c["inReach"] < c["lowered"] < c["returned"]
                and drop["before"] - drop["after"]
                == drop["amount"]
                == roll(seed, 6, "1A-road", "snare", "drop")
                and any(t[2:] == [who, "bearer1", "snare"] for t in c["bladeMoves"])
                and any(t[2:] == ["bearer1", who, "snare"] for t in c["bladeMoves"]),
                "unpaid handoff",
            )
        else:
            require("drop" not in c and c["released"] == c["lowered"] + 12, "unsupported descent")
    audit.record_cargo(h, x["goals"][0])
    audit.rest_and_travel(h, x, side)
    audit.street(x)
    audit.base.well_streams.check_draws(x, "event")
    audit.base.geo.care_dice(x)
    return audit.base.geo.audit.inspect(x, side, "snare")[0]
