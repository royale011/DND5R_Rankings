"""The guide knows of two roads. The guide does not know the enemy's choice."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from math import dist
from pathlib import Path

from strength.adventure import giant_versions as base
from strength.adventure import road_audit, road_drivers, road_records
from strength.adventure import road_report as live
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/giant-posts-20261227"
PACKS = {
    "MM": "4caefb20f64b794c9b61c09e03f968fe263142cd30112118c3e36d8ccaa8a29f",
    "XMM": "816a904488c10860a60decb9357d5fc6a09f4c3425184d0c926c32b7fd064e4e",
}


def current(work, source):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external editions")
    work.mkdir(exist_ok=True, parents=True)
    (work / "units").mkdir(exist_ok=True)
    # Apply last. The floor clock replaces the old region up to npcTurn.
    p = live.road_edition.program(work, source)
    for stage in (
        live.road_rejoin,
        live.road_search,
        live.road_team,
        live.road_clear,
        live.road_detail,
        live.road_outing,
        live.road_probe,
    ):
        p = stage.build(work, p)
    require(p.name == base.PARENTS[2], "unverified handover")
    children = {k: base.apply(work / "units", p, k) for k in PACKS}
    for k, p in children.items():
        require(
            p.name == PACKS[k]
            and (p / base.TURN).read_text().count(" function engage(") == 1,
            "lost action",
        )
    return children


def inspect(t, version, old, *, mode="posts", address=None):
    s = t["spec"]
    q = s["q"]
    record = t["report"]
    # Independently verify the same three labelled positions as the earlier
    # briefing. The MM-only check_order would reject the updated modifiers.
    base.order(old, {"prefix": t["prefix"]}, version)
    require(
        t["program"] == (PACKS[version] if mode == "posts" else address)
        and mode in ("posts", "front", "rotate")
        and t["runner"] == digest(road_drivers.driver("field"))
        and t["rankEligible"] is False
        and q["arm"] == "post"
        and q["map"] == s["plan"] == mode
        and s["info"] == {"map": False, "local": True, "ask": True}
        and s["terrain"] == "surface",
        "not the common question",
    )
    require(
        abs(t["message"]["feet"] - dist([602.5, -897.5, 0], [610, -900, 0])) < 1e-8
        and t["message"]
        == {
            "speaker": "cleric",
            "at": 3624,
            "completed": 3630,
            "asked": True,
            "heard": True,
            "reply": True,
            "feet": t["message"]["feet"],
            "recipients": [{"id": name, "source": "guide"} for name in road_audit.CAST],
        },
        "no reliable directions",
    )
    post = s["plan"]
    moves = t["moves"]
    known = {e["id"] for e in moves}
    require(
        len(known) == len(moves)
        and known <= {"warlock", "rogue"}
        and (post == "rotate" or len(moves) == (2 if post == "posts" else 0))
        and all(
            e["heard"]
            and (
                e["at"] == 3630 and not e["seen"]
                if post == "posts"
                else e["at"] == 4530 and "force1" in e["seen"]
            )
            for e in moves
        )
        and {v[1] for v in t["walks"]} == known
        and all(
            0 < n <= cost + 1e-6 and cost <= budget + 1e-6
            for _, _, n, cost, budget in t["walks"]
        )
        and t["prefix"]["at"] == 4530
        and t["mark"]["at"] == 10230
        and t["mark"]["ledger"] == t["prefix"]["ledger"],
        "unproved route",
    )
    credited = road_audit.transfer(t)
    forces = record["forces"]
    require(
        len(forces) == 2 and not any(v["halted"] and v["passed"] for v in forces),
        "inconsistent sortie",
    )
    stopped = sum(int(v["halted"]) for v in forces)
    pending = sum(not (v["halted"] or v["passed"]) for v in forces)
    if not pending:
        require(road_records.deal(t) == stopped, "interception")
    stream = road_audit.examine(t, "probe")
    if credited:
        road_records.teamcheck(stream, "warlock", t)
    labels = Counter(e["action"] for e in stream)
    dead = sum(int(e[2]) for e in record["actors"])
    checks = sum(e.get("interaction") == "probe apparent barrel" for e in stream)
    aid = t["treatment"]["aided"]
    fees = t["treatment"]["fees"]
    require(
        all(k[4] > k[3] for k in aid)
        and len(aid) == sum(v[2] == "Healing Word" for v in fees),
        "healing receipts",
    )
    low = 45 * stopped + 10 * int(credited)
    high = low + 45 * pending + 10 * int(not credited and dead < 4)
    return {
        "version": version,
        "window": q["window"],
        "seed": q["seed"],
        "batch": q["part"],
        "first": int(forces[0]["halted"]),
        "second": int(forces[1]["halted"]),
        "sent": len(moves),
        "firstThrough": len(forces[0]["passed"]),
        "secondThrough": len(forces[1]["passed"]),
        "pending": pending,
        "deadBeforeSecond": sum(int(p[2]) for p in t["prefix"]["actors"]),
        "healing": len(aid),
        "dead": dead,
        "map": int(credited),
        "mageHand": labels["Mage Hand"],
        "touch": checks,
        "at": record["at"],
        "recipientAt": record["receipt"]["at"] if credited else "",
        "low": low,
        "high": high,
        "gaps": len(record["gaps"]),
        "evidence": digest(t),
        "rankEligible": False,
    }


def collect(work, n):
    work.mkdir(exist_ok=True, parents=True)
    if not (work / "baseline").exists():
        source = live.road_edition.source(work / "base")
        (work / "baseline").write_text(str(source))
    parents = current(work, Path((work / "baseline").read_text()))
    original = {
        (t["q"]["seed"], t["q"]["window"]): t for t in base.reference().values()
    }
    rows = []
    for v, p in parents.items():
        location = work / v
        location.mkdir(exist_ok=True)
        specs = list(live.road_probe.subjects("probe"))
        require(len(specs) == len(original) == 16, "different deployments")
        live.road_trials.execute(location, n, p, "field", "check", specs)
        for spec in specs:
            row = json.loads(
                (location / "check" / (digest(spec) + ".json")).read_bytes()
            )
            q = spec["q"]
            require(spec == row["spec"], "stale scene")
            rows.append(inspect(row, v, original[q["seed"], q["window"]]))
    return rows


def summary(rows):
    keys = set()
    groups = defaultdict(list)
    for q in rows:
        key = q["version"], q["window"], q["seed"]
        require(
            key not in keys and 0 <= q["low"] <= q["high"] <= 100,
            "duplicate assessment",
        )
        keys.add(key)
        groups[key[:2]].append(q)
    require(
        len(groups) == 4 and all(len(x) == 8 for x in groups.values()),
        "lost comparison",
    )
    return [
        {
            "version": k,
            "window": w,
            "n": 8,
            **{
                j: sum(x[j] for x in block)
                for j in (
                    "first",
                    "second",
                    "map",
                    "deadBeforeSecond",
                    "dead",
                    "healing",
                    "touch",
                    "pending",
                )
            },
            "low": Fraction(sum(x["low"] for x in block), 8),
            "high": Fraction(sum(x["high"] for x in block), 8),
            "rankEligible": False,
        }
        for (k, w), block in sorted(groups.items())
    ]


def build(out=None, work=None, n=1):
    meta = {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "current": PACKS,
        "road": digest(road_drivers.driver("field")),
        "earlier": sha((base.PUBLIC / "evidence.json").read_bytes()),
        "guide": sha((live.PUBLIC / "evidence.json").read_bytes()),
    }
    if out is None:
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = saved.pop("files")
        require(meta == saved, "changed guide")
        for (name, count, h), (target, size) in zip(
            files, (("posts.csv", 32), ("summary.csv", 4)), strict=True
        ):
            require(
                name == target
                and count == size
                and sha((PUBLIC / name).read_bytes()) == h
                and len(data(PUBLIC / name)) == size,
                "moved schedule",
            )
        return
    require(
        not out.exists()
        and work is not None
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (out, work)),
        "external",
    )
    rows = collect(work, n)
    grouped = summary(rows)
    out.mkdir()
    meta["files"] = [save(out, "posts", rows), save(out, "summary", grouped)]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["files"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
