"""Audit 1A travel, purchases and recovery independently of the JS controller."""

from collections import Counter
from itertools import pairwise

from . import return_records as prior
from . import return_verify as checks
from . import town_loss as market
from .chain_catalog import require
from .cordon_grants import roll

day = prior.day
H = day.H
crew = day.PEOPLE


def open_at(s):
    return (s + 7 * H) % (24 * H) <= 13 * H - 600


def entry(x, probe):
    q = x["q"]
    require(
        not x["rankEligible"]
        and q["route"] == "deliver"
        and not q["driver"]
        and not x.get("meeting")
        and not x.get("start"),
        "different order",
    )
    require(
        x["road"]["finished"]
        and x["road"]["lost"] != probe["won"]
        and prior.v.address(x) == prior.v.address(probe),
        "changed ambush",
    )
    require(
        x["cut"] == day.mark(x, "last")["at"] <= day.END == day.mark(x, "horizon")["at"]
        and all(a["at"] <= b["at"] for a, b in pairwise(x["marks"]))
        and all(
            m["marchTime"] <= 8 * H and [a[0] for a in m["people"]] == list(crew)
            for m in x["marks"]
        ),
        "clock",
    )
    for i, t in enumerate(x["crew"]):
        a = day.mark(x, "last")["body"][i]
        require(
            t == [crew[i], a[0], a[1], a[3], a[4]]
            and (not a[1] or day.mark(x, "horizon")["body"][i][1]),
            "revived casualty",
        )
    require(
        all(
            t["spent"] <= 8 * H
            and len(set(t["roster"])) == len(t["roster"])
            and t["at"] <= x["cut"]
            for t in x["legs"]
        ),
        "bad leg",
    )
    first, back = x["legs"][1:3]
    require(
        first["from"] == back["to"] == "junction"
        and first["to"] == back["from"] == "village"
        and set(crew) <= set(first["roster"])
        and set(crew) <= set(back["roster"])
        and first["delta"] == back["delta"] == 4 * H
        and first["seconds"] >= 4 * H
        and back["seconds"] >= 4 * H
        and back["driver"] is None
        and "supply-wagon" not in back["roster"],
        "return path",
    )
    place, start, finish, _, ready = x["rest"][0]
    require(
        place == "village"
        and first["at"] < x["news"]["at"] <= start
        and start >= 12 * H
        and finish == start + 8 * H
        and back["at"] - back["seconds"] >= finish
        and all(t[0] > 0 and not t[1] for t in ready),
        "camp",
    )
    require(
        x["objectives"][0][:2] == ["cargo", [75, 1]]
        and x["objectives"][1][:2] == ["guide", [25, 1]]
        and bool(x["cargo"]) == (x["objectives"][0][2] is True)
        and x["delivered"]
        == (x["objectives"][1][2] is True)
        == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "weight or receipt",
    )
    if x["delivered"]:
        last = x["legs"][-1]
        require(
            "guide" in last["roster"]
            and last["to"] == "village"
            and "V" in day.status(x)
            and x["h6"] <= x["guide"]["rescuedAt"] <= last["at"] <= day.END,
            "false handover",
        )
    if x["contact"]:
        require(
            x["look"]["crew"] == list(crew)
            and x["contact"]["at"] >= back["at"] + 6000
            and not any(o and o["outcome"] == "bypass" for o in x["obstacles"]),
            "lost travel or old escort",
        )
    if x["h6"]:
        w = x["west"]
        require(
            w["done"] and w["done"] <= x["h6"] and set(w["passed"]) == set(crew),
            "skipped ledge",
        )
    if probe["won"]:
        checks.old.tail(x, "day", 0)
        trade(x, probe)
    else:
        after_loss(x, probe)


