"""Independent, per-person checks on the 1A fork and conditional refuge."""

from itertools import pairwise
from math import ceil

from . import grid_policy as grid
from . import responder_chamber as interior
from . import responder_physical as space
from . import responder_verify as v
from .chain_catalog import read, require
from .validation import digest

PEOPLE = ("wizard", "cleric", "warlock", "rogue")
H = 3600
END = 72 * H


def sources():
    want = {
        "short": ("variantrules.json", "/variantrule/195", "Short Rest"),
        "long": ("variantrules.json", "/variantrule/147", "Long Rest"),
        "stable": ("variantrules.json", "/variantrule/212", "Stable"),
        "death": ("variantrules.json", "/variantrule/51", "Death Saving Throw"),
        "wizard": ("class/class-wizard.json", "/classFeature/14", "Arcane Recovery"),
        "warlock": ("class/class-warlock.json", "/classFeature/20", "Pact Magic"),
    }
    pins = {}
    for label, (f, ptr, title) in want.items():
        item = read(f, ptr)
        require(item["name"] == title and item["source"] == "XPHB", "moved recovery rule")
        pins[label] = [f + ptr, digest(item)]
    return pins


def addr(x):
    q = x["q"]
    return (*v.address(x), q.get("d4", 0))


def mark(x, label):
    return next(e for e in x["marks"] if e["label"] == label)


def outcome(x):
    if x["delivered"]:
        return "delivered"
    if x["parley"]:
        return x["parley"]
    if x["stop"] == "response":
        return x["exit"]["stop"] or "post-limit"
    return x["stop"] or "unresolved"


def status(x):
    final = mark(x, "horizon")
    late = mark(x, "last")
    result = ""
    for i, (name, site) in enumerate(final["people"]):
        ending = final["body"][i]
        # Only a final, observed village return verifies safety. A prior
        # receipt, a standing ally or a simulated wake in hostile territory does not.
        if ending[1]:
            result += "D"
        elif (
            site == "village"
            and late["people"][i] == [name, "village"]
            and late["body"][i][0] > 0
            and any(t["to"] == "village" and name in t["roster"] for t in x["legs"])
        ):
            result += "V"
        else:
            result += "?"
    return result


