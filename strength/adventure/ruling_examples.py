"""Adjudication audit. Do not pool counterfactuals as independent openings."""

import json
from collections import Counter

from . import court_audit
from .captive_report import data
from .chain_catalog import read, require
from .live_pilot import ROOT, sha
from .validation import digest

WORK = ROOT / "docs/work-notes"
LOGS = (
    "care-request-20261223/firstLog.csv.gz",
    "care-request-20261223/lateLog.csv.gz",
    "court-20261223/replays.csv.gz",
    "handoff-20261223/casks.csv",
)
SAGE = "/bookData/0/data/0/entries/"
TURN = "/bookData/0/data/1/entries/16/entries/"
REFS = {
    "book/book-xsac.json": [
        SAGE + x
        for x in (
            "2/entries/0",
            "2/entries/1",
            "2/entries/3/entries/0/entries/1",
            "2/entries/3/entries/0/entries/2",
            "14/entries/0/entries/0/entries/1",
            "12/entries/6/entries/0/entries/19",
            *(
                "5/entries/0/entries/0/entries/" + str(i)
                for i in (1, 3, 6, 7, 12, 14, 24)
            ),
        )
    ],
    "book/book-xphb.json": [TURN + x for x in ("2/entries/3/entries/3", "3", "4", "5")],
    "actions.json": ["/action/" + str(i) for i in (6, 35, 46)],
    "class/class-rogue.json": ["/classFeature/27"],
    "items.json": ["/item/1672"],
    "class/class-wizard.json": ["/classFeature/14", "/classFeature/16"],
    "variantrules.json": [
        "/variantrule/" + str(i) for i in (0, 24, 29, 114, 115, 195, 225)
    ],
    "book/book-xdmg.json": [
        "/bookData/0/data/1/entries/" + s
        for s in (
            "8/entries/5/entries/4",
            "6/entries/2",
            "6/entries/5/entries/2",
            "9/entries/5/entries/6",
        )
    ],
    "spells/spells-xphb.json": ["/spell/" + str(i) for i in (2, 135, 216, 217, 304)],
    "adventure/adventure-toa.json": [
        "/adventureData/0/data/5/entries/7/entries/9/entries/4/entries/1",
        "/adventureData/0/data/5/entries/8/entries/12/entries/3/entries/7",
    ],
    "adventure/adventure-wbtw.json": [
        "/adventureData/0/data/5/entries/6/entries/3/entries/18/entries/3"
    ],
    "adventure/adventure-jttrc.json": [
        "/adventureData/0/data/14/entries/10/entries/2/entries/6/entries/2/entries/0"
    ],
    "adventure/adventure-tftyp-atg.json": [
        "/adventureData/0/data/1/entries/9/entries/26"
    ],
    "adventure/adventure-kftgv.json": [
        "/adventureData/0/data/9/entries/9/entries/6/entries/2/entries/1"
    ]
    + [
        "/adventureData/0/data/1/entries/" + s
        for s in (
            "6/entries/4/entries/5",
            "6/entries/4/entries/6",
            "6/entries/4/entries/8",
            "7/entries/1",
            "7/entries/2/entries/13",
            "7/entries/2/entries/14",
            "9",
        )
    ],
    "bestiary/bestiary-xmm.json": ["/monster/332"],
    "bestiary/bestiary-mm.json": ["/monster/211"],
}


def inputs():
    owl = read("bestiary/bestiary-xmm.json", "/monster/332")
    armor = read("spells/spells-xphb.json", "/spell/216")
    require(
        owl["ac"] == [11]
        and owl["dex"] == 13
        and owl["hp"]["average"] == 1
        and owl["str"] == 3
        and owl["speed"]["fly"] == 60
        and "13 plus" in armor["entries"][0]
        and armor["duration"][0]["duration"]["amount"] == 8,
        "changed actor or spell",
    )
    return dict(
        lines={
            name + "#" + ptr: digest(read(name, ptr))
            for name, paths in REFS.items()
            for ptr in paths
        },
        archives={f: sha((WORK / f).read_bytes()) for f in LOGS},
    )


