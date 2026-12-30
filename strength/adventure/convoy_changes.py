"""Differences conditional on changing a plan, never used to choose a winner in play."""

from collections import Counter

from . import convoy_balance as p
from . import convoy_follow as players
from .chain_catalog import require


def transition(block, label, states):
    rows = []
    for side in p.SIDES:
        for group in ("all", "pursue", "regroup"):
            c = Counter()
            for b in block:
                team = b[side]
                x, y = team["noSplit"], team[label]
                if y["plan"] not in p.PEOPLE or group != "all" and x["plan"] != group:
                    continue
                require(x["plan"] in ("pursue", "regroup"), "different decision point")
                c["n"] += 1
                for z, k in ((x, "before"), (y, "after")):
                    for f in (
                        "cargo",
                        "escort",
                        "rescued8",
                        "safe",
                        "dead",
                        "unknown",
                        "open",
                        "parley",
                        "h8",
                        "total",
                    ):
                        c[k + "_" + f] += z[f]
                c["late"] += int(y["day2"])
                c["driverOnlySafe"] += int(y["safe"] == 1)
                c["driverOnlyAlive"] += int(y["dead"] == 3)
                c["earlyNew"] += int(y["rescued8"] and not x["rescued8"])
                c["earlyLost"] += int(x["rescued8"] and not y["rescued8"])
                c["newEscort"] += int(y["escort"] and not x["escort"])
                c["lostEscort"] += int(x["escort"] and not y["escort"])
                c["wonWhilePending"] += int(y["escort"] and x["open"])
                c["lostStillPending"] += int(x["escort"] and y["open"])
                c["adverse"] += int(
                    y["total"] > x["total"] and (y["dead"] > x["dead"] or y["safe"] < x["safe"])
                )
                c["gainWithDeath"] += int(y["total"] > x["total"] and y["dead"] > x["dead"])
                c["gainWithLate"] += int(y["total"] > x["total"] and y["open"] and x["escort"])
                c["forcedLoss"] += int(y["total"] + y["uncertain"] < x["total"])
                c["forcedGain"] += int(y["total"] > x["total"] + x["uncertain"])
                c["beforeUncertain"] += x["uncertain"]
                c["afterUncertain"] += y["uncertain"]
                if group == "pursue":
                    same = players.compare(y, x, states)
                    c["othersDeath"] += same["dead"]
                    c["othersSafe"] += same["safe"]
                    c["othersUnclear"] += same["unknown"]
            if c["n"]:
                rows.append(
                    {
                        "model": label,
                        "side": side,
                        "before": group,
                        **{
                            k: c[k]
                            for k in (
                                "n",
                                "late",
                                "driverOnlySafe",
                                "driverOnlyAlive",
                                "earlyNew",
                                "earlyLost",
                                "newEscort",
                                "lostEscort",
                                "wonWhilePending",
                                "lostStillPending",
                                "adverse",
                                "gainWithDeath",
                                "gainWithLate",
                                "forcedLoss",
                                "forcedGain",
                                "beforeUncertain",
                                "afterUncertain",
                                *(
                                    k + "_" + f
                                    for k in ("before", "after")
                                    for f in (
                                        "cargo",
                                        "escort",
                                        "rescued8",
                                        "safe",
                                        "dead",
                                        "unknown",
                                        "open",
                                        "parley",
                                        "h8",
                                        "total",
                                    )
                                ),
                            )
                        },
                        **{
                            k: c[k] if group == "pursue" else ""
                            for k in ("othersDeath", "othersSafe", "othersUnclear")
                        },
                    }
                )
    return rows


