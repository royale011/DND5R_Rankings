"""Cross-check the actual cart, rested party, watcher and hostage on the same clock."""

from collections import Counter
from itertools import pairwise

from . import captive_audit as base
from . import captive_order as group
from . import captive_signal as signals
from . import grid_policy
from .chain_catalog import require
from .cordon_grants import roll

H = 3600
DAY = 24 * H
PEOPLE = base.PEOPLE
TEAM = {"supply-wagon", "ox-a", "ox-b"}
BEARERS = {"bearer1", "bearer2"}


def surface(mode, r, seed):
    # Same flat envelope as the road, independent street landing roll.
    check = grid_policy.consistent
    units = {tuple(v["xy"]): v for v in r["units"]}
    end = tuple(r["point"])
    inside = lambda p: (
        len(p) == 3 and p[2] == 0 and -10 <= p[0] <= 60 and abs(p[1]) <= 15 and all(d % 5 == 0 for d in p)
    )
    check(
        inside(end) and end not in units and len(units) == len(r["units"]) and all(map(inside, units)),
        "street collision",
    )
    if r["kind"] == "start":
        return
    path = list(map(tuple, r["path"]))
    check(path[-1] == end and path[0] not in units and all(map(inside, path)), "street path")
    odd = 0
    for (a, b), step in zip(pairwise(path), r["steps"], strict=True):
        change = [abs(x - y) for x, y in zip(a, b, strict=True)]
        diagonal = mode == "alternating" and change.count(5) == 2
        check(max(change) == 5 and not units.get(b, {}).get("block"), "blocked street move")
        check(
            step == 5 + 5 * int(bool(units.get(b, {}).get("rough"))) + 5 * int(odd and diagonal),
            "street cost",
        )
        odd ^= int(diagonal)
        if not r["disengage"]:
            check(
                not any(
                    v.get("block") and base.geo.distance(mode, a, p) <= 5 < base.geo.distance(mode, b, p)
                    for p, v in units.items()
                ),
                "unpaid disengage",
            )
    check(sum(r["steps"]) == r["feet"] <= r["limit"], "street speed")
    options = r["peers"]
    require(
        options
        and options == sorted(set(options))
        and r["pick"]
        == roll(seed, len(options), "front-landing", "village", r["round"], r["actor"], r["goal"])
        and options[r["pick"] - 1] == "/".join(map(str, end)),
        "street roll",
    )


def geometry(mode, key, x):
    if x is None:
        return
    street = [r for r in x["front"] if r["room"] == "village"]
    if not street:
        return base.geometry(mode, key, x)
    for r in street:
        surface(mode, r, x["q"]["seed"])
    for room, actor, name, target, d, *_ in x["combat"]:
        if room == "village":
            limit = 5 if name == "Shortsword" else base.geo.LIMITS[name]
            grid_policy.consistent(actor != target and 0 < d <= limit and d % 5 == 0, "street reach")
    base.geometry(
        mode,
        key,
        {
            **x,
            "front": [r for r in x["front"] if r["room"] != "village"],
            "combat": [r for r in x["combat"] if r[0] != "village"],
        },
    )


def record_cargo(h, cargo):
    receipts = h["receipts"]
    require(h["cargo"] == {"lb": 2000, "wagon": 400, "draft": 10800, "legal": True}, "unbound load")
    sign = h["received"]
    carried = [r for r in h["legs"] if "supply-wagon" in r["roster"]]
    expected = []
    for r in carried:
        require(
            TEAM <= set(r["roster"]) and r["driver"] in PEOPLE and r["driver"] in r["roster"],
            "unmanned wagon",
        )
        expected.append(
            [
                r["at"],
                r["driver"],
                "travel-party",
                "transfer",
                r["from"],
                r["to"],
                [{"id": "supply-wagon", "units": 400}, {"id": "provisions", "units": 2000}],
            ]
        )
    require(
        [(r["from"], r["to"]) for r in carried]
        == [("approach", "junction")] + ([("junction", "village")] if sign else []),
        "wrong cargo leg",
    )
    orders = {"hand-over": 600, "ask-barthen": 60, "tether": 120, "retrieve-oxen": 120}
    for r in receipts:
        require(r["at"] - r["start"] == orders[r["id"]] and r["who"] in PEOPLE, "unpaid task")
    require((cargo is True) == (sign is not None), "arrival alone credited")
    if sign:
        (hand,) = [r for r in receipts if r["id"] == "hand-over"]
        require(
            hand["start"] >= carried[-1]["at"]
            and sign == hand["at"]
            and (hand["start"] + 7 * H) % DAY + 600 <= 13 * H
            and hand["start"] - carried[-1]["at"] == h["waited"],
            "shop closed or wrong clock",
        )
        expected.append([sign, hand["who"], "hand-over", "custody", None, "barthen", None])
    expected_end = [
        ["ox-a", "village", "barthen"],
        ["ox-b", "village", "barthen"],
        ["provisions", "village", "supply-wagon"],
        ["supply-wagon", "village", "barthen"],
        ["barthen", "village", None],
    ]
    if not sign:
        expected_end = [
            ["ox-a", "junction", None],
            ["ox-b", "junction", None],
            ["provisions", "junction", "supply-wagon"],
            ["supply-wagon", "junction", None],
            ["barthen", "village", None],
        ]
    require(h["activity"] == expected and h["endpoints"] == expected_end, "wrong custody or receipt")


