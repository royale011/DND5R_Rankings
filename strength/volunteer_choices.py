"""Diagnostic-only view. No connection to the published score store."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from strength.adventure import volunteer_report as study
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.storage import ROOT

SOURCE = ROOT / "strength/weight-preview/volunteers.html"
PAGE = ROOT / "docs/weight-preview/volunteers.html"
BASE = dict(
    zip(
        [
            "Artificer",
            "Barbarian",
            "Bard",
            "Cleric",
            "Druid",
            "Fighter",
            "Monk",
            "Paladin",
            "Ranger",
            "Rogue",
            "Sorcerer",
            "Warlock",
            "Wizard",
        ],
        [
            "奇械师",
            "野蛮人",
            "诗人",
            "牧师",
            "德鲁伊",
            "战士",
            "武僧",
            "圣武士",
            "游侠",
            "游荡者",
            "术士",
            "魔契师",
            "法师",
        ],
        strict=True,
    )
)
ROUTES = {
    "Berserker": "狂战士道途",
    "World Tree": "世界树道途",
    "Zealot": "狂热者道途",
    "Lore": "逸闻学院",
    "Valor": "勇气学院",
    "Battle Master": "战斗大师",
    "Champion": "勇士",
    "Psi Warrior": "灵能武士",
    "Samurai": "武士",
    "Open Hand": "散打武者",
    "Mercy": "命流武者",
    "Vengeance": "复仇之誓",
    "Devotion": "奉献之誓",
    "Gloom Stalker": "幽域追踪者",
    "Hunter": "猎人",
    "Swarmkeeper": "集群守卫",
    "Assassin": "刺客",
}
FIELDS = (
    "count",
    "first",
    "finish",
    "saved",
    "dead",
    "open",
    "selfSafe",
    "friends",
    "all",
    "residual",
    "late",
    "changed",
    "immediate",
    "evidence",
    "attempt",
    "returned",
    "gate",
    "via",
    "shots",
    "melee",
    "generated",
    "gained",
    "lost",
)


def label(row):
    name = row["identity"]
    if name == "Ref":
        return "普通替补"
    if name in BASE:
        return BASE[name]
    if row["role"] == "build":
        extra = "（战士分支）" if row["variant"] != "default" else ""
        return name.split("：")[-1] + extra
    group = study.board.crew.roles_loadout.SUBS[name]
    return BASE[name.split("/")[0]] + " · " + ROUTES[group]


def rescue_comparison(other):
    """Only the corresponding, same-seat, matched intervention test."""
    tests = {}
    for r in data(other / "intervention-20261226/day.csv"):
        if r["arm"] != "cross":
            continue
        key = "/".join(r[k] for k in ("index", "grid", "batch"))
        require(key not in tests and r["rankEligible"] == "False", "unexpected score")
        t = {
            k: int(r[k])
            for k in (
                "n",
                "first",
                "ended",
                "taskOpen",
                "handOpen",
                "finish",
                "conflict",
                "common",
                "handClosed",
                "matched_first",
                "reference_first",
                "paired_first",
                "laterLoss",
            )
        }
        require(
            t["first"] + t["ended"] + t["taskOpen"] == 3 * t["n"]
            and t["handOpen"] + t["handClosed"] + t["conflict"] + t["finish"] == t["n"],
            "incomplete rescue",
        )
        t["repeat"] = {}
        tests[key] = t
    for r in data(other / "intervention-stability-20261226/net.csv"):
        key = "/".join(r[k] for k in ("index", "grid", "batch"))
        t = tests[key]
        m = r["repeat"]
        own, ref, net = (int(r[k]) for k in ("matched12", "reference12", "paired12"))
        require(
            m not in t["repeat"]
            and int(r["common"]) == t["common"]
            and t["common"] > 0
            and int(r["denominator"]) == t["common"] * 12 * int(m)
            and int(r["roadNet"]) == t["paired_first"]
            and own - ref == net
            and (r["index"] != "0" or not net),
            "unmatched control",
        )
        t["repeat"][m] = [own, ref, net, int(r["sensitive"])]
    require(
        len(tests) == 246
        and all(set(v["repeat"]) == {"1", "2", "4", "8"} for v in tests.values()),
        "missing measurement",
    )
    return tests


def influence(folder):
    root = folder.parent / "station-influence-20261226"
    keys = ("grid", "batch", "repeat", "nominal")

    def address(v, *more):
        return "/".join(v[k] for k in (*keys, *more))

    scope = {}
    for v in data(root / "sensitivity.csv"):
        if v["condition"] == "respond" and v["scope"] == "core":
            scope[address(v)] = [
                int(v["roadLarger"]),
                int(v["stationLarger"]),
                int(v["equal"]),
                float(Fraction(v["confirmedRescueShare"])),
            ]
    days = {}
    for v in data(root / "days.csv"):
        if (
            v["condition"] == "respond"
            and v["scope"] == "core"
            and v["acquisition"] == "0"
        ):
            days[address(v, "colossus")] = [
                int(v["giantLarger"]),
                float(Fraction(v["giantDays"])),
                int(v["changesFromDelivery"]),
                int(v["againstGiant"]),
            ]
    require(
        len(scope) == 120
        and len(days) == 240
        and all(sum(v[:3]) == 78 for v in scope.values())
        and all(s + "/" + t in days for s in scope for t in ("same", "fast")),
        "missing paired comparison",
    )
    return {"militia": scope, "days": days}


def payload(folder=study.PUBLIC):
    parties = data(folder / "parties.csv")
    names = [label(r) for r in parties]
    require(
        len(set(names)) == len(names) == 41 and names[0] == "普通替补", "display roster"
    )
    results = {}
    for r in data(folder.parent / "volunteer-confirm-20261225/validation.csv"):
        key = "/".join(r[q] for q in ("trial", "index", "grid", "batch", "day", "arm"))
        require(key not in results, "duplicate row")
        numbers = [int(r[k]) for k in FIELDS]
        require(
            numbers[0] in (286, 572) and numbers[2] <= numbers[0], "unpaired condition"
        )
        results[key] = numbers
    require(len(results) == (41 + 2) * 2 * 2 * 3 * 2, "unverified display")
    over = {}
    other = folder.parent
    for method in ("standing", "rescue"):
        for rec in data(other / "volunteer-rescue-20261225" / (method + ".csv")):
            key = "/".join([method, rec["index"], rec["grid"], rec["batch"]])
            require(key not in over, "repeated rescue")
            over[key] = {
                k: int(rec[k])
                for k in (
                    "count",
                    "first",
                    "finish",
                    "residual",
                    "immediate",
                    "late",
                    "saved",
                    "dead",
                    "open",
                    "selfSafe",
                    "friends",
                    "all",
                    "evidence",
                    "trip",
                    "passengers",
                    "partial",
                    "distinct",
                )
            }
    stages = {}
    labels = {
        "stand": "standing",
        "respond": "rescue",
        "missed": "missed",
        "defend": "defend",
    }
    for rec in data(other / "stages-20261225/groups.csv"):
        key = "/".join([labels[rec["arm"]], rec["index"], rec["grid"], rec["batch"]])
        require(key not in stages, "duplicate stage")
        group = {
            k: int(rec[k])
            for k in (
                "first",
                "finish",
                "residual",
                "late",
                "saved",
                "dead",
                "open",
                "selfSafe",
                "friends",
                "all",
                "trip",
                "passengers",
                "partial",
                "distinct",
                "joinWithAll",
                "joinWithout",
                "laterDead",
                "laterLoss",
                "exposed",
                "joinedLostAll",
                "savedThenLost",
                "unresolved",
                "laterUnknown",
                "allBack",
                "different",
                "losses",
            )
        }
        group.update(count=int(rec["n"]), evidence=int(rec["arrived"]))
        require(
            group["count"] == (572 if rec["batch"] == "all" else 286)
            and group["first"] + group["unresolved"] + group["losses"]
            == group["count"] * 3
            and group["finish"] == group["joinWithAll"] + group["different"]
            and (
                key not in over
                or all(over[key][k] == v for k, v in group.items() if k in over[key])
            ),
            "changed rescue",
        )
        stages[key] = group
    require(len(stages) == 984 and over.keys() <= stages.keys(), "incomplete missions")
    audited = set()
    for rec in data(other / "road-safety-20261225/people.csv"):
        key = "/".join([labels[rec["arm"]], rec["index"], rec["grid"], rec["batch"]])
        group = stages[key]
        require(
            key in over
            and key not in audited
            and all(
                group[previous] == int(rec[current])
                for previous, current in (
                    ("first", "first"),
                    ("finish", "finish"),
                    ("count", "n"),
                    ("losses", "dead"),
                    ("passengers", "carried"),
                    ("unresolved", "unknown"),
                    ("laterLoss", "stationDeath"),
                )
            ),
            "lost rescue certificate",
        )
        audited.add(key)
        for k in (
            "stableInDanger",
            "stableSafe",
            "heldTheRoad",
            "withoutTravel",
            "neededAid",
        ):
            group[k] = int(rec[k])
    require(audited == over.keys(), "incomplete coverage")
    trade = {}
    for rec in data(other / "stages-20261225/trade.csv"):
        key = "/".join([rec["index"], rec["grid"], rec["batch"]])
        require(key not in trade, "duplicate response")
        trade[key] = {
            k: int(rec[k])
            for k in ("meetings", "gained", "lost", "additional", "spared")
        }
    require(len(trade) == 246, "partial comparison")
    for rec in data(other / "garrison-20261225/differences.csv"):
        key = "/".join([rec["index"], rec["grid"], rec["batch"]])
        row = trade[key]
        require(
            "deathDiff" not in row
            and row["gained"] - row["lost"] == int(rec["delivery"])
            and row["additional"] - row["spared"] == int(rec["patrolDiff"]),
            "wrong garrison",
        )
        row.update(
            {
                k: int(rec[k])
                for k in (
                    "deathDiff",
                    "safetyDiff",
                    "openDiff",
                    "allDiff",
                    "portion0",
                    "portion50",
                    "portion100",
                )
            }
        )
    require(all("portion100" in t for t in trade.values()), "missing defender")
    faster = {}
    for rec in data(other / "volunteer-exit-20261225/steps.csv.gz"):
        if rec["scope"] != "panel":
            continue
        key = "/".join([rec["index"], rec["grid"], rec["batch"]])
        table = faster.setdefault(key, {})
        require(rec["case"] not in table, "duplicate load")
        table[rec["case"]] = [
            int(rec[k]) for k in ("acquired", "delivered", "crossed", "dead")
        ]
    require(
        len(over) == 492
        and len(faster) == 246
        and all(set(x) == {"same", "fast"} for x in faster.values()),
        "alternate policy table",
    )
    return {
        "helpTest": rescue_comparison(other),
        "influence": influence(folder),
        "over": over,
        "stages": stages,
        "trade": trade,
        "faster": faster,
        "fields": FIELDS,
        "names": names,
        "values": results,
        "tags": [r["role"] for r in parties],
    }


def render(folder=study.PUBLIC, source=SOURCE):
    contents = source.read_text()
    require(contents.count("@@DATA@@") == 1, "missing page slot")
    return contents.replace(
        "@@DATA@@",
        json.dumps(payload(folder), separators=(",", ":"), ensure_ascii=False).replace(
            "<", "\\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale view")
    else:
        Path(sys.argv[1]).write_bytes(render())