def administer(log):
    calls = log["calls"]
    uses = [(i, e) for i, e in enumerate(calls) if e["type"] == "aid-used"]
    require(len(uses) <= 1, "same bottle twice")
    if not uses:
        return None
    ((index, u),) = uses
    before = [
        t
        for t in calls[:index]
        if t["type"] == "aid-opportunity"
        and all(
            t[k] == u[k] for k in ("rd", "ord", "at", "site", "id", "seat", "giver")
        )
    ]
    require(
        before
        and before[-1]["bonus"]
        and before[-1]["hands"]
        and not before[-1]["object"],
        "no usable turn",
    )
    payments = [(t, e) for t, e in log["custody"] if e["entityId"] == "chief-draught"]
    require(
        len(payments) == 2
        and payments[0][0] < u["at"] == payments[1][0]
        and payments[0][1]["toHolder"] == payments[1][1]["fromHolder"] == u["giver"]
        and payments[1][1]["toHolder"] is None
        and len(u["dice"]) == 2
        and all(1 <= i <= 4 for i in u["dice"])
        and sum(u["dice"]) + 2 == u["amount"]
        and 0 < u["healed"] <= u["amount"]
        and u["hp"] + u["healed"] == u["after"]
        and 0 <= u["dist"] <= 5,
        "dose accounting",
    )
    turns = [
        s
        for s in log["window"]
        if s["phase"] == "turn"
        and all(s[k] == u[k] for k in ("at", "rd", "ord", "seat"))
    ]
    require(
        len(turns) == 1
        and turns[0]["actions"].count([u["id"], "Potion of Healing"]) == 1
        and turns[0]["ready"][0] > 0,
        "missing administration",
    )
    if u["id"] == u["target"]:
        require(u["giver"] == u["id"] and u["hp"] > 0, "unconscious user")
        return "self"
    observation = before[-1]
    moved = not observation["reached"]
    if moved:
        steps = [
            m
            for m in calls[:index]
            if m["type"] == "aid-move"
            and all(m[k] == u[k] for k in ("at", "rd", "ord", "id", "target"))
        ]
        require(
            len(steps) == 1
            and steps[0]["path"][-1] == u["origin"]
            and 0 < steps[0]["paid"] <= observation["move"]
            and all(
                max(abs(a - b) for a, b in zip(p, q, strict=True)) == 1
                for p, q in zip(steps[0]["path"], steps[0]["path"][1:])
            )
            and steps[0]["paid"] >= 5 * (len(steps[0]["path"]) - 1),
            "patient out of reach",
        )
    require(
        u["hp"] == 0
        and u["giver"] in (u["target"], u["id"])
        and any(
            e["who"] == u["target"] and not e["dead"] and e["down"] and e["known"]
            for e in observation["down" if moved else "reached"]
        ),
        "not an observed patient",
    )
    if moved:
        return "approach"
    return "administer" if u["giver"] == u["id"] else "patient-bottle"


def retrieve(v):
    court_audit.token(v)
    steps = v["retrievals"]
    moves = [e for e in steps if e[2] == "cunning-dash"]
    if not moves:
        return False
    require(
        len(moves) == 1
        and v["q"]["level"] >= 2
        and moves[0][1:4] == ["rogue", "cunning-dash", "bonus"],
        "double bonus action",
    )
    t = moves[0][0]
    require(
        any(e[:5] == [t, "rogue", "take", "free", "key-35"] for e in steps),
        "no actual pickup",
    )
    return True


def casks(rows):
    probes = [r for r in rows if r["kind"] == "probe"]
    ordinary = {(r["seed"], r["route"]): r for r in probes if r["latch"] == "ordinary"}
    locked = {(r["seed"], r["route"]): r for r in probes if r["latch"] == "locked"}
    require(
        len(probes) == len(ordinary) + len(locked)
        and set(locked) == {k for k, v in ordinary.items() if v["strict"] == "0"},
        "missing lock control",
    )
    for k, x in locked.items():
        y = ordinary[k]
        require(
            all(x[a] == y[a] for a in ("reach", "passage", "attempt"))
            and float(y["reach"]) <= 30
            and int(y["passage"]) + 6
            == int(y["attempt"])
            == int(y["taken"]) - 6
            < int(y["deliveryAt"])
            and x["attempt"]
            and x["opened"] == x["delivered"] == "0"
            and not x["taken"]
            and not x["deliveryAt"]
            and y["opened"] == y["delivered"] == "1",
            "lock bypassed",
        )
    return {"ordinary": len(ordinary), "needsProbe": len(locked), "lockedReceipts": 0}


def verify():
    aid = []
    for f in LOGS[:2]:
        logs = data(WORK / f)
        counts = Counter(administer(json.loads(x["events"])) for x in logs)
        aid.append(
            {k: counts[k] for k in ("administer", "approach", "patient-bottle", "self")}
            | {"logs": len(logs)}
        )
    runs = {}
    for r in data(WORK / LOGS[2]):
        if r["group"] != "token":
            continue
        v = json.loads(r["payload"])
        require(digest(v) == r["stamp"], "key trace changed")
        q = v["q"]
        key = (q["level"], q["seed"])
        lane = runs.setdefault(q["token"], {})
        require(key not in lane, "duplicate opening")
        lane[key] = retrieve(v)
    require(
        runs["carry"] == runs["use"] == runs["both"]
        and runs["leave"].keys() == runs["carry"].keys()
        and not any(runs["leave"].values()),
        "mismatched branches",
    )
    return {
        "1A": aid,
        "2E": {"openings": len(runs["carry"]), "sprints": sum(runs["carry"].values())},
        "3A": casks(data(WORK / LOGS[3])),
    }