def rest_and_travel(h, x, side):
    previous = -4 * H
    costs = {
        ("approach", "junction"): 0,
        ("junction", "village"): 4 * H,
        ("village", "junction"): 4 * H,
        ("junction", "snare"): 600,
        ("snare", "pit"): 600,
        ("pit", "threshold"): 4800,
        ("threshold", "h6"): 0,
        ("h6", "threshold"): 0,
        ("threshold", "junction"): 6000,
    }
    events = []
    long = []
    level = x["q"]["level"]
    for pause in h["rests"]:
        crew = pause["crew"]
        start = pause["from"]
        end = start + 8 * H
        require(
            start >= previous + 16 * H
            and pause["last"] == previous
            and 0 < len(crew) == len(set(crew))
            and set(crew) <= set(PEOPLE),
            "rest overlap",
        )
        previous = end
        if pause["place"] == "village":
            require(
                crew == [who for who, b in zip(PEOPLE, pause["before"], strict=True) if not b[1]]
                and not pause["rotations"]
                and start >= h["received"],
                "wrong lodging",
            )
        else:
            watch = pause["rotations"]
            require(
                pause["place"] == "junction"
                and len(watch) in (4, 5)
                and set(watch) <= set(crew) | BEARERS
                and all(watch.count(i) <= 1 for i in crew),
                "unsupported watch",
            )
            if len(watch) == 5:
                require(
                    watch == ["bearer1", "bearer1", crew[0], "bearer2", "bearer2"] and len(crew) == 1,
                    "broken short watch",
                )
        require(pause["to"] == end + 2 * H * (len(pause["rotations"]) == 5), "short sleep")
        for i in crew:
            j = PEOPLE.index(i)
            a, b = pause["before"][j], pause["after"][j]
            first = [2 if level == 1 else 3, 2 if level == 1 else 3, level, 0][j]
            if side == "ref" and not j:
                first = 0
            require(
                a[0] > 0
                and not a[1]
                and not b[1]
                and b[0] == ([8, 10, 10, 10] if level == 1 else [14, 17, 17, 17])[j]
                and b[2] == level
                and sum(b[3]) == first
                and not any(b[4:]),
                "unsupported rest grant",
            )
            long.append([i, end, "long-rest"])
        events.append((start, pause["to"], None))
    require(long == [v for v in h["restored"] if v[2] == "long-rest"], "false long rest")
    for leg in h["legs"]:
        delta = costs[leg["from"], leg["to"]]
        require(
            leg["delta"] == delta
            and (not delta or leg["seconds"] in (delta, delta + 3))
            and len(set(leg["roster"])) == len(leg["roster"])
            and bool(set(leg["roster"]) & set(PEOPLE))
            and (
                "supply-wagon" in leg["roster"] or not leg["driver"] and set(leg["roster"]).isdisjoint(TEAM)
            ),
            "invalid travel",
        )
        events.append((leg["at"] - leg["seconds"], leg["at"], leg))
    clock = 0
    place = "approach"
    spent = 4 * H
    for start, stamp, leg in sorted(events):
        require(start >= clock and stamp > start, "overlapping itinerary")
        clock = stamp
        if leg is None:
            pause = next(v for v in h["rests"] if v["from"] == start)
            require(place == pause["place"], "remote rest")
            spent = 0
        else:
            require(
                place == leg["from"]
                or (
                    place == "h6" and leg["from"] == "threshold" and clock >= h.get("leftShaft", 10**7) + 6000
                ),
                "teleport",
            )
            place = leg["to"]
            spent += leg["delta"]
            require(spent == leg["spent"] <= 8 * H, "unchecked march")
    if h.get("safe") is not None:
        require(
            place == "village"
            and any(
                "guide" in leg["roster"] and leg["to"] == "village" and leg["at"] == h["safe"]
                for leg in h["legs"]
            ),
            "unreturned guide",
        )
    return clock