def opportunity(x, y):
    # The signed receipt is retained, never an automatic second success.
    driver = x["plan"]
    require(driver in p.PEOPLE and x["cargo"] and x["receipt"], "no driver at the shop")
    # One-way solo drive filled the 8-hour march budget. At the earliest
    # the driver can start resting 12h after the ambush. No extra march.
    rest = max(12 * 3600, x["receipt"])
    fork = rest + (8 + 4) * 3600
    first_site = fork + 6000
    immediate = x["receipt"] + 4 * 3600 + 6000
    return {
        "atFork": fork,
        "atApproach": first_site,
        "noRestApproach": immediate,
        "nobodyStanding": int(x["atStop"] == 0),
        "stop": x["stopped"],
        "beforeSigning": int(x["stopped"] < x["receipt"]),
        "beforeArrival": int(x["stopped"] < first_site),
        "beforeNoRest": int(x["stopped"] < immediate),
        "missedH6": int(bool(x["entered"] and first_site > x["entered"])),
        "releasedBefore": int(bool(x["released"] and first_site > x["released"])),
        "homeBefore": int(bool(x["returned"] and first_site > x["returned"])),
        "bothDelivered": int(x["escort"] and y["escort"]),
    }


def build(book, states, selected=None):
    groups = {}
    for (src, lv, m, seed, side), table in book.items():
        if selected and (src, lv) not in selected:
            continue
        k = (src, lv, m, seed)
        groups.setdefault(k, {})[side] = table
    rows = []
    windows = []
    actions = []
    panels = {}
    for (src, lv, m, seed), block in sorted(groups.items()):
        panels.setdefault((src, lv, m), []).append(block)
        for side in p.SIDES:
            b = block[side]
            x = b["regular"]
            y = b["noSplit"]
            if x["plan"] not in p.PEOPLE:
                continue
            z = opportunity(x, y)
            windows.append(
                {
                    "source": src,
                    "level": lv,
                    "grid": m,
                    "seed": seed,
                    "side": side,
                    "driver": x["plan"],
                    "before": y["plan"],
                    "receipt": x["receipt"],
                    "entry": x["entered"],
                    "released": x["released"],
                    "returned": x["returned"],
                    **z,
                }
            )
    for (src, lv, m), block in panels.items():
        require(len(block) == 256, "missing diagnostic cases")
        for label in ("regular", "injury", "window", "capacity", "cautious"):
            for row in transition(block, label, states):
                rows.append({"source": src, "level": lv, "grid": m, **row})
        for role in p.PEOPLE:
            for side in p.SIDES:
                c = Counter()
                for b in block:
                    x = b[side]["regular"]
                    if x["plan"] != role:
                        continue
                    c["n"] += 1
                    for k in ("safe", "dead", "escort", "parley", "h8", "open", "rescued8"):
                        c[k] += x[k]
                actions.append(
                    {
                        "source": src,
                        "level": lv,
                        "grid": m,
                        "side": side,
                        "driver": role,
                        **{
                            k: c[k]
                            for k in ("n", "safe", "dead", "escort", "parley", "h8", "open", "rescued8")
                        },
                    }
                )
    return {"transitions": rows, "windows": windows, "assignments": actions}


def portions(book):
    # The change from allowing a split can be added across four disjoint sets
    # of seeds. The sets themselves are outcomes, never new scoring slots.
    parts = {}
    for identity, b in book.items():
        src, level, grid, seed, side = identity
        if side != "full":
            continue
        other = book[src, level, grid, seed, "ref"]
        tag = ("full" if b["regular"]["plan"] in p.PEOPLE else "") + (
            "ref" if other["regular"]["plan"] in p.PEOPLE else ""
        )
        name = {"fullref": "both", "full": "fullOnly", "ref": "refOnly", "": "neither"}[tag]
        totals = parts.setdefault((src, level, grid, name), Counter())
        totals["n"] += 1
        for style in ("noSplit", "regular"):
            x, y = b[style], other[style]
            totals[style] += x["total"] - y["total"]
            for key in ("cargo", "escort", "safe", "dead", "open", "cargoUnknown"):
                totals[style + "_" + key] += x[key] - y[key]
    result = []
    for (src, level, grid, tag), c in sorted(parts.items()):
        change = c["regular"] - c["noSplit"]
        require(
            change
            == 3 * (c["regular_cargo"] - c["noSplit_cargo"]) + c["regular_escort"] - c["noSplit_escort"],
            "lost task",
        )
        result.append(
            {
                "source": src,
                "level": level,
                "grid": grid,
                "group": tag,
                **c,
                "swing": change,
                "contribution": change * 25 / 256,
            }
        )
    return result
