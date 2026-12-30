"""Report entrance, rescue, remaining foes, custody and the cost actually paid separately."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_audit as combat
from . import grid_policy as grid
from . import hall_recheck as bounds
from . import joined_archive as store
from . import joined_audit as audit
from . import joined_trials as trial
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

PUBLIC = bounds.PUBLIC.parent / "joined-20261215"
FILES = ("joined_report.py", "joined_archive.py", "joined_audit.py")


def geometry(mode, r):
    # Recompute the raw distances once on import. Archive their histogram
    # and all physical steps in the events for the independent checker.
    g = r.pop("geo")
    try:
        ranges, steps = combat.geometry("2A", mode, g)
        r["geometry"] = {"ranges": ranges, "steps": steps, "hash": digest(g)}
    except grid.RangeConflict as e:
        r["geometry"] = {"rejected": str(e), "hash": digest(g)}
    return g["ranges"]


def observe(q, r):
    info = defaultdict(list)
    for e in r["events"]:
        info[e["kind"]].append(e)
    end = r["views"][-1]
    clear = end["cleared"]
    freed = r["dragon"]["alive"] and r["dragon"]["bonds"] == "unbound"
    low = 45 * int(clear) * (1 + int(freed)) + 10 * int(r["delivered"])
    arrival = info["first-arrival"]
    late = r["later"]
    continued = bool(late and late["outcome"] == "received")
    alive = sum(not t[3] for t in r["end"])
    conscious = sum(t[2] > 0 for t in r["end"])
    secure = sum(t[2] > 0 or t[4] for t in r["end"]) if clear else 0
    unresolved = bool(alive and not clear or r["gap"] or r["views"][-1]["paused"])
    # A casualty after unbinding may still be raised, and a survivor in
    # F1 may walk in later. A separate control has to prove that path.
    cap = 100 if unresolved or (clear and alive) else low
    require(low <= low + 10 * int(continued) <= cap <= 100, "outcome range")
    direct = info["crystal-handoff"] or info["crystal-gift"]
    by = direct[-1]["to"] if r["delivered"] else None
    if q["control"] and by == "Cleric":
        by = "Ref"
    first = arrival[0] if arrival else None
    extra = r.get("prelude", {})
    earlier = len(extra.get("casts", [])) + int("armor" in extra)
    return {
        "prepaid": earlier,
        "wardUsed": int(bool(info["ward-spent"])),
        "prepTime": extra.get("entry", 0),
        "panel": "previous" if q["seed"] < min(trial.FRESH) else "fresh",
        "grid": q["mode"],
        "seed": q["seed"],
        "seat": "Ref" if q["control"] else "Cleric",
        "variant": q["variant"],
        "end": r["now"],
        "stop": info["terminal"][-1]["reason"] if info["terminal"] else "observation",
        "reached": int(bool(first)),
        "firstAt": first["at"] if first else None,
        "dragonAt": first["hp"] if first else None,
        "allEntered": int(sum(t in audit.PARTY for _, t in r["edges"]) == 4),
        "activated": int(bool(info["activate"])),
        "gaveWarning": int(bool(info["alarm"])),
        "waited": int(bool(info["regroup"])),
        "frontLeaderDown": int(
            not info["retreat-ordered"]
            and any(e["id"] == audit.S for e in info["enemy-defeated"])
        ),
        "aliveAtDoor": int(bool(first and first["hp"])),
        "unbound": int(bool(info["unbound"])),
        "stillFree": int(freed),
        "cleared": int(clear),
        "item": int(r["delivered"]),
        "receiver": by,
        "receivedAt": direct[-1]["at"] if by else None,
        "waitEligible": int(bool(late)),
        "late": int(continued),
        "extraSeconds": late["end"] - r["now"] if continued else None,
        "low": low,
        "pendingDelivery": int(
            clear and alive > 0 and not r["delivered"] and late is None
        ),
        "waitingAlone": int(
            clear and alive > 0 and not r["delivered"] and late is not None
        ),
        "releasedBy": next((e["owner"] for e in info["unbound"]), None),
        "safeNow": int(secure == 4),
        "lostWing": int(not arrival and not conscious),
        "interventionActive": int(bool(continued)),
        "lowWithWatch": low + 10 * int(continued),
        "high": cap,
        "unresolved": int(unresolved),
        "sawReleaseThenLoss": int(bool(info["unbound"]) and not r["dragon"]["alive"]),
        "noActive": int(conscious == 0),
        "allDead": int(alive == 0),
        "openWithThreat": int(conscious == 0 and alive and not clear),
        "openWithoutThreat": int(clear and alive and not conscious),
        "retreated": int(any(who == audit.S for _, who in r["edges"])),
        "atRisk": int(
            not clear and alive > 0 and not conscious and r["dragon"]["alive"]
        ),
        "totalThreat": sum(t["hp"] > 0 for t in r["foes"]),
        "stable": sum(t[4] for t in r["end"]),
        "alive": alive,
        "secure": secure,
        "positive": conscious,
        "exposure": int(bool(info["opportunity"])),
        "reacted": sum(e["taken"] for e in info["opportunity"]),
        "interrupted": sum(not e["active"] for e in info["after-reaction"]),
        "ritual": int(bool(info["rite-begin"])),
        "ritualStopped": int(bool(info["rite-countered"] or info["rite-lost"])),
        "due": int(bool(info["rite-due"])),
        "targets": int(bool(info["retarget"])),
        "moved": int(bool(info["advance-dragon"])),
        "blink": len(info["blink"]),
        "blast": len(info["blast"]),
        "slots": earlier + sum(rank > 0 for *_, rank, channel in r["paid"]),
        "ninthUsed": sum(rank == 9 for *_, rank, channel in r["paid"]),
        "healed": int(any(e["spell"] == "Mass Heal" for e in info["heal"])),
        "wish": int(any(not e["interrupted"] for e in info["wish-attempt"])),
        "lost": int(
            any(e["strain"] and e["strain"]["lost"] for e in info["wish-attempt"])
        ),
        "returned": int(any(e["accepted"] for e in info["return-attempt"])),
        "attempts": len(info["return-attempt"]),
        "costDI": sum(e["route"] == "intervention" for e in info["return-attempt"]),
        "gap": r["gap"],
    }


def prefix(r):
    # Compare the same unmodified prefix even when later decisions differ.
    cut = next(
        (
            i
            for i, e in enumerate(r["events"])
            if e["kind"] in ("activate", "first-arrival", "pursuit-crossing", "regroup")
        ),
        len(r["events"]),
    )
    return digest([r["begin"], r["initial"], r["events"][:cut]])


def without_delay(q, r):
    if q["variant"] not in ("plain", "follow"):
        return None
    offset = r.get("prelude", {}).get("entry", 0)
    return digest(
        [
            r["begin"],
            r["end"],
            r["words"],
            [
                {
                    k: (v - offset if k == "at" else v)
                    for k, v in e.items()
                    if not (k == "before" and e["kind"] == "rescue-decision")
                }
                for e in r["events"]
            ],
        ]
    )


def compare(m, pack):
    for (seed, seat, v), r in pack.items():
        if v == "plain":
            require(
                r["normalized"] == pack[seed, seat, "follow"]["normalized"],
                "neutral preparation changed the battle",
            )
        if v in ("early", "retreat", "wait"):
            parent = pack[seed, seat, "follow"]
            require(
                parent["prefix"] == r["prefix"], "activation leaked outside the room"
            )
        if v == "refused" and not pack[seed, seat, "follow"]["offered"]:
            require(
                r["tape"] == pack[seed, seat, "follow"]["tape"], "future consent leaked"
            )
        if v == "fixed-dragon" and not pack[seed, seat, "follow"]["moved"]:
            require(
                r["tape"] == pack[seed, seat, "follow"]["tape"], "future travel leaked"
            )
        if v == "no-reaction" and not pack[seed, seat, "follow"]["exposure"]:
            require(
                r["tape"] == pack[seed, seat, "follow"]["tape"],
                "unused option changed the world",
            )


MEASURES = (
    "prepaid",
    "pendingDelivery",
    "waitingAlone",
    "lowWithWatch",
    "safeNow",
    "lostWing",
    "wardUsed",
    "sawReleaseThenLoss",
    "noActive",
    "allDead",
    "openWithThreat",
    "openWithoutThreat",
    "retreated",
    "atRisk",
    "stable",
    "reached",
    "allEntered",
    "gaveWarning",
    "waited",
    "frontLeaderDown",
    "aliveAtDoor",
    "unbound",
    "stillFree",
    "cleared",
    "item",
    "waitEligible",
    "late",
    "low",
    "high",
    "unresolved",
    "alive",
    "secure",
    "positive",
    "exposure",
    "reacted",
    "interrupted",
    "ritual",
    "ritualStopped",
    "due",
    "targets",
    "moved",
    "blink",
    "blast",
    "slots",
    "ninthUsed",
    "healed",
    "wish",
    "lost",
    "returned",
    "attempts",
    "costDI",
)


def tables(batches, decision):
    by = defaultdict(Counter)
    contrasts = defaultdict(Counter)
    net = defaultdict(Counter)
    cases = []
    for m, pack in batches.items():
        if m in decision["quarantined"]:
            continue
        compare(m, pack)
        for (seed, seat, v), record in pack.items():
            r = record["row"]
            cases.append(r)
            scope = r["panel"], m
            base = pack[seed, seat, "follow"]["row"]
            gains = by[scope, r["seat"], v]
            gains.update(n=1, **{k: r[k] for k in MEASURES})
            if not seat:
                ref = pack[seed, True, v]["row"]
                net[scope, v].update(
                    n=1,
                    reached=r["reached"] - ref["reached"],
                    clear=r["cleared"] - ref["cleared"],
                    released=r["unbound"] - ref["unbound"],
                    releasedAndSafe=int(r["stillFree"] and r["cleared"])
                    - int(ref["stillFree"] and ref["cleared"]),
                    lostAfterRelease=r["sawReleaseThenLoss"]
                    - ref["sawReleaseThenLoss"],
                    delivered=r["item"] - ref["item"],
                    fieldOnly=r["low"] - ref["low"],
                    observedWatch=r["lowWithWatch"] - ref["lowWithWatch"],
                    low=r["low"] - ref["high"],
                    high=r["high"] - ref["low"],
                    secureLow=r["secure"] - ref["alive"],
                    secureHigh=r["alive"] - ref["secure"],
                )
            if v != "follow":
                contrasts[scope, r["seat"], v].update(
                    n=1,
                    enteredOnlyHere=r["reached"] > base["reached"],
                    enteredOnlyFollow=r["reached"] < base["reached"],
                    freedOnlyHere=r["unbound"] > base["unbound"],
                    freedOnlyFollow=r["unbound"] < base["unbound"],
                    clearOnlyHere=r["cleared"] > base["cleared"],
                    clearOnlyFollow=r["cleared"] < base["cleared"],
                    deliveredOnlyHere=r["item"] > base["item"],
                    deliveredOnlyFollow=r["item"] < base["item"],
                    sameTrace=record["tape"] == pack[seed, seat, "follow"]["tape"],
                )
    require(
        all(x["n"] == 64 for t in (by, contrasts, net) for x in t.values()),
        "missing denominator",
    )

    def tab(d):
        return csv(
            [
                dict(panel=p, grid=m, seat=s, variant=v, **r)
                for ((p, m), s, v), r in sorted(d.items())
            ]
        )

    return {
        "cases.csv": csv(cases),
        "groups.csv": tab(by),
        "changes.csv": tab(contrasts),
        "pairs.csv": csv(
            [
                dict(panel=p, grid=m, variant=v, **r)
                for ((p, m), v), r in sorted(net.items())
            ]
        ),
    }


def render(editions, rows, prior=None):
    groups = {m: {} for m in grid.MODES}
    counts = {m: Counter() for m in grid.MODES}
    problems = {}
    if prior is not None:
        for m in grid.MODES:
            counts[m].update({tuple(k): v for *k, v in prior[m]})

    def accept():
        for q, x in store.validate_paths(editions, rows):
            m = q["mode"]
            k = q["seed"], q["control"], q["variant"]
            require(k not in groups[m], "duplicate opening")
            r = x["observation"]
            if prior is None:
                for *dims, hits in geometry(m, r):
                    counts[m][tuple(dims)] += hits
            try:
                audit.inspect(m, k, {**r, "request": q})
            except grid.RangeConflict as issue:
                problems[m, k] = str(issue)
                groups[m][k] = None
            else:
                summary = observe(q, r)
                groups[m][k] = {
                    "row": summary,
                    "normalized": without_delay(q, r),
                    "tape": r["tape"],
                    "prefix": prefix(r),
                    "offered": any(
                        e["kind"] == "return-attempt" and not e["stopped"]
                        for e in r["events"]
                    ),
                    "ranges": r["geometry"]["ranges"],
                    "exposure": summary["exposure"],
                    "moved": summary["moved"],
                }
            yield x

    data = store.pack(editions, accept())

    def check(m, k, r):
        if k == ("coverage",):
            for (x, y, z, feet), total in counts[m].items():
                grid.consistent(
                    total > 0 and combat.span(m, [x, y, z]) == feet, "range mismatch"
                )
            if not any(mm == m for mm, _ in problems):
                require(
                    sum(counts[m].values()) == sum(x["ranges"] for x in r.values()),
                    "partial counts",
                )
        elif (m, k) in problems:
            raise grid.RangeConflict(problems[m, k])

    selected = grid.choose(
        {m: {**g, ("coverage",): g} for m, g in groups.items()}, check
    )
    data.update(tables(groups, selected))
    data["ranges.json"] = encode(
        {m: [[*k, v] for k, v in sorted(c.items())] for m, c in counts.items()}
    )
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "runs": sum(map(len, groups.values())),
            "grid": selected,
            "files": {n: sha(b) for n, b in data.items()},
            "checks": {n: sha((HERE / n).read_bytes()) for n in FILES},
        }
    )
    return data


def verify(path=PUBLIC):
    data = render(*store.restore(path), json.loads((path / "ranges.json").read_bytes()))
    require(
        set(data) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == b for k, b in data.items()),
        "damaged campaign",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=4, type=Path)
    a = p.parse_args()
    if a.generate:
        first, second, preparation, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external folder required",
        )
        data = render(*store.raw(first, second, preparation))
        for k, b in data.items():
            write(out / k, b)
        result = json.loads(data["summary.json"])
    else:
        result = verify()
    print(result["runs"], result["grid"])