def street(x):
    h = x["haul"]
    c = x["checkpoint"]
    t = h["street"]
    evening = t["when"] == "evening"
    require(
        t["when"] == x["q"]["street"]
        and t["at"] >= h["news"]["at"] + 12
        and t["at"] < t["end"] <= t["at"] + 240
        and len(t["gang"]) == 4
        and t["result"]["finished"],
        "unbound gang",
    )
    if evening:
        require(not h["rests"] or t["end"] <= h["rests"][0]["from"], "town battle during rest")
    else:
        require(h["rests"][0]["to"] <= t["at"], "ambush too soon")

    crew = t.get("survivors", PEOPLE)
    require(
        (bool(t["marched"]) == c["openH6"])
        or (t["marched"] and "survivors" in t and c["stop"] in ("trail-open", "approach-open", "pit-open")),
        "phantom party",
    )
    if t["marched"]:
        require(
            all(r[0] > 0 and not r[1] for i, r in zip(PEOPLE, t["fit"], strict=True) if i in crew)
            and t["leave"] >= t["end"] + int(not evening) * H,
            "unfit for return",
        )
        if not evening:
            require(
                all(
                    [i, t["leave"] - 6 * int(bool(t.get("handoff"))), "short-rest"] in h["restored"]
                    for i in crew
                ),
                "missing street recovery",
            )
    gone = sum(e["escaped"] for e in t["gang"])
    require(gone <= 1 and (not gone or sum(v["hp"] == 0 for v in t["gang"]) == 3), "too many escaped")
    order = [r for r in c["initiative"] if r["room"] == "village"]
    draws = [r for r in x["addressed"] if r[6] == "village" and r[9] == "initiative"]
    require(
        len(order) == 4
        and {v["who"] for v in order} == {"red-0", "red-1", "red-2", "red-3"}
        and all(
            v["type"] == "Redbrand Ruffian"
            and v["faces"] == order[0]["faces"]
            and v["source"] == "red-0"
            and not v["penalty"]
            for v in order
        )
        and Counter(r[8] for r in draws) == Counter([*PEOPLE, "red-0"])
        and order[0]["faces"] == [next(v[5] for v in draws if v[8] == "red-0")],
        "street initiative",
    )
    group.audit_initiative(
        {
            **x,
            "checkpoint": {**c, "initiative": [r for r in c["initiative"] if r["room"] != "village"]},
            "addressed": [e for e in x["addressed"] if e[6] != "village"],
        }
    )


def withdraw(x):
    h = x["haul"]
    retreat = h["retreat"]
    require(
        not any(r["type"] in ("contact", "breach", "presented") for r in x["log"]) and not x["delivered"],
        "entered an occupied room",
    )
    crew = retreat["base"].copy()
    require(len(retreat["down"]) <= len(retreat["fallingOrder"]), "extra descent")
    for j, leg in enumerate(retreat["down"]):
        who, depth = retreat["fallingOrder"][j]
        crew.append(who)
        require(
            leg["id"] == who
            and leg["depth"] == depth
            and leg["crew"] == crew
            and leg["at"] >= leg["before"] + leg["cost"]
            and leg["cost"]
            == (
                600
                if leg["result"] == "slow"
                else 6
                if leg["result"] == "fall"
                else (1 + int(depth < 15)) * 6
            ),
            "unpaid return",
        )
        die = roll(x["q"]["seed"], 20, "crag-deal", "shaft", "down", who, 1)
        (detail,) = [
            r for r in x["log"] if r["type"] == "shaft" and r["direction"] == "down" and r["who"] == who
        ]
        require(detail["die"] == die and detail["result"] == leg["result"], "wrong return check")
    if h.get("leftShaft"):
        require(
            len(retreat["down"]) == len(retreat["fallingOrder"])
            and h["received"] is not None
            and h["leftShaft"] >= retreat["at"] + 36
            and x["reason"] == "returned-without-hostage",
            "no physical exit",
        )
    else:
        require(x["reason"] == "below-open", "not at the foot")