def trade(x, probe):
    accounts = x["town"]
    sales = [t for t in x["receipts"] if t["id"] == "hand-over"]
    require(
        len(sales) == 1
        and sales[0]["at"] == accounts["issued"] == x["cargo"]
        and x["cargo"] + 60 == x["news"]["at"],
        "sale or news",
    )
    require(
        accounts["available"] == 4000
        and accounts["balance"] == 4000 - accounts["cp"] >= 0,
        "unearned wages",
    )
    before = day.mark(x, "before-choice")
    delayed = any(m["label"] == "pause" for m in x["marks"])
    v = probe["rested" if delayed else "pre"]
    require(
        before["at"] - v["at"] in ((0,) if delayed else (0, 6))
        and all(
            [m["hp"], False, m["hd"], m["slots"]] == p[:4]
            for m, p in zip(v["members"], before["body"], strict=True)
        ),
        "reversed decision",
    )
    if delayed:
        tether, get = x["receipts"][:2]
        require(
            tether["id"] == "tether"
            and get["id"] == "retrieve-oxen"
            and tether["at"] == day.mark(x, "pause")["at"] <= before["at"] - 3600
            and get["at"] >= before["at"] + 120
            and x["legs"][1]["at"] >= get["at"] + 4 * H,
            "short rest not paid",
        )
    units = accounts["units"]
    require(
        accounts["cp"] == 100 * len(units)
        and len({u["name"] for u in units}) == len(units),
        "wrong ammunition invoice",
    )
    if units:
        require(
            accounts["paid"] == accounts["start"] + 600 <= x["rest"][0][1]
            and x["news"]["at"] <= accounts["start"]
            and open_at(accounts["start"]),
            "shop hours",
        )
    else:
        require(accounts["paid"] is None, "empty purchase")
    for u in units:
        require(
            0
            <= u["before"]
            == before["stock"][u["name"]]
            == u["leftAtShop"]
            < u["bought"]
            == 20,
            "ammunition from rest",
        )
        require(
            (u["holder"], u["pack"])
            == {"arrows": ("rogue", "Arrows (20)"), "reserve": ("wizard", "ref-ammo")}[
                u["name"]
            ],
            "wrong quiver",
        )
        if x["contact"]:
            require(day.mark(x, "bank")["stock"][u["name"]] == 20, "unloaded")


def account(x):
    q = x["q"]
    purchase = x["purchase"]
    l = x["loss"]
    require(q["refit"] == market.stance(q["refit"]["arm"]), "new credit terms")
    limit = q["refit"]["limit"]
    require(
        purchase["wallet"] + purchase["cost"] == limit
        and purchase["wallet"] >= 0
        and purchase["debtCp"] == purchase["cost"] <= limit,
        "unsupported credit",
    )
    kept = {u["id"]: u["holder"] for u in l["kept"]}
    missing = {u["id"] for u in l["sealed"]}
    require(
        not (missing & kept.keys())
        and not any(not h for h in kept.values())
        and (q["refit"]["theft"] == "loose" or not kept)
        and not (
            {
                "spellbook",
                "cleric-pouch",
                "wizard-pouch",
                "warlock-pouch",
                "Healer's Kit",
            }
            & kept.keys()
        ),
        "kept sealed tools",
    )
    items = {}
    prices = market.prices()
    due = purchase["at"]
    paid = 0
    for t in purchase["orders"]:
        require(
            t["from"] >= due + 300
            and t["to"] == t["from"] + 600
            and open_at(t["from"]),
            "after hours",
        )
        total = 0
        for a in t["items"]:
            price = a["cp"]
            require(
                a["code"] == "replacement/" + a["id"]
                and a["id"] not in kept
                and a["id"] not in items
                and a["owner"] in crew
                and a["shop"] == t["seller"],
                "duplicate gear",
            )
            if a["name"] == "steel":
                require(a["id"] == "priest-fire-steel" and not price, "unpaid steel")
            else:
                require(
                    price == prices[a["name"]]["cp"]
                    and a["source"] == prices[a["name"]]["source"],
                    "bad price",
                )
            weapons = {"Dagger", "Sickle", "Shortbow", "Shield", "Leather Armor"}
            require(
                (a["name"] in weapons) == (t["seller"] == "linene")
                and (t["seller"] == "linene" or price <= 2500),
                "wrong vendor",
            )
            total += price
            items[a["id"]] = a
        require(
            total == t["price"] == t["before"] - t["after"]
            and t["before"] == limit - paid
            and t["after"] >= 0,
            "overdraw",
        )
        paid += total
        due = t["to"]
    require(
        paid == purchase["cost"] and due <= purchase["done"] <= x["rest"][0][1],
        "unpaid order",
    )
    if "priest-fire-steel" in items:
        require("cleric-tinderbox" in items, "unmatched tinderbox")
    for i, a in enumerate(purchase["gear"]):
        owner = a["id"]
        expected = {name for name, who in kept.items() if who == owner} | {
            u["code"] for u in items.values() if u["owner"] == owner
        }
        require(
            owner == crew[i]
            and expected == set(a["items"])
            and len(a["items"]) == len(expected),
            "undeclared property",
        )
        armor = owner + "-armor"
        shield = owner == "cleric" and ("Shield" in kept or "Shield" in items)
        if armor not in kept:
            require(
                a["ac"] == 10 + a["dex"] + int(armor in items) + 2 * int(shield),
                "naked AC",
            )
        if x["contact"]:
            hero = next(m for m in x["contact"]["party"] if m["id"] == owner)
            require(hero["ac"] == a["ac"], "equipment lost on approach")
    return items


