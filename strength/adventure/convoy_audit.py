"""Audit a single 1A route against its actual state, not a second party's choices."""

from collections import Counter

from . import convoy_inputs as info
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest

a = info.a
j = info.j
PEOPLE = info.PEOPLE
H = 3600


def check_delivery(h, driver, rest):
    t = h["split"]
    origin = rest["at"]
    start = origin + 120
    when = start + t["stand"] + 60
    arrive = when + 4 * H - 60
    # 13:00 at the ambush, local daylight 06:00–19:00.
    clock = (arrive + 7 * H) % (24 * H)
    desk = arrive if clock + 600 <= 13 * H else arrive + 24 * H - clock
    end = desk + 600
    require(
        t["driver"] == driver
        and t["stand"] in (0, 3)
        and t["start"] == start
        and t["leave"] == when
        and t["arrive"] == arrive
        and t["counter"] == desk
        and t["spent"] == 8 * H
        and h["received"] == end
        and j.audit.state(rest, t["from"]),
        "unpaid drive or early opening",
    )
    require(
        t["events"]
        == [
            ["drive-alone", when, driver],
            ["cart-arrives", arrive, None],
            ["cart-intake", desk, None],
            ["cart-signs", end, None],
        ],
        "unbound counter",
    )
    receipts = h["receipts"]
    require(
        [r["id"] for r in receipts] == ["tether", "retrieve-oxen", "hand-over"]
        and receipts[0]["at"] - receipts[0]["start"] == 120
        and receipts[0]["at"] + H == origin
        and receipts[1]["start"] == origin
        and receipts[1]["at"] == start
        and receipts[-1] == {"id": "hand-over", "start": desk, "at": end, "who": driver},
        "receipt sequence",
    )
    loads = [{"id": "supply-wagon", "units": 400}, {"id": "provisions", "units": 2000}]
    require(
        h["cargo"] == {"lb": 2000, "wagon": 400, "draft": 10800, "legal": True}
        and len(h["activity"]) == 4
        and h["activity"][1:]
        == [
            [when, driver, "drive-alone", "transfer", "junction", "cart-road", loads],
            [arrive, None, "cart-arrives", "transfer", "cart-road", "village", loads],
            [end, None, "cart-signs", "custody", None, "barthen", None],
        ]
        and h["endpoints"]
        == [
            ["ox-a", "village", "barthen"],
            ["ox-b", "village", "barthen"],
            ["provisions", "village", "supply-wagon"],
            ["supply-wagon", "village", "barthen"],
            ["barthen", "village", None],
        ],
        "remote handoff",
    )
    return end