def basic(x):
    last = mark(x, "last")
    end = mark(x, "horizon")
    q = x["q"]
    require(x["rankEligible"] is False and last["at"] == x["cut"] <= end["at"] == END, "clock")
    require(all(a["at"] <= b["at"] for a, b in pairwise(x["marks"])), "nonmonotone")
    for e in x["marks"]:
        require(
            tuple(y[0] for y in e["people"]) == PEOPLE and len(e["body"]) == 4 and e["marchTime"] <= 8 * H,
            "lost seat",
        )
    for i, row in enumerate(x["crew"]):
        prev = last["body"][i]
        require(
            row == [PEOPLE[i], prev[0], prev[1], prev[3], prev[4]] and (not prev[1] or end["body"][i][1]),
            "changed casualty",
        )
    require(
        all(
            y["spent"] <= 8 * H and y["at"] <= x["cut"] and len(y["roster"]) == len(set(y["roster"]))
            for y in x["legs"]
        ),
        "road",
    )
    for z, b, e, _, crew in x["rest"]:
        require(e - b in (8 * H, 10 * H) and len(crew) == 4 and z in ("junction", "village"), "night")
    cargo, hostage = x["objectives"]
    require(cargo[:2] == ["cargo", [75, 1]] and hostage[:2] == ["guide", [25, 1]], "weights")
    sales = [r for r in x["receipts"] if r["id"] == "hand-over"]
    require(len(sales) == int(bool(x["cargo"])) == int(cargo[2] is True), "freight or repeated signature")
    if sales:
        sale = sales[0]
        require(
            sale["at"] - sale["start"] == 600
            and (sale["start"] + 7 * H) % (24 * H) <= 13 * H - 600
            and sale["at"] == x["cargo"] <= END,
            "shop clock",
        )
        if q["driver"]:
            require(q["driver"] == sale["who"] and x["start"] + 4 * H <= sale["start"], "driver's paid trip")
        else:
            require(
                any(
                    leg["to"] == "village"
                    and leg["at"] <= sale["start"]
                    and leg["driver"] in PEOPLE
                    and all(k in leg["roster"] for k in ("ox-a", "ox-b", "supply-wagon"))
                    for leg in x["legs"]
                ),
                "cargo never arrived",
            )
    guide = x["guide"]
    require(
        x["delivered"] == (hostage[2] is True) == (guide["at"] == "village" and not guide["dead"]), "guide"
    )
    if x["delivered"]:
        leg = x["legs"][-1]
        require(
            x["h6"] <= guide["rescuedAt"] <= leg["at"] <= x["cut"]
            and leg["to"] == "village"
            and "guide" in leg["roster"]
            and "V" in status(x),
            "incomplete return",
        )
    if not x["contact"]:
        require(not x["h6"] and not x["west"] and not x["delivered"], "bypass")
        return
    split = q["route"] == "split"
    ids = [i for i in PEOPLE if not split or i != q["driver"]]
    require(
        x["look"]["crew"] == ids
        and {z["id"] for z in x["contact"]["party"]} == set(ids)
        and x["exit"]["at"] >= x["contact"]["at"] >= x["look"]["at"],
        "attendance",
    )
    if q["route"] in ("wait", "unled", "deliver"):
        require(not any(y and y["outcome"] == "bypass" for y in x["obstacles"]), "borrowed guide")
    if q["route"] == "deliver":
        require(
            x["cargo"] and x["cargo"] < x["look"]["at"] and x["rest"][0][0] == "village", "delivery first"
        )
    if x["meeting"]:
        t = x["meeting"]
        require(
            t["member"] == q["driver"]
            and t["start"] + 4 * H == t["at"]
            and x["cargo"] <= x["rest"][0][1]
            and x["rest"][0][0] == "junction"
            and x["rest"][0][2] == t["start"]
            and (t["at"] < x["look"]["at"]) == (not split),
            "appointment",
        )
    if x["west"]:
        require(not split or x["meeting"] and x["meeting"]["at"] + 6000 <= x["west"]["at"], "early attempt")
        require(all(t[0] for t in mark(x, "west")["body"]), "unaided arrival")
    if x["h6"]:
        require(
            x["west"]
            and x["west"]["done"]
            and x["h6"] >= x["west"]["done"]
            and set(x["west"]["passed"]) == set(PEOPLE),
            "west bypass",
        )
    w = v.wave(x)
    if w["join"]:
        space.audit_arrival(x)
        require(
            w["asked"] == q.get("d4", w.get("rolled", w["asked"]))
            and w["patrol"] == "local"
            and not any(t["source"] == "patrol" for t in w["plan"]),
            "unfunded patrol",
        )
        earlier = {k: v.SOURCE[k] for k in v.SOURCE}
        for stamp, id, start, to, _ in x["move"]:
            require(
                stamp >= v.op(x)["pack"]["alarm"]["at"] and earlier[id] == start and start != to,
                "duplicated guard",
            )
            earlier[id] = to
        require(earlier == {k: z for k, z, _, _ in w["end"]}, "transfer")
        if x["h6"]:
            require(
                x["opponents"] == [k for k in v.DENS if earlier[k] == "h6"] + ["Errk", "Yeemik"], "H6 roster"
            )
        if x["chief"]:
            entry = next(r for _, r in x["roomLog"] if r["action"] == "inner-entry" and r["room"] == "h8")
            require(
                set(entry["active"]) & set(v.TOP) == {k for k in v.TOP if earlier[k] == "h8"}, "H8 roster"
            )
    if x.get("west"):
        space.west_audit(x, x)
    if x.get("firstWest"):
        space.west_audit(dict(x, west=x["firstWest"]), x)