def reference(x):
    seen = Counter()
    for a in x.get("refDice", []):
        loc = a["scope"]
        require(loc in ("rest", "rest/h6", "rest/trail-camp"), "unbound short rest")
        seen[loc] += 1
        expected = roll(
            x["q"]["seed"], 8, "one-a", loc, 0, "wizard", "short", "", 0, 8, seen[loc]
        )
        require(
            a["die"] == expected
            and a["old"] == a["hd"] + 1
            and a["hd"] >= 0
            and a["before"] > 0
            and a["before"] + 2 < a["max"]
            and a["hp"]
            == min(a["max"], a["before"] + max(1, a["modifier"] + expected)),
            "unpaid hit die",
        )


def awakening(x):
    l = x["loss"]
    rolled = l["recoveries"]
    require(
        len(rolled) == len({m["receipt"] for m in rolled}) == 4
        and {m["id"] for m in rolled} == set(crew),
        "missing rest",
    )
    after = day.mark(x, "recovered")
    for u in rolled:
        who = u["id"]
        i = crew.index(who)
        a, b = u["before"], u["after"]
        require(
            a == l["crew"][i]
            and b == after["body"][i]
            and a[0] == 1 < b[0]
            and not b[1]
            and 0 <= b[2] < a[2]
            and l["falls"][i] == u["from"]
            and u["to"] == u["from"] + H <= l["ready"],
            "timer release",
        )
        if i == 0:
            if a[3]:
                require(b[3] == a[3], "unconscious study")
            else:
                tests = [
                    t
                    for t in x["refDice"]
                    if t["at"] == u["to"] and t["scope"] == "rest"
                ]
                require(
                    tests
                    and tests[0]["before"] == 1
                    and tests[-1]["hp"] == b[0]
                    and len(tests) == a[2] - b[2],
                    "unconfirmed control recovery",
                )
    require(
        max(u["to"] for u in rolled) <= l["ready"] < max(u["to"] for u in rolled) + 6,
        "early party",
    )