def inspect(x, side, *, camp=False):
    c = x["checkpoint"]
    h = x["haul"]
    p = x["q"]
    rules = p["freight"]
    go = rules["order"] == "deliver"
    won = c["road"]["finished"] and not c["road"]["lost"]
    require(
        won == (c["clear"] is not None)
        and h["setup"] == rules
        and x["atEnd"] == 72 * H
        and not x["rankEligible"],
        "wrong formation",
    )
    require(
        [r[:3] for r in h["settled"]]
        == [["cargo", [75, 1], x["goals"][0]], ["guide", [25, 1], x["goals"][1]]],
        "objective changed",
    )
    require(h.get("expiry") == c.get("guidance", {}).get("until"), "wrong expiry")
    record_cargo(h, x["goals"][0])
    rest_and_travel(h, x, side)
    expected = (
        ["hand-over", "ask-barthen"]
        if go
        else ["tether"] + (["retrieve-oxen", "hand-over"] if h["received"] else [])
    )
    require([v["id"] for v in h["receipts"]] == (expected if won else []), "missing receipt")
    if go and won:
        require(
            h["news"]["at"] == h["receipts"][1]["at"]
            and h["news"]["missing"] == "Gundren"
            and h["received"] <= h["news"]["at"] - 60,
            "news before arrival",
        )
    if not won:
        require(
            x["goals"] == [None, None] and not h["rests"] and len(h["legs"]) == 1,
            "benefit after ambush failure",
        )
    require(
        x["delivered"] == (h.get("safe") is not None) and (not x["delivered"] or h["received"]),
        "false escort",
    )
    if h.get("retreat"):
        withdraw(x)
    if "street" in h:
        street(x)
    else:
        group.audit_initiative(x)
    require(not c["goers"], "duplicated runner")
    if c["bolted"]:
        if c["openH6"]:
            signals.verify_alarm(c, p["captive"]["signal"])
        require(c["alarm"]["post"] == c["fled"] + 6000, "premature runner")
        if c["alarm"]["kind"] == "chief":
            require(c["alarm"]["heard"] == c["alarm"]["post"] + 66, "lost warning")
    else:
        require("alarm" not in c, "free warning")
    if c["openH6"]:
        expected = (
            "report"
            if "heard" in c.get("alarm", {})
            else (
                "overdue"
                if rules["watch"] == "overdue"
                else "on-guard"
                if rules["watch"] == "alarm"
                else "routine"
            )
        )
        require(
            h["threat"] == expected and h["ready"] == c["arrival"]["body"] and h["h6"] < c["entered"],
            "incorrect threat",
        )
        if go:
            require(
                c["entered"] >= DAY and c["ready"]["at"] >= DAY and h["rests"][0]["place"] == "village",
                "free return",
            )
        else:
            if camp:
                require(
                    c["entered"] < DAY
                    and len(h["rests"]) == 1
                    and h["rests"][0]["place"] == "junction"
                    and h["rests"][0]["to"] <= h["h6"]
                    and h["rests"][0]["after"] == c["ready"]["body"],
                    "bad overnight camp",
                )
            else:
                require(
                    c["entered"] < DAY and not any(t["from"] < h["h6"] for t in h["rests"]), "early recovery"
                )
        if expected in ("on-guard", "overdue"):
            require(h["h6"] >= 17 * H, "premature assumptions")
        for t in x["log"]:
            if t["type"] == "breach":
                require(t["cues"]["warned"] == (expected != "routine"), "wrong watch")
        for e in x["steps"]:
            data = e[4] or {}
            if data.get("action") == "inner-entry":
                require(data["warned"] == (expected in ("report", "on-guard")), "unearned ambush")
    seed = p["seed"]

    def die(n, *args):
        return roll(seed, n, "1A-road", *args)

    times = Counter((t, i, k) for t, i, k, s, *_ in c["actions"] if s == "completion")
    base.interview(c, p["captive"], die, times)
    if "survivors" in h.get("street", {}):
        reduced(x, h["street"]["survivors"], die, times)
    elif c["openH6"]:
        base.trail(c, p["captive"], die, times)
    base.well_streams.check_draws(x, "event")
    base.geo.care_dice(x)
    detail, _ = base.geo.audit.inspect(x, side, "wagon")
    require(x["delivered"] == (detail["delivered"] == 1), "wrong receipt")
    return detail


def earlier(x, y):
    # At most one intervention. Do not select on post-intervention outcomes.
    # The retired two-cart controller took two extra dispatch actions
    # after securing the prisoner. Preserve the testimony and checks but
    # allow that real delay only when comparing the predecessor.
    a, b = x["checkpoint"], y["checkpoint"]

    def value(c, key):
        if key not in ("tracks", "location", "escort") or "haul" in x:
            return c.get(key)
        return {field: v for field, v in c.get(key, {}).items() if field not in ("at", "end")}

    require(
        all(
            value(a, k) == value(b, k)
            for k in ("capture", "guard", "clear", "flight", "bolted", "location", "escort", "tracks")
        ),
        "changed ambush",
    )
    require(
        [v for v in x["combat"] if v[0] == "road"] == [v for v in y["combat"] if v[0] == "road"],
        "changed combat",
    )


