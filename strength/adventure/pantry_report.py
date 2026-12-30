"""Guarded comparison with the eastern route. A successful search is not delivery."""

import csv
import gzip
import json
import sys
from pathlib import Path

from strength.adventure import road_audit as audit
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

if __package__:
    from . import pantry_trial as play
else:
    import pantry_trial as play

BASE = ROOT / "docs/work-notes/handoff-20261223"
OUT = BASE.parent / "pantry-20261225"
TAPE = "searches.json.gz"
ATG = "adventure/adventure-tftyp-atg.json"
REPLAY = "b29c1ee1002fe24eb45f0633d04181ce7d30ddaa9019a0cfc66a4c570b0fc4db"
OBSERVER = "ada9a1bac8a263654bf9315cde07cc19413b1584da0e130ae01998068957ca07"


def sources():
    path = "/adventureData/0/data/1/entries/"
    terms = [
        (ATG, path + v)
        for v in (
            "6/entries/1",
            "6/entries/3",
            "7/entries/1",
            "7/entries/19",
            "7/entries/20",
            "7/entries/21",
            "8/entries/1",
            "8/entries/2",
            "8/entries/3",
            "9/entries/1",
            "9/entries/22",
            "9/entries/23",
            "9/entries/25",
            "9/entries/26",
        )
    ]
    terms.append(("class/class-rogue.json", "/classFeature/38"))
    feature = read(*terms[-1])
    require(
        (feature["source"], feature["name"], feature["level"])
        == ("XPHB", "Reliable Talent", 7),
        "wrong ability",
    )
    return {file + "#" + addr: digest(read(file, addr)) for file, addr in terms}


def original():
    base = {}
    with gzip.open(BASE / "receipts.csv.gz", "rt", encoding="utf-8-sig") as src:
        for row in csv.DictReader(src):
            if row["name"] != "cask":
                continue
            v = json.loads(row["payload"])
            if v["kind"] != "probe" or v["latch"] != "ordinary":
                continue
            require(
                row["stamp"] == digest(v) and v["program"] == play.PROFILE, "archive"
            )
            spec = v["spec"]["q"]
            k = spec["seed"], spec["scenario"]["variant"]
            require(k not in base, "duplicate old result")
            base[k] = v
    require(len(base) == 16, "missing starts")
    return base


def crossing(trace, delivered):
    path = trace["travel"]
    audit.walk(path)
    milestones = [
        [-125, 160, 0],
        [-140, 235, 0],
        [-150, 235, 0],
        [-180, 195, 0],
        [-105, 195, -30],
        [-105, 205, -30],
        [-115, 205, -30],
        [-135, 205, -30],
        [-135, 215, -30],
        [-135, 255, -30],
        [-117, 255, -30],
    ]
    for name in ("rogue", "warlock"):
        points = [b for at, who, a, b, *_ in path if who == name]
        stops = [p for p in points if p in milestones]
        if delivered:
            require(
                stops == milestones + milestones[::-1],
                "missing return or shortcut: " + str(stops),
            )
    return sum(t[4] for t in path)


def objective_windows(trail, arm, delivered, stop, gaps):
    # Do not let someone read past a stopped encounter or receive a second map.
    if arm in ("open", "watch"):
        require(
            stop == "implementation-gap"
            and gaps
            and not delivered
            and trail[-1]["action"] == ("false vault" if arm == "open" else "workroom"),
            "stopped encounter credited",
        )
    else:
        require(
            not gaps and (delivered or stop == "empty-handed-at-camp"),
            "unexplained gap",
        )
    if arm == "pass":
        require(
            not delivered and any(t.get("why") == "no search here" for t in trail),
            "free clue",
        )
    for t in trail:
        if t["action"] == "false vault":
            require(t["approachChests"] == (arm == "open"), "invented touch")
    if delivered and arm != "east":
        require(sum(e["action"] == "false vault" for e in trail) == 2, "lost passage")


