"""Check each fork at the moment of departure, then inspect only the paid continuation."""

import json
from itertools import pairwise

from strength.adventure import grid_policy as grids
from strength.adventure import mouth_proof as calls
from strength.adventure import responder_chamber as moves
from strength.adventure import turn_road_review as day
from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest

CLOCK = 72 * 3600
IDS = ("wizard", "cleric", "warlock", "rogue")


def select(log, key):
    return [t for t in log if t["type"] == key]


def event(log, key):
    row = select(log, key)
    require(len(row) <= 1, "repeated " + key)
    return row[0] if row else None


def before(v, base, x, plan):
    log = x["trace"]
    start = event(log, "fork")
    require(
        start and start["time"] == int(v["ready"]) == base["rest"][-1][2], "lost start"
    )
    require(
        x["q"] == base["q"] | {"fork": plan}
        and not x["rankEligible"]
        and x["receipts"] == base["receipts"]
        and start["receipt"] == x["cargo"] == base["cargo"]
        and 0 < x["cargo"] < start["time"],
        "lost receipt",
    )
    prefix = log[: log.index(start)]
    require(
        prefix == base["trace"][:-1]
        and x["turnLedger"][: len(base["turnLedger"])] == base["turnLedger"]
        and x["roomLog"][: len(base["roomLog"])] == base["roomLog"]
        and x["cost"][: len(base["cost"])] == base["cost"]
        and all(
            x[k] == base[k]
            for k in (
                "roadFacts",
                "road",
                "h6last",
                "look",
                "contact",
                "meeting",
                "survey",
                "obstacles",
            )
        ),
        "changed encounter before second visit",
    )
    count = int(v["capable"])
    require(
        x["legs"][: start["legs"]] == base["legs"][:-1]
        and start["above"] == base["chiefState"]
        and x["rest"] == base["rest"]
        and start["camps"] == len(base["rest"])
        and start["lastDawn"] == base["rest"][-1][1] + 28800
        and start["body"] == base["rest"][-1][4] == json.loads(v["remaining"])
        and start["stock"] == json.loads(v["stock"])
        and start["v"]
        == {
            "alreadyPaid": True,
            "accepted": True,
            "capable": count,
            "restHere": True,
            "now": start["time"],
            "deadline": CLOCK,
            "march": 0,
        },
        "unearned recovery",
    )
    require(
        start["time"] + 26400 < CLOCK
        and start["time"] < x["cut"] <= CLOCK
        and sum(h[0] > 0 and not h[1] for h in start["body"]) == count
        and count in (3, 4),
        "no time or crew",
    )
    after = log[len(prefix) + 1 :]
    require(
        after[-1]["type"] == "finish"
        and after[-1]["time"] == x["cut"]
        and all(a["time"] <= b["time"] for a, b in pairwise(log)),
        "bad clock",
    )
    return start, after