def verify_trail(x, o, team, sheets, die, times):
    c = x["checkpoint"]
    h = x["haul"]
    guide = o["rested"]["volunteer"]
    lead = max(team, key=lambda m: sheets[m]["perception"])
    cutter = "rogue" if "rogue" in team else "warlock"
    companions = team + ["bearer1", "bearer2"]
    escort = companions + ([c["capture"]["target"]] if guide else [])
    require(c["ready"] == {"at": h["split"]["leave"], "body": h["split"]["from"]}, "different group at fork")
    at = c["ready"]["at"]
    if "blade" in c:
        b = c["blade"]
        weapon = "field-" + b["owner"]
        require(
            b["id"] == cutter
            and b["room"] >= b["lb"] == 3
            and b["at"] >= at
            and any(v["id"] == b["owner"] and v["hp"] == 0 and v["zone"] == "junction" for v in c["goblins"])
            and c["bladeMoves"]
            == [
                [b["at"], weapon, b["owner"], cutter, "junction"],
                [c["stowed"], weapon, cutter, None, "threshold"],
            ],
            "unearned field weapon",
        )
        at = b["at"]
    for leg, place, cost in zip(c["legs"], ("snare", "pit", "threshold"), (600, 600, 4800), strict=True):
        require(
            leg["roster"] == escort
            and leg["to"] == place
            and leg["seconds"] in (cost, cost + 3)
            and leg["at"] >= at + leg["seconds"],
            "wrong travelers",
        )
        at = leg["at"]
        if place == "threshold":
            continue
        v = c[place]
        require(
            v["at"] >= at + 6
            and v["id"] == lead
            and v["z"] == place
            and times[v["at"], lead, "road-search"] == 1,
            "remote scout",
        )
        at = v["at"]
        if guide:
            require(
                v["outcome"] == "bypass" and v["guide"] == escort[-1] and "check" not in v, "unguarded bypass"
            )
            continue
        check = die(20, place, "notice")
        require(v["check"] == check and v["mod"] == sheets[lead]["perception"], "scout check")
        result = "seen"
        if check + v["mod"] < 15:
            require(v["save"] == die(20, place, "save") and v["dex"] == sheets[lead]["save"], "false save")
            result = "saved" if v["save"] + v["dex"] >= 10 else ("fall" if place == "pit" else "caught")
        require(result == v["outcome"], "hazard mismatch")
        if result == "caught":
            require("blade" in c and 1 <= len(c["cuts"]) <= 10, "missing cutter")
            for i, m in enumerate(c["cuts"], 1):
                d = die(20, "snare", "slash", i)
                bonus = sheets[cutter]["first"]
                damage = (
                    (bonus + die(6, "snare", "cut", i) + (die(6, "snare", "crit", i) if d == 20 else 0))
                    if d + bonus >= 11
                    else 0
                )
                require(
                    m["d"] == d
                    and m["mod"] == bonus
                    and damage == m["damage"]
                    and m["lifted"] == [k for k in companions if k not in (lead, cutter)][:2]
                    and m["at"] >= at + 6
                    and (damage > 0) == (i == len(c["cuts"]))
                    and times[m["at"], cutter, "road-cut"] == 1,
                    "unbound cut",
                )
                at = m["at"]
            require(c["lowered"] == at and c["released"] == at + 12, "wrong lowering")
            at += 12
        if result == "fall":
            fall = c["fall"]
            require(
                fall["id"] == lead
                and fall["before"] == v["hp"]
                and fall["damage"] == die(6, "pit", "damage")
                and fall["after"] == max(0, fall["before"] - fall["damage"])
                and c["climb"] >= at + 12,
                "wrong pit injury",
            )
            at = c["climb"]


def isolation(x, driver):
    h = x["haul"]
    t = h["split"]
    idx = PEOPLE.index(driver)
    require(
        idx not in t["native"]
        and x["final"][idx] == [driver, "village"]
        and x["remaining"][idx] == [driver, *(t["from"][idx][u] for u in (0, 1, 3, 2))],
        "remote member state",
    )
    require(
        all(driver not in (u, v) for area, u, _, v, *_ in x["combat"] if area != "road")
        and all(
            r["actor"] != driver and all(unit["id"] != driver for unit in r["units"])
            for r in x["front"]
            if r["room"] != "road"
        ),
        "remote target",
    )
    for _, _, _, who, v, _ in x["steps"]:
        v = v or {}
        require(
            who != driver
            and v.get("target") != driver
            and v.get("id") != driver
            and driver not in v.get("line", [])
            and driver not in v.get("signals", []),
            "extra actor",
        )
    require(
        all(d != driver or tick <= t["start"] for d, tick, _ in h["restored"])
        and all(driver not in rest["crew"] and driver not in rest["rotations"] for rest in h["rests"])
        and all(
            driver not in leg["roster"] and leg["spent"] <= 8 * H and leg["driver"] is None
            for leg in h["legs"][1:]
        ),
        "drive or rest twice",
    )
    for r in x["log"]:
        if r["type"] == "short-rest":
            require(driver not in r["people"], "duplicated recovery")
        if r["type"] == "lineup":
            require(driver not in r["order"] and r["head"] != driver, "ghost climber")
        if r["type"] in ("aid", "ignite", "terms", "lamp"):
            require(
                driver not in (r.get("id"), r.get("speaker"), r.get("from"), r.get("to")), "remote benefit"
            )
    if x["delivered"]:
        last = h["legs"][-1]
        require(
            last["to"] == "village"
            and "guide" in last["roster"]
            and last["at"] == h["safe"]
            and last["at"] < x["atEnd"]
            and x["guide"]["rescuedAt"] <= last["at"],
            "missing escort",
        )
    require((h.get("safe") is not None) == x["delivered"], "unconfirmed escort")