def custody(survey):
    seq = survey["track"]

    def get(name):
        selected = [q for q in seq if q["action"] == name]
        require(len(selected) == 1, "missing or duplicate " + name)
        return selected[0]

    found = get("found-without-crossing")
    info = get("describe route")
    operations = [e for e in seq if e.get("operation")]
    opened, taken = operations
    require(
        found["id"] == info["id"] == "rogue"
        and info["to"] == "warlock"
        and found["at"]
        < info["at"]
        < opened["at"]
        < taken["at"]
        < get("read acquired map")["at"]
        and taken["operation"]["weight"] <= 10
        and not opened["operation"]["open"]
        and taken["operation"]["open"]
        and taken["operation"]["hand"]["owner"] == "warlock",
        "borrowed information or free hand",
    )
    witnesses = [e for e in seq if e.get("interaction") == "probe apparent barrel"]
    if witnesses:
        (contact,) = witnesses
        require(
            contact["source"]["at"] == info["at"]
            and contact["source"]["firsthandAt"] == found["at"]
            and contact["recognized"]
            and contact["observer"] == "warlock"
            and contact["at"] + 6 <= opened["at"] < taken["at"] < contact["until"]
            and contact["feet"] <= 30
            and not contact["opened"]
            and contact["holder"] is None,
            "unseen discovery",
        )
    return len(witnesses)


def analyze(v, arm, old):
    report = v["report"]
    require(
        v["rankEligible"] is False
        and all(
            v[k] == old[k]
            for k in ("spec", "message", "moves", "prefix", "medical", "walks", "mark")
        )
        and report["forces"] == old["report"]["forces"],
        "mismatched opening",
    )
    audit.camp(v)
    survey = v["examination"]
    seed = v["spec"]["q"]["seed"]
    require(arm in play.CASES and v["spec"] == old["spec"], "unexpected case")
    route = v["spec"]["q"]["scenario"]["variant"]
    if arm == "east":
        require(
            all(v[k] == old[k] for k in v if k != "examination")
            and {k: y for k, y in survey.items() if k != "trail"} == old["examination"],
            "changed old route",
        )
    require(
        report["at"] <= 14430 and max(survey["time"].values()) < 3600,
        "later patrol required",
    )
    delivered = audit.transfer(v)
    audit.walk(survey["travel"])
    if arm != "east":
        crossing(survey, delivered)
    checks = []
    doors = []
    trail = survey["trail"]
    visits = []
    for t in trail:
        action = t["action"]
        if action in ("check stonework", "Search wall"):
            floor = 1 if arm == "roll" else 10
            roll = audit.face(seed, t["id"], t["at"])
            require(
                t["id"] == "rogue"
                and t["dc"] == 20
                and t["skill"] == "Perception"
                and t["floor"] == floor
                and t["modifier"] == 10
                and t["faces"] == [roll]
                and t["total"] == max(floor, roll) + 10
                and t["passed"] == (t["total"] >= 20)
                and t["channel"] == "main"
                and not t["exhaustion"],
                "illegal search",
            )
            checks.append([t.get("key", "d33-secret"), t["at"], roll, t["passed"]])
        elif action == "open-door":
            require(
                t["channel"] == "main"
                and t["reach"] <= 5 + 1e-6
                and t["dc"] == 10
                and t["faces"] == [audit.face(seed, t["id"], t["at"])]
                and t["total"] == t["face"] + t["modifier"]
                and t["passed"] == (t["total"] >= 10),
                "invalid opening",
            )
            if t["door"].startswith("d3"):
                require(
                    any(
                        key == t["door"] and ok and at < t["at"]
                        for key, at, _, ok in checks
                    ),
                    "unseen door",
                )
            if t["passed"]:
                doors.append(t["door"])
        elif action in ("Hide", "Search floor", "Study barrel image"):
            audit.confirm_check(seed, t, t["id"])
        elif action == "workroom":
            visits.append((t["id"], t["key"]))
            require(t["magic"] or t["hidden"] >= 15, "unseen assumption")
    names = ["d32-a", "d32-b", "d33-secret"] if arm != "east" else ["d33-secret"]
    require(
        [q[0] for q in checks] == names[: len(checks)]
        and all(t[3] for t in checks[:-1]),
        "search order",
    )
    operations = [e for e in survey["track"] if e.get("operation")]
    failed = next((t[0] for t in checks if not t[3]), "")
    if delivered:
        require(
            not report["gaps"]
            and not failed
            and len(checks) == len(names)
            and [t for t in doors if t.startswith("d3")] == names,
            "unearned secret room",
        )
        if arm != "east":
            require(
                "pantry-door" in doors
                and visits
                == [(a, k) for a in ("rogue", "warlock") for k in ("enter", "leave")],
                "skipped workers",
            )
        require(
            [o["operation"]["phase"] for o in operations] == ["open", "take"]
            and report["changes"][0][1] == operations[1]["at"]
            and operations[0]["at"] + 6 <= operations[1]["at"],
            "unearned map",
        )
        for o in operations:
            op = o["operation"]
            require(
                o["channel"] == "main"
                and op["clear"]
                and op["actor"] == "warlock"
                and not op["locked"]
                and op["aim"]["feet"] <= 30
                and (op["hand"] and op["hand"]["until"] > o["at"] or op["canCast"]),
                "invalid reach",
            )
    elif failed:
        require(
            not operations
            and not report["changes"]
            and not report["gaps"]
            and report["stop"] == "empty-handed-at-camp",
            "unresolved failed search",
        )
    objective_windows(trail, arm, delivered, report["stop"], report["gaps"])
    halted = sum(t["halted"] for t in report["forces"])
    return {
        "seed": seed,
        "route": route,
        "arm": arm,
        "halted": halted,
        "workroom": len(visits),
        "searches": len(checks),
        "d20": " ".join(str(t[2]) for t in checks),
        "failed": failed,
        "doors": len(doors),
        "upper": survey["time"]["upper"],
        "lower": survey["time"]["lower"],
        "delivered": int(delivered),
        "contact": custody(survey) if delivered else 0,
        "receipt": report["receipt"]["at"] if delivered else 0,
        "at": report["at"],
        "stop": report["stop"],
        "earned": 45 * halted + 10 * delivered,
        "ceiling": 45 * halted + 10,
        "rankEligible": False,
    }, checks