def facts(v, base, x, plan, start, log):
    memory = event(log, "upper-memory")
    order = event(log, "guard-return")
    opening = event(base["trace"], "rim-decision")["study"]
    strikes = select(base["chiefState"]["calls"], "strike")
    spotted = opening["found"]
    seen = "Klarg" in spotted or any(z["guard"] == "Klarg" for z in strikes)
    require(
        memory["seen"] == spotted
        and memory["hits"] == [[z["guard"], z["hit"]] for z in strikes]
        and memory["direct"] == order["alarm"] == seen
        and order["picket"] == bool(plan.get("picket")),
        "unearned warning",
    )
    before = start["posts"]
    after = order["after"]
    require(
        before["den"] == after["den"]
        and before["sentries"] == after["sentries"]
        and before["snake"] == after["snake"] == 0
        and before["bridge"] == after["bridge"]
        and [t | {"at": None} for t in before["enemies"]]
        == [t | {"at": None} for t in after["enemies"]],
        "forgotten guard",
    )
    require(
        order["old"] == start["above"]["exit"]["at"]
        and start["time"] >= order["old"] + order["elapsed"]
        and order["elapsed"] == sum(z["seconds"] for z in order["posts"]),
        "impossible return",
    )
    arrival = event(log, "arrive-again")
    relay = select(log, "guard-report")
    eligible = bool(plan.get("relay")) and "guard-a" in spotted
    require(bool(relay) == eligible, "false messenger")
    if eligible:
        checkpoint = start["time"]
        path = ("h8", "h7", "h6", "h6", "h7", "h8")
        for i, (r, delay) in enumerate(zip(relay, [30, 24, 6, 24, 30], strict=True)):
            checkpoint += delay
            require(
                r["step"] == i
                and r["time"] == checkpoint
                and r["elapsed"] == delay
                and r["who"] == "guard-a"
                and (r["from"], r["to"]) == path[i : i + 2]
                and r["spoken"] == (i >= 2),
                "missing report step",
            )
        require(checkpoint < arrival["time"], "guard absent at contact")
    talk = event(log, "yeemik")
    choice = event(log, "second-choice")
    require(shifted(x, base) or plan.get("direct"), "entered H6 through closed route")
    if talk:
        require(
            not plan.get("direct")
            and talk["now"]
            == talk["time"]
            == choice["time"] - 6 * int(bool(event(log, "renew")))
            and talk["time"] >= arrival["time"] + 12,
            "instant meeting",
        )
        report = "visitor" if plan.get("told") else "eyewitness" if eligible else "none"
        own = any(z["guard"] == "guard-a" and z["hit"] for z in strikes)
        view = talk["view"]
        fit = sum(
            2 * b[0] > h[0] for b, h in zip(choice["group"], start["body"], strict=True)
        )
        stands = sum(b[0] > 0 for b in choice["group"])
        loss = base["trace"][0]["signs"]["seenLosses"]
        missing = False
        extra = {}
        if int(v["capable"]) == 3:
            present = event(log, "presence")
            earlier = select(base["trace"], "leg")[0]["ids"]
            here = [
                name for name, b in zip(IDS, choice["group"], strict=True) if b[0] > 0
            ]
            missing = bool(set(earlier) - set(here))
            require(
                present["back"] == here
                and present["priorCrew"] == earlier
                and present["absent"] == [h for h in earlier if h not in here],
                "guessed loss",
            )
            extra = {"missing": missing, "cautious": bool(plan.get("cautious"))}
        require(
            view
            == {
                **extra,
                "leader": True,
                "prisoner": True,
                "aim": True,
                "standing": stands,
                "fit": fit,
                "earlierLosses": loss,
                "report": report,
                "injury": bool(eligible and own),
                "proof": False,
            },
            "leaked information or missing witness",
        )
        expect = (
            "hold"
            if not fit or stands < 2
            else "hesitant"
            if (
                missing
                and (plan.get("cautious") or report != "none")
                or loss < 2
                or stands < 3
                or fit < 2
                or report != "none"
                and fit < 3
                or view["injury"]
                and fit < stands
            )
            else "continue"
        )
        require(talk["offer"] == expect, "wrong response")
        check = event(log, "renew")
        require(bool(check) == (expect == "hesitant"), "unearned request")
        if check:
            faces = [
                roll(order["newSeed"], 20, "fork-request", check["id"], j)
                for j in range(2)
            ]
            require(
                check["faces"] == faces
                and check["ok"] == (min(faces) + check["mod"] >= 15),
                "influence",
            )
            expect = "continue" if check["ok"] else "hold"
        require(choice["view"]["word"] == expect, "invented permission")
    else:
        require(plan.get("direct") or choice is None, "meeting not held")
    if choice:
        state = choice["view"]
        require(
            state["seconds"] == CLOCK - choice["time"]
            and state.get("route") == plan.get("path")
            and (state["word"] == "unasked") == bool(plan.get("direct")),
            "hidden travel state",
        )
        quitNow = (
            state["people"] < 3
            or state["fit"] < 2
            or not state["healer"]
            and state["fit"] < 3
            or state["seconds"] <= 20400
        )
        if (
            int(v["capable"]) == 3
            and state["word"] == "hold"
            and not plan.get("insist")
        ):
            quitNow = True
        require(
            choice["route"]
            == (
                "home"
                if quitNow
                else "stairs"
                if state["word"] == "continue" and plan.get("path") == "stairs"
                else "shaft"
            ),
            "wrong decision",
        )
    return order["newSeed"]


def shifted(x, base):
    expected = base["westHistory"] + [base["west"]]
    if (e := event(x["trace"], "west-care")) and e["rescue"] == "retry":
        return x["westHistory"][:-1] == expected
    return x["westHistory"] == expected