def inspect(x, side, o, sheets):
    q = x["q"]
    driver = q["driver"]
    h = x["haul"]
    c = x["checkpoint"]
    require(
        o["q"] == {k: v for k, v in q.items() if k != "driver"}
        and x["atEnd"] == 72 * H
        and not x["rankEligible"]
        and all(o[k] == c.get(k) for k in ("tracks", "location", "escort"))
        and o["won"] == bool(h.get("split"))
        and x["addressed"][: len(o["dice"])] == o["dice"],
        "changed opening",
    )
    a.audit.base.contact(x, side)
    times = Counter((t, i, k) for t, i, k, s, *_ in c["actions"] if s == "completion")

    def die(n, *parts):
        return roll(q["seed"], n, "1A-road", *parts)

    a.audit.base.interview(c, q["captive"], die, times)
    a.audit.base.well_streams.check_draws(x, "event")
    a.audit.base.geo.care_dice(x)
    detail, _ = a.audit.base.geo.audit.inspect(x, side, "wagon")
    receipt = None
    if o["won"]:
        receipt = check_delivery(h, driver, o["rested"])
        verify_trail(x, o, [i for i in PEOPLE if i != driver], sheets, die, times)
        isolation(x, driver)
    else:
        require(
            not h["receipts"] and not c["openH6"] and not h.get("split") and x["goals"] == [None, None],
            "unearned progress",
        )
    require(
        (x["goals"][0] is True) == (receipt is not None)
        and h["settled"][:2]
        == [
            ["cargo", [75, 1], x["goals"][0], h["settled"][0][3]],
            ["guide", [25, 1], x["goals"][1], h["settled"][1][3]],
        ],
        "changed goal",
    )
    row = j.parent.project(x, side, "pursue", detail)
    finish = x["log"][-1]
    require(finish["type"] == "finish" and finish["reason"] == x["reason"], "missing stop")
    rescue_team = [i for i, k in enumerate(PEOPLE) if k != driver]
    if o["won"]:
        require(
            all(h["split"]["from"][i][1] is False for i in range(4))
            and h["split"]["from"][PEOPLE.index(driver)][0] > 0,
            "unfit driver",
        )
        require(
            all(
                w["from"] >= 12 * H
                and w["to"] >= w["from"] + 8 * H
                and w["place"] == "junction"
                and len(w["rotations"]) >= 4
                and set(w["rotations"]) <= set(w["crew"]) | {"bearer1", "bearer2"}
                for w in h["rests"]
            ),
            "unproved camp",
        )
        require(all(r[1] != driver for r in x["pays"]) and row["safe"] >= 1, "unaccounted driver")
    require(
        row["total"] + row["uncertain"] <= 4 and row["safe"] + row["dead"] + row["unknown"] == 4,
        "unpartitioned day",
    )
    return {
        **{k: row[k] for k in ("side", "level", "grid", "seed", *j.FIELDS)},
        "model": driver,
        "plan": driver if receipt else "lost",
        "reason": x["reason"],
        "rescued8": int(row["release"] is not None and row["release"] <= 8 * H),
        "receipt": receipt,
        "departure": h.get("split", {}).get("leave"),
        "day2": int(bool(receipt and receipt > 6 * H)),
        "entered": c.get("entered"),
        "baseCare": detail["aid"],
        "fall": int("fall" in c),
        "pitZero": int(c.get("fall", {}).get("after") == 0),
        "leader": c.get("snare", {}).get("id"),
        "snared": int(bool(c.get("cuts"))),
        "released": x["guide"]["rescuedAt"],
        "returned": h.get("safe"),
        "remaining": sum(m[1] > 0 and not m[2] for m in x["remaining"] if m[0] != driver),
        "rescueDeaths": sum(finish["group"][i][1] for i in rescue_team) if receipt else None,
        "stopped": finish["time"] if receipt else None,
        "atStop": sum(finish["group"][i][0] > 0 for i in rescue_team) if receipt else None,
        "encounterHP": sum(g[0] for i, g in enumerate(h.get("ready", [])) if i in rescue_team)
        if receipt
        else None,
        "h6Healer": int(driver != "cleric" and any(c["arrival"]["body"][1][3])) if c.get("arrival") else None,
        "execution": digest(x),
    }