def clocks(before, x):
    require(
        x["road"] == before["road"]
        and x["roadFacts"] == before["roadFacts"]
        and x["look"] == before["look"]
        and x["start"] == before["start"],
        "different fork",
    )
    if x["q"].get("d4"):
        old = v.op(before)
        new = v.op(x)
        join = v.wave(before)["join"]
        prior = old["log"][: join["logSize"]]
        require(
            join["at"] == v.wave(x)["join"]["at"]
            and prior[-1]["type"] == "investigate"
            and new["log"][: len(prior)] == prior[:-1] + [dict(prior[-1], count=x["q"]["d4"])]
            and v.wave(x)["rolled"] == v.wave(before)["asked"] != v.wave(x)["asked"],
            "anticipating d4",
        )


def courier(before, x):
    t = x["rendezvous"]
    who = t["member"]
    require(
        who == x["q"]["driver"]
        and t["seconds"] == 4 * H
        and t["leave"] == t["from"] + 8 * H
        and x["cargo"] <= t["from"]
        and t["reached"] == t["leave"] + 4 * H == 24 * H
        and x["meeting"] is None
        and x["cut"] < t["from"],
        "late driver",
    )
    require(
        all(
            x[k] == before[k]
            for k in (
                "q",
                "cut",
                "crew",
                "contact",
                "cargo",
                "look",
                "exit",
                "legs",
                "move",
                "guide",
                "delivered",
                "receipts",
            )
        ),
        "remote knowledge",
    )
    actual = mark(x, "alone")
    require(
        actual["at"] == t["reached"]
        and dict(actual["people"])[who] == "junction"
        and all(z != "junction" for name, z in actual["people"] if name != who),
        "false regroup",
    )


def recharge(before, x):
    b = x["bend"]
    require(
        x["q"] == dict(before["q"], pauseAtBend=True)
        and x["contact"] == before["contact"]
        and before["meeting"] == x["meeting"]
        and mark(before, "west") == mark(x, "west")
        and b["decided"] == mark(x, "west")["at"],
        "anticipating rest",
    )
    allowed = False
    for j, r in enumerate(b["before"]):
        require(r["hp"] >= 1 and r["id"] == PEOPLE[j], "incapacitated rest")
        missing = (r["cap"][0] - r["slots"][0]) if r["cap"] else 0
        gain = 0
        if r["type"] == "Wizard" and missing and not r["recovery"]:
            gain = 1
        if r["type"] == "Warlock":
            gain = missing
        allowed |= bool(gain or (r["hd"] and r["max"] - r["hp"] >= 3))
        if b["value"]:
            y = b["after"][j]
            require(
                y["id"] == r["id"]
                and y["hp"] <= r["max"]
                and y["hp"] >= r["hp"]
                and y["hd"] <= r["hd"]
                and (y["hd"] < r["hd"]) == (y["hp"] > r["hp"])
                and sum(y["slots"]) - sum(r["slots"]) == gain
                and y["recovery"] == (r["recovery"] or (r["type"] == "Wizard" and gain > 0)),
                "illegal recovery",
            )
    require(b["value"] == allowed, "unrepresentative break")
    if allowed:
        require(
            b["sec"] == 6 * ceil(120 / min(z["speed"] for z in b["before"]))
            and b["decided"] + b["sec"] <= b["to-bend"] <= b["start"]
            and b["start"] + H == b["finish"]
            and b["finish"] + b["sec"] <= b["from-bend"] <= x["west"]["at"]
            and b["from-bend"] + 12 <= (x.get("firstWest") or x["west"])["at"],
            "unpaid rest or light",
        )
    else:
        require(x["delivered"] == before["delivered"] and x["crew"] == before["crew"], "phantom effect")


def geometry(data, area):
    groups = {m: {} for m in grid.MODES}
    for x in data:
        lv, seed, m, face = addr(x)
        idx = lv, seed, face
        require(idx not in groups[m], "overlapping day")
        groups[m][idx] = x
    keys = sorted(set.union(*(set(t) for t in groups.values())))

    def audit(mode, k, x):
        if not x:
            return
        if x["contact"]:
            space.geography(mode, k, x)
            if x.get("firstWest"):
                space.geography(mode, k, dict(x, west=x["firstWest"]))
        interior.path_check(mode, area, [u for _, u in x["roomLog"] if u["room"] == "h8"])

    return grid.choose({m: {k: t.get(k) for k in keys} for m, t in groups.items()}, audit)