def travel(v, base, x, start, log):
    route = x["legs"][start["legs"] :]
    require(
        route
        and route[0]["from"] == "junction"
        and route[0]["to"] == "threshold"
        and route[0]["seconds"] == 6000,
        "no paid visit",
    )
    spent = 0
    last = start["time"]
    for t in route:
        require(
            t["at"] >= last + t["seconds"]
            and len(set(t["roster"])) == len(t["roster"]),
            "overlapping legs",
        )
        last = t["at"]
        cost = {
            ("threshold", "junction"): 6000,
            ("junction", "village"): 14400,
            ("junction", "threshold"): 6000,
        }.get((t["from"], t["to"]), 0)
        if cost:
            require(cost == t["seconds"], "wrong walking time")
        spent += cost
        require(
            t["delta"] == cost and spent == t["spent"] <= 28800, "wrong movement debit"
        )
    require(
        sum(t["to"] == "threshold" and t["from"] == "junction" for t in route) == 1
        and all(t["to"] != "village" for t in route[:-1]),
        "double visit",
    )
    if shifted(x, base):
        old = base["west"]
        for new in (x["westHistory"] + [x["west"]])[len(base["westHistory"]) + 1 :]:
            require(
                new["visit"] == old["visit"] + 1
                and new["at"] >= route[0]["at"]
                and not new["snake"]
                and new["guard"] == old["remainingGuard"]
                and (not old["debris"] or new["debris"])
                and new["carrier"] in IDS,
                "missing bridge history",
            )
            if new.get("surge"):
                require(
                    new["receipt"]["at"] < new["weaken"] < new["surge"]
                    and (
                        x["q"]["fork"].get("pool")
                        or not (old.get("surge") or old["earlier"])
                    ),
                    "free flood",
                )
            old = new
    else:
        require(base["west"] == x["west"], "changed western approach")
    bridge = event(log, "bridge-guard")
    crossings = select(log, "leg")
    for t in crossings:
        require(
            t["cost"] == (12 if {t["from"], t["to"]} == {"h7", "h8"} else 24),
            "interior travel",
        )
    toPools = next(
        (t for t in crossings if t["to"] == "h7" and t["from"] == "h6"), None
    )
    if toPools:
        require(bool(bridge) == bool(x["west"]["remainingGuard"]), "lost lookout")
        if bridge:
            require(
                bridge["hp"] == x["west"]["remainingGuard"]
                and bridge["time"] <= toPools["time"]
                and bridge["time"] >= event(log, "second-choice")["time"] + 18,
                "undue bridge arrival",
            )
    midpoint = event(log, "twin-choice")
    if midpoint:
        u = midpoint["view"]
        can = (
            u["people"] >= 3
            and u["fit"] >= 2
            and (u["healer"] or u["fit"] >= 3)
            and u["seconds"] >= 20400
        )
        require(
            u["exitOpen"]
            and (midpoint["order"] == "press")
            == bool(can or x["q"]["fork"].get("insist")),
            "ignored casualties",
        )
        if midpoint["order"] == "leave":
            require(
                not any(t["to"] == "h8" for t in crossings),
                "continued after withdrawal",
            )
    prize = event(log, "presented")
    proof = event(log, "evidence")
    payment = event(log, "ransom")
    receipt = event(log, "proof-return")
    if prize:
        require(
            proof
            and receipt
            and receipt["view"]["proof"]
            and receipt["answer"] == "ransom"
            and proof["time"] < receipt["time"] < prize["time"]
            and any(t["id"] == "Klarg" and t["hp"] == 0 for t in x["posts"]["enemies"]),
            "unearned trophy",
        )
    if payment:
        loot = event(log, "chest")
        require(
            prize
            and loot
            and loot["time"] < prize["time"] < payment["time"]
            and loot["statue"] == 40
            and payment["requested"] == 4000
            and payment["statue"]
            and payment["coins"] == 0
            and payment["left"] == 3200
            and payment["accepted"],
            "unpaid ransom",
        )
    guide = x["guide"]
    if x["delivered"]:
        haul = [t for t in route if "guide" in t["roster"]]
        require(
            payment
            and payment["time"] <= guide["rescuedAt"] < x["cut"]
            and not guide["bound"]
            and not guide["dead"]
            and guide["at"] == "village"
            and [t["to"] for t in haul] == ["threshold", "junction", "village"]
            and haul[-1]["at"] == x["cut"]
            and spent == 26400,
            "insufficient escort",
        )
        if guide["transport"] == "litter":
            require(
                all({"bearer1", "bearer2"} <= set(t["roster"]) for t in haul),
                "unpaid bearers",
            )
    require(
        (x["objectives"][1][2] is True) == x["delivered"]
        and x["objectives"][0][2] is True,
        "different score",
    )
    life = day.previous.book.day.status(x)
    require(
        len(life) == 4
        and sum(i == "V" for i in life) + life.count("D") + life.count("?") == 4,
        "missing survivor",
    )
    if "V" in life:
        require(
            route[-1]["to"] == "village"
            and route[-1]["spent"] == 26400
            and all(
                IDS[i] in route[-1]["roster"] for i, h in enumerate(life) if h == "V"
            ),
            "inherited return",
        )
    return life