def continuation(x, y):
    require(
        x["q"] == y["q"]
        and x["log"][:-1] == y["log"][: len(x["log"]) - 1]
        and x["checkpoint"] == y["checkpoint"]
        and x["combat"] == y["combat"]
        and x["front"] == y["front"],
        "retroactive exit",
    )
    detail = y["haul"]["retreat"]
    require(
        detail["before"] == x["log"][-1]["group"]
        and detail["at"] == x["log"][-1]["time"]
        and detail["reason"] == x["reason"],
        "lost injury or extra turn",
    )


def reduced(x, crew, die, times):
    c = x["checkpoint"]
    street = x["haul"]["street"]
    require(
        crew and crew == [i for i, row in zip(PEOPLE, street["after"], strict=True) if not row[1]],
        "new companion",
    )
    arrived = c.get("openH6")
    for v in x["haul"]["legs"]:
        if v["at"] < street["end"]:
            continue
        require((set(v["roster"]) & set(PEOPLE)) <= set(crew), "transport of fallen adventurer")
    require(
        all(
            not any(v[1] == id and v[0] > street["end"] for v in x["haul"]["restored"])
            for id in PEOPLE
            if id not in crew
        ),
        "dead actor recovery",
    )
    if not street["marched"]:
        return
    require(all([id, "village"] in x["final"] for id in PEOPLE if id not in crew), "missing body")
    passed = street.get("handoff")
    owner = passed["to"] if passed else "rogue"
    if passed:
        require(
            passed["at"] == street["leave"]
            and passed["from"] == "rogue"
            and owner in crew
            and any(t[0] == passed["at"] and t[2:] == ["rogue", owner, "village"] for t in c["bladeMoves"]),
            "remote transfer",
        )
    if arrived:
        require(
            len(c["legs"]) == 3 and {t["to"] for t in c["legs"]} == {"snare", "pit", "threshold"},
            "missing approach",
        )
        require(
            "cleric" in crew
            or street["lamp"]["who"] in crew
            and street["lamp"]["at"] < c["entered"] < street["lamp"]["until"],
            "no light",
        )
        require(
            all(actor in crew for zone, actor, *_ in x["combat"] if zone == "h6" and actor in PEOPLE),
            "remote action",
        )
    for leg in c.get("legs", []):
        require(set(leg["roster"]) == set(crew) | BEARERS, "unexpected follower")
        z = leg["to"]
        if z == "threshold":
            continue
        v = c[z]
        require(
            v["id"] in crew
            and v["check"] == die(20, z, "notice")
            and v["at"] >= leg["at"] + 6
            and times[v["at"], v["id"], "road-search"] == 1,
            "absent scout",
        )
        detect = v["check"] + v["mod"] >= 15
        if not detect:
            require(v["save"] == die(20, z, "save"), "rerolled hazard")
        outcome = (
            "seen"
            if detect
            else "saved"
            if v["save"] + v["dex"] >= 10
            else "caught"
            if z == "snare"
            else "fall"
        )
        require(outcome == v["outcome"], "unearned avoidance")
        if outcome == "fall":
            require(
                c["fall"]["damage"] == die(6, z, "damage") and (not arrived or c["climb"] >= v["at"] + 12),
                "missed fall",
            )
    for k, m in enumerate(c.get("cuts", []), 1):
        require(
            owner in crew
            and owner != c["snare"]["id"]
            and len(set(m["lifted"])) == 2
            and set(m["lifted"]) <= (set(crew) | BEARERS) - {owner, c["snare"]["id"]}
            and m["d"] == die(20, "snare", "slash", k)
            and times[m["at"], owner, "road-cut"] == 1,
            "invalid rescue",
        )
        hit = m["d"] == 20 or m["d"] != 1 and m["d"] + m["mod"] >= 11
        damage = (
            m["mod"] + die(6, "snare", "cut", k) + (die(6, "snare", "crit", k) if m["d"] == 20 else 0)
            if hit
            else 0
        )
        require(m["damage"] == damage and (not damage or k == len(c["cuts"])), "unpaid cut")
    if arrived and c["snare"]["outcome"] == "caught":
        require(c["cuts"][-1]["damage"] >= 1 and c["released"] == c["cuts"][-1]["at"] + 12, "missing cord")
