"""One reaction window per cleric. Keep untriggered held spells distinct from spent releases."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_first as prior
from . import approach_ready as exp
from .chain_catalog import read, require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

I = exp.I


def basis(out):
    return {
        p.name: sha(p.read_bytes())
        for p in (
            Path(__file__),
            Path(exp.__file__),
            exp.HERE / "approach_ready.js.inc",
            out / "response.json",
        )
    }


def sources():
    refs = {}
    for k, (f, ptr) in exp.SOURCES.items():
        r = read(f, ptr)
        require(r["name"] == k and r["source"] == "XPHB", "unknown binding")
        refs[k] = {"ref": f"5etools-src/data/{f}#{ptr}", "sha256": digest(r)}
    return refs


def result(x, y, side):
    q = x["q"]
    c = x["contact"]
    z = y["contact"]
    t = c.get("ready")
    require(
        y["q"] == dict(q, response="aid")
        and c["actors"] == z["actors"]
        and x["look"] == y["look"]
        and c["party"] == z["party"]
        and c["guards"] == z["guards"]
        and not x["rankEligible"],
        "changed trigger",
    )

    def alive(v):
        return sum(v["end"][I.PEOPLE.index(k)][1] > 0 for k in x["look"]["crew"])

    def die(n, *a):
        return roll(q["seed"], n, "post-entry", *a)

    cast = [p for p in x["spent"] if p[1] == "cleric"]
    released = False
    if t:
        require(
            t["rank"] == 1
            and t["outcome"] in ("lost", "held", "released", "incapacitated")
            and t["when"] == c["at"] + c["actors"].index("cleric")
            and q["driver"] != "cleric"
            and cast == [[t["when"], "cleric", "Cure Wounds", 1]]
            and x["look"]["body"][1][3][0] == x["crew"][1][3][0] + 1,
            "unpaid ready",
        )
        require(
            [v["action"] for v in c["replies"] if v["id"] == "cleric" and v["action"] != "stand"] == ["Ready"]
            and [v for v in c["shots"] if v["at"] < t["when"]]
            == [v for v in z["shots"] if v["at"] < t["when"]],
            "reaction changed past",
        )
        require(
            any(c["actors"].index(w["id"]) > c["actors"].index("cleric") for w in c["guards"]),
            "retrospective action",
        )
        by_id = {r["id"]: r["point"] for r in c["party"]}
        expected = "held"
        checks = []
        for shot in c["shots"]:
            if shot["at"] <= t["when"] or not shot["amount"]:
                continue
            target = shot["target"]
            if target == "cleric":
                if not shot["after"]:
                    expected = "incapacitated"
                    break
                value = die(20, "ready-concentration", shot["id"])
                checks.append({"attacker": shot["id"], "value": value, "bonus": 2, "dc": 10})
                if value + 2 < 10:
                    expected = "lost"
                    break
            elif (
                not shot["after"]
                and not shot["dead"]
                and prior.initial.feet(q["grid"], by_id["cleric"], by_id[target]) <= 5
            ):
                expected = "released"
                total = sum(die(8, "touch", target, i) for i in range(2)) + 3
                require(
                    t["at"] == shot["at"]
                    and t["target"] == target
                    and t["amount"] == total
                    and 0 < t["restored"] <= total
                    and target in t["adjacent"],
                    "invalid trigger or payment",
                )
                break
        require(t.get("checks", []) == checks and expected == t["outcome"], "ignored interruption")
        released = expected == "released"
    else:
        require(c == z and x["spent"] == y["spent"] and x["crew"] == y["crew"], "effect without payment")
    firstDown = [s for s in z["shots"] if not s["after"]]
    earlier = bool(firstDown and all(s["at"] > z["at"] + z["actors"].index("cleric") for s in firstDown))
    return {
        "grid": q["grid"],
        "seed": q["seed"],
        "side": side,
        "level": q["level"],
        "mode": q["posture"],
        "first": z["first"],
        "driver": q["driver"],
        "earlyTurn": int(earlier),
        "prepared": int(bool(t)),
        "outcome": t["outcome"] if t else "not-cast",
        "released": int(released),
        "upThenDown": int(
            released
            and any(s["target"] == t["target"] and s["at"] > t["at"] and not s["after"] for s in c["shots"])
        ),
        "beforeStanding": alive(z),
        "afterStanding": alive(c),
        "beforeSlots": len(y["spent"]),
        "afterSlots": len(x["spent"]),
        "original": digest(y),
        "current": digest(x),
    }


def totals(rows):
    result = []
    for grid, mode in product(I.MODES, ("wade", "scout")):
        group = [x for x in rows if x["grid"] == grid and x["mode"] == mode]
        counts = Counter(v["outcome"] for v in group)
        result.append(
            {
                "grid": grid,
                "mode": mode,
                "n": len(group),
                **{
                    k: sum(r[k] for r in group)
                    for k in ("prepared", "released", "upThenDown", "earlyTurn", "beforeSlots", "afterSlots")
                },
                **{k: counts[k] for k in ("held", "lost", "incapacitated")},
                "before": sum(v["beforeStanding"] == 3 for v in group),
                "after": sum(v["afterStanding"] == 3 for v in group),
                "gained": sum(v["afterStanding"] == 3 and v["beforeStanding"] < 3 for v in group),
                "lostStanding": sum(v["afterStanding"] < 3 and v["beforeStanding"] == 3 for v in group),
            }
        )
    return result


def publish(home, work, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external reports")
    parent = prior.public(out)
    require(parent["programs"] == load(home, "links"), "changed first round")
    versions = exp.programs(home, work)
    rows = []
    raw = {}
    for posture, side in product(("wade", "scout"), I.SIDES):
        key = posture + "-" + side
        left = load(home, key + "-aid")
        right = load(work, key)
        require(parent["raw"][key + "-aid"] == [len(left), digest(left)], "unbound original")
        for x, y in zip(right, left, strict=True):
            rows.append(result(x, y, side))
        raw[key] = [len(right), digest(right)]
    data = {
        "programs": versions,
        "rankEligible": False,
        "raw": raw,
        "sources": sources(),
        "basis": basis(out),
        "files": [save(out, "ready-detail", rows, compress=True), save(out, "ready-summary", totals(rows))],
    }
    (out / "ready.json").write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=prior.main.PUBLIC):
    r = json.loads((out / "ready.json").read_bytes())
    require(
        r["rankEligible"] is False
        and r["basis"] == basis(out)
        and r["sources"] == sources()
        and [(k, n) for k, n, _ in r["files"]] == [("ready-detail.csv.gz", 756), ("ready-summary.csv", 4)],
        "incorrect variant",
    )
    for f, n, h in r["files"]:
        require(
            sha((out / f).read_bytes()) == h and len(prior.main.read(out / f)) == n, "invalid resource proof"
        )
    return r


if __name__ == "__main__":
    publish(*(Path(p) for p in sys.argv[1:]))