def dice(v, base, x, plan, start, log, seed):
    require(
        seed == roll(int(v["seed"]), 2147483647, "1A", "fork-visit", plan["repeat"]),
        "wrong random stream",
    )
    for t in select(log, "shaft"):
        address = (t["direction"], t["who"], t["attempt"])
        die = roll(seed, 20, "crag-deal", "shaft", *address)
        total = die + t["bonus"]
        state = "advance" if total >= 10 else "fall" if total <= 5 else "slow"
        require(
            die == t["die"]
            and t["result"] == state
            and t["damage"]
            == (roll(seed, 6, "crag-deal", "fall", *address) if state == "fall" else 0),
            "unpaid second climb",
        )
    memo = {}
    for at, z in x["probe"]:
        if at <= start["time"]:
            continue
        who = z["id"]
        room = z["room"]
        kind = (
            "goblin"
            if who
            in ("courier", "pool-a", "pool-b", "guard-a", "guard-b", "bridge-watch")
            else "wolf"
            if who.startswith("pool-wolf")
            else who
        )
        n = memo.setdefault((room, kind, z["disadvantage"]), who)
        rnd = 0 if who in IDS else 1
        require(
            z["round"] == rnd
            and z["faces"]
            == [
                roll(seed, 20, "den", room, rnd, "initiative", n, i)
                for i in range(1 + int(z["disadvantage"]))
            ],
            "initiative rolled twice",
        )
    contacts = select(log, "contact")
    groups = [
        t
        for at, t in x["roomLog"]
        if at > start["time"] and t["action"] == "inner-entry"
    ]
    require(
        [t["room"] for t in groups] == [t["room"] for t in contacts]
        and len(groups) <= 2,
        "additional encounter",
    )
    for g in groups:
        listed = set(g["active"])
        require(len(listed) == len(g["active"]), "duplicated combatant")
        if g["room"] == "h7":
            require(
                ("bridge-watch" in listed) == bool(event(log, "bridge-guard")),
                "missing lookout",
            )
        else:
            require(
                g["warned"] and ("courier" in listed) == bool(event(log, "warning")),
                "warning or runner",
            )
    if event(log, "breach"):
        state = x["chiefState"]
        for t in state["calls"]:
            if t["type"] == "heard":
                calls.audience({"seed": seed}, t, x["q"]["handcall"])
    source = x["trace"][-1]["stock"]
    for k, prior in start["stock"].items():
        require(0 <= source[k] <= prior, "free ammunition or kit")
    return groups