def tables(records):
    old = original()
    scenarios = []
    for key, v in sorted(old.items()):
        base = None
        for arm in play.CASES:
            if arm in ("open", "pass", "watch") and key[0] != 27122301:
                continue
            test = records[arm + "-" + str(key[0]) + "-" + key[1]]
            row, searches = analyze(test, arm, v)
            require(
                row["seed"] == key[0] and row["route"] == key[1], "different encounter"
            )
            if arm == "west":
                base = searches
            if arm == "roll":
                require(
                    [z[:3] for z in searches] == [z[:3] for z in base[: len(searches)]]
                    and (row["failed"] or row["delivered"]),
                    "changed dice",
                )
            scenarios.append(row)
    require(len(scenarios) == len(records) == 54, "incomplete evidence")
    return scenarios


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external output",
    )
    play.opened(root / "units" / REPLAY)
    require(sha((root / "west.mjs").read_bytes()) == OBSERVER, "unverified observer")
    raw = {p.stem: json.loads(p.read_bytes()) for p in sorted(root.glob("*.json"))}
    table = tables(raw)
    out.mkdir()
    (out / TAPE).write_bytes(gzip.compress(encode(raw), mtime=0))
    file = save(out, "routes", table)
    (out / "evidence.json").write_bytes(encode(info(out) | {"sheet": file}) + b"\n")


def info(out):
    return {
        "schema": "pantry-v1",
        "edition": play.PROFILE,
        "replay": REPLAY,
        "observer": OBSERVER,
        "rankEligible": False,
        "sources": sources(),
        "archive": sha((BASE / "evidence.json").read_bytes()),
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (__file__, play.__file__, audit.__file__, play.handoff_cask.__file__),
            )
        },
        "compressed": sha((out / TAPE).read_bytes()),
    }


def verify(out=OUT):
    meta = json.loads((out / "evidence.json").read_bytes())
    require(
        {p.name for p in out.iterdir()} == {TAPE, "evidence.json", "routes.csv"},
        "unexpected payload",
    )
    f, n, h = meta.pop("sheet")
    require(
        f == "routes.csv" and sha((out / f).read_bytes()) == h and meta == info(out),
        "unverified",
    )
    actual = tables(json.loads(gzip.decompress((out / TAPE).read_bytes())))
    require(
        n == len(actual)
        and data(out / f) == [{k: str(v) for k, v in r.items()} for r in actual],
        "changed outcomes",
    )
    return len(actual)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