def after_loss(x, probe):
    reference(x)
    awakening(x)
    l = x["loss"]
    first = x["legs"][1]
    require(not x["cargo"] and not x.get("town"), "robbery payment")
    require(
        all(s["id"] != "hand-over" for s in x["receipts"])
        and not set(first["roster"]) & {"supply-wagon", "ox-a", "ox-b"}
        and first["driver"] is None,
        "duplicate cart",
    )
    require(
        l["hit"] == day.mark(x, "robbed")["at"]
        and l["removed"] == l["hit"] + 1
        and all(v[0] == 1 and not v[1] for v in l["crew"])
        and len(l["falls"]) == 4
        and max(l["falls"]) + H <= l["ready"] < max(l["falls"]) + H + 6
        and l["arrival"] == first["at"] >= l["ready"] + 4 * H,
        "knockout clock",
    )
    raiders = dict(l["company"])
    require(
        set(raiders) == set(l["robbers"])
        and l["left"] == l["hit"] + 600 < min(l["falls"]) + H
        and l["outpost"] == l["left"] + 6000
        and all(
            t["zone"] == "outer-post" and t["escaped"] and t["hp"] == raiders[t["id"]]
            for t in x["robbers"]
            if t["id"] in raiders
        )
        and not (set(x["opponents"]) & raiders.keys()),
        "duplicate scout",
    )
    report = x["alarm"]
    require(
        report["heard"] == report["post"] + 66
        and report["departed"] == report["post"] + 126
        and report["id"] in raiders
        and report["post"] == l["outpost"]
        and x["chiefState"]["warned"],
        "telepathic warning",
    )
    items = account(x)
    require(
        x["news"]["at"] == l["arrival"] + 60
        and day.mark(x, "found-trail")["at"] >= x["legs"][2]["at"] + 6
        and not x["roadFacts"].get("escort")
        and not x["roadFacts"].get("location"),
        "unearned intel",
    )
    if not x["purchase"]["light"]:
        require(
            x["stop"] == "light-unresolved"
            and not x["contact"]
            and x["legs"][-1]["to"] == "village"
            and day.status(x) == "VVVV",
            "unpaid exit",
        )
    tracks = x["roadFacts"]["tracks"]
    require(
        tracks["at"] == day.mark(x, "found-trail")["at"]
        and tracks["d20"] == roll(x["q"]["seed"], 20, "1A-road", "tracks")
        and tracks["dragged"] == (tracks["d20"] + tracks["mod"] >= 10),
        "location is not a successful survival check",
    )
    if x.get("extra"):
        require(
            "sickle" in items and x["obstacles"][0]["outcome"] == "caught",
            "wrong blade",
        )
    if x["contact"]:
        checks.old.physical.clock(x)
        wave = prior.v.wave(x)
        if wave["asked"]:
            actual = roll(x["q"]["seed"], 4, "post-entry", "H3", "investigators")
            require(
                wave.get("rolled", wave["asked"]) == actual
                and wave["asked"] == x["q"].get("d4", actual),
                "foreign d4",
            )
        if wave["join"]:
            day.space.audit_arrival(x)


def bend(x, origin, delayed=False):
    require(
        x["q"] == origin["q"]
        and x["contact"] == origin["contact"]
        and x["exit"] == origin["exit"]
        and x["road"] == origin["road"]
        and x["receipts"] == origin["receipts"]
        and x["cargo"] == origin["cargo"]
        and x["obstacles"] == origin["obstacles"]
        and day.mark(x, "west") == day.mark(origin, "west"),
        "different starting point",
    )
    c = x.get("bend")
    if not c:
        require(origin == x, "inactive break changed action")
        return
    require(
        c["origin"] == day.mark(origin, "west")["at"]
        and set(c["crew"]) == set(crew) | {"bearer1", "bearer2"}
        and c["arrived"] >= c["origin"] + c["seconds"]
        and c["start"] == c["arrived"]
        and c["joined"] >= c["finish"] + c["back"]
        and c["finish"] == c["start"] + H
        and c["stock"] == c["afterStock"]
        and c["beforeLight"] <= c["joined"]
        and x["exit"]["stop"] in ("tend", "controlled"),
        "unpaid shelter",
    )
    if x["west"]:
        require(
            (x.get("firstWest") or x["west"])["at"] >= c["joined"] + 12,
            "free illumination",
        )
    for i, (a, b) in enumerate(zip(c["pre"], c["post"], strict=True)):
        require(
            a["id"] == b["id"] == crew[i]
            and 0 < b["hp"] <= a["max"]
            and (b["hp"] == a["hp"] or b["hd"] < a["hd"])
            and 0 <= b["hd"] <= a["hd"],
            "free healing",
        )
        gain = (
            (a["cap"] - a["slot"])
            if a["role"] == "Warlock"
            else int(
                a["role"] == "Wizard"
                and a["book"]
                and a["restores"]
                and a["slot"] < a["cap"]
            )
        )
        if delayed and a["role"] == "Wizard":
            gain = 0
        require(
            b["slot"] - a["slot"] == gain and (not x["road"]["lost"] or not b["book"]),
            "bad slot restoration",
        )