def physical(mode, key, game):
    if game is None:
        return
    v, x, log, tiles = game
    check = grids.consistent
    orders = event(log, "guard-return")
    for p in orders["posts"]:
        path = p["steps"]
        check(
            p["start"] == path[0]
            and path[-1] == p["to"]
            and p["seconds"] >= 6
            and p["paid"] <= p["speed"] * (p["seconds"] // 6)
            and [23, 13] not in path[1:],
            "invalid guard path",
        )
        moves.path_check(
            mode,
            tiles["h8"],
            [{"action": "inner-move", "path": path, "feet": p["paid"], "budget": 120}],
        )
    for a in ("h7", "h8"):
        room = [z for at, z in x["roomLog"] if at > int(v["ready"]) and z["room"] == a]
        moves.path_check(mode, tiles[a], room)
        for z in room:
            if z["action"] == "inner-entry":
                check(
                    len(set(map(tuple, z["arrivals"]))) == 4
                    and set(map(tuple, z["arrivals"])) <= tiles[a],
                    "deployment",
                )
            if z["action"] == "emerge":
                scene = next(s for s in reversed(x["turnLedger"]) if s["name"] == a)
                paid = any(
                    t["rd"] == z["round"] and [z["id"], "Dash"] in t["actions"]
                    for t in scene["turns"]
                )
                require(
                    not paid
                    or z["dashed"]
                    or z["id"] == "rogue"
                    and int(v["level"]) >= 2,
                    "missing bonus",
                )
                check(
                    z["feet"] + z["rise"] <= z["speed"] * (1 + int(paid))
                    and z["position"] == z["path"][-1],
                    "unpaid deployment",
                )
    if event(log, "breach"):
        for t in x["chiefState"]["calls"]:
            if t["type"] == "heard":
                check(
                    t["horizontal"]
                    == calls.earlier.length(mode, calls.earlier.MOUTH, t["xy"]),
                    "wrong sound distance",
                )
            if t["type"] in ("lower", "landing"):
                occupied = [g["depth"] for g in t["after"] if g["stage"] == "shaft"]
                check(
                    len(occupied) == len(set(occupied))
                    and set(occupied) <= {5, 10, 15, 20, 25},
                    "occupied shaft",
                )
    if m := event(log, "rim-decision"):
        info = m["study"]
        for t in info["checks"]:
            p = t["at"]
            check(
                t["distance"] == calls.earlier.length(mode, calls.earlier.MOUTH, p)
                and t["radius"] == calls.earlier.length(mode, calls.earlier.FIRE, p)
                and t["line"]
                == calls.earlier.sight(tiles["h8"], calls.earlier.MOUTH, tuple(p)),
                "invalid view",
            )


def summary(v, base, x, plan, arm):
    start, log = before(v, base, x, plan)
    new = facts(v, base, x, plan, start, log)
    life = travel(v, base, x, start, log)
    scenes = dice(v, base, x, plan, start, log, new)
    talk = event(log, "yeemik") or {}
    h6 = talk.get("view", {})
    memory = event(log, "upper-memory")
    plan2 = event(log, "second-choice") or {}
    midway = event(log, "twin-choice") or {}
    observation = event(log, "rim-decision")
    paid = x["cost"][len(base["cost"]) :]
    result = x["trace"][-1]["stock"]
    boss = next(g for g in x["posts"]["enemies"] if g["id"] == "Klarg")
    payment = event(log, "ransom")
    groups = select(log, "exchange")
    require(len(groups) == len(scenes), "lost encounter")
    if talk:
        require(
            talk["view"]["leader"]
            and "proof" not in {z["type"] for z in log if z["time"] < talk["time"]},
            "early proof",
        )
    require(
        x["guide"]["dead"] + int(x["delivered"]) + int(x["objectives"][1][2] is None)
        <= 1,
        "ambiguous hostage",
    )
    duty = {k: v[k] for k in ("leaf", "level", "grid", "seed", "side", "face", "mode")}
    stats = {
        "trial": arm,
        "copy": plan["repeat"],
        "secondSeed": new,
        "fork": start["time"],
        "cut": x["cut"],
        "end": x["parley"],
        "seen": int(memory["direct"]),
        "struck": int(any(a == "Klarg" for a, b in memory["hits"])),
        "eye": int("guard-a" in memory["seen"]),
        "guard": len(select(log, "guard-report")) // 5,
        "met": int(bool(talk)),
        "report": h6.get("report", ""),
        "speaker": talk.get("who", ""),
        "standing": h6.get("standing", ""),
        "fit": h6.get("fit", ""),
        "response": talk.get("offer", ""),
        "departed": len(select(base["trace"], "leg")[0]["ids"]),
        "missing": int(h6["missing"]) if "missing" in h6 else -1,
        "assent": plan2.get("view", {}).get("word", ""),
        "request": int(bool(event(log, "renew"))),
        "route": plan2.get("route", ""),
        "decision": midway.get("order", ""),
        "reachedBridge": int(bool(event(log, "bridge-guard"))),
        "messenger": int(bool(event(log, "warning"))),
        "west": int(shifted(x, base)),
        "flood": int(
            shifted(x, base)
            and any(
                w.get("surge")
                for w in (x["westHistory"] + [x["west"]])[
                    len(base["westHistory"]) + 1 :
                ]
            )
        ),
        "fall": int(
            shifted(x, base)
            and any(
                t["kind"] == "collapse"
                for w in (x["westHistory"] + [x["west"]])[
                    len(base["westHistory"]) + 1 :
                ]
                for t in w["log"]
            )
        ),
        "pools": int(any(z["room"] == "h7" for z in scenes)),
        "summit": int(any(z["room"] == "h8" for z in scenes)),
        "stopped": int(midway.get("order") == "leave"),
        "repelled": int(
            x["parley"] in ("returned-from-base", "returned-without-hostage")
        ),
        "found": int(bool(observation and observation["study"]["found"])),
        "killed": int(not boss["hp"]),
        "escaped": int(bool(x["chiefState"]["escaped"])),
        "evidence": int(bool(event(log, "evidence"))),
        "presented": int(bool(event(log, "presented"))),
        "ransom": int(bool(payment and payment["accepted"])),
        "released": int(x["guide"]["rescuedAt"] is not None),
        "escort": x["guide"]["transport"] or "",
        "cargo": 1,
        "hostage": int(x["delivered"]),
        "openHostage": int(x["objectives"][1][2] is None),
        "life": life,
        "safe": life.count("V"),
        "dead": life.count("D"),
        "unknown": life.count("?"),
        "selfSafe": int(life[0] == "V"),
        "othersSafe": life[1:].count("V"),
        "slots": sum(t[3] > 0 for t in paid),
        "kit": start["stock"]["kit"] - result["kit"],
        "arrows": sum(
            start["stock"].get(k, 0) - result.get(k, 0) for k in ("arrows", "reserve")
        ),
        "stamp": digest(x),
    }
    require(
        stats["hostage"]
        <= stats["released"]
        <= stats["ransom"]
        <= stats["presented"]
        <= stats["evidence"]
        <= stats["killed"],
        "unpaid objective",
    )
    return duty | stats, start, log


def snapshot(base, x, start, log):
    # Store observations for a reader without copying source material.
    keep = {
        "upper-memory",
        "guard-return",
        "guard-report",
        "west-care",
        "west-delay",
        "presence",
        "arrive-again",
        "yeemik",
        "second-choice",
        "twin-choice",
        "renew",
        "leg",
        "bridge-guard",
        "warning",
        "evidence",
        "proof-return",
        "presented",
        "ransom",
        "stand-up",
        "chest",
        "shaft",
        "back-foot",
        "second-listen",
        "foot-arrival",
        "recovered-bag",
        "return-guard",
        "to-kennel",
    }
    return {
        "start": {
            k: start[k]
            for k in ("body", "stock", "receipt", "lastDawn", "legs", "steel", "posts")
        },
        "actions": [t for t in log if t["type"] in keep],
        "battles": [
            [z["time"], z["room"], z["type"], z["group"], z["stock"]]
            for z in log
            if z["type"] in ("contact", "exchange")
        ],
        "initiative": [t for t in x["probe"] if t[0] > start["time"]],
        "legs": x["legs"][start["legs"] :],
        "payments": x["cost"][len(base["cost"]) :],
        "guide": x["guide"],
        "last": day.previous.book.day.mark(x, "last"),
        "horizon": day.previous.book.day.mark(x, "horizon"),
    }


def matched(results):
    # No basis to use a different die when the party merely volunteers an account.
    if "relay-1" not in results:
        return
    original = results["confirm-1"]
    for k in ("tell-1", "relay-1"):
        report = results[k]
        if select(report["trace"], "renew") or select(original["trace"], "renew"):
            continue
        require(
            all(
                original[name] == report[name]
                for name in (
                    "cost",
                    "legs",
                    "rest",
                    "guide",
                    "turnLedger",
                    "receipts",
                    "crew",
                    "chiefState",
                    "parley",
                    "cut",
                    "objectives",
                )
            ),
            "activation-only difference changed a roll",
        )
    for name, v in results.items():
        if not name.startswith("stairs-"):
            continue
        branch = results[name.replace("stairs", "press")]
        moment = event(v["trace"], "twin-choice")
        if moment:
            require(
                branch["trace"][: v["trace"].index(moment)]
                == v["trace"][: v["trace"].index(moment)]
                and event(branch["trace"], "twin-choice")["view"] == moment["view"],
                "earlier tactical divergence",
            )
        if not moment or moment["order"] == "press":
            require(
                all(branch[k] == v[k] for k in v if k != "q"),
                "unexpected final chamber change",
            )
