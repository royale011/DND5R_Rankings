"""Select the whole potentially affected return, never just a late score."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import approach_runs as run
from . import approach_verify as early
from .approach_verify import keys as batches
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

I = run.I


def build(work, parent, solo):
    files = opened(parent)
    people = "atWork()" if solo else "ids"
    # Both the offer and the committed journey call this same function. The
    # four character seats remain stable. Followers must not spend a PC's time.
    run.ed.change(
        files,
        run.ed.ed.DAY,
        [
            (
                f"seconds:seconds+npc.standingDelay({people})",
                "seconds:seconds+npc.standingDelay(roster.filter(id=>ids.includes(id)))",
            )
        ],
    )
    return seal(work, files)


def programs(parent, codes, out, solo):
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    child = {k: build(root, parent / "programs" / v, solo).name for k, v in codes.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == child, "wrong travel program")
    else:
        record(out, "links", child)
    for code in child.values():
        verify_bundle(root / code, code)
    return child


def needs(x):
    # A dead actor can never be part of a later march. Check every reduced
    # roster, including when the delay ultimately was legitimate or zero.
    # Untouched runs end before any narrower declaration, or keep every PC.
    if not any(p[2] for p in x["remaining"]):
        return False
    c = x["checkpoint"]
    after = c.get("entered")
    if not after:
        return False
    # At the end of a failed negotiation or exchange a wounded party may not
    # even have started a return. Include all attempts from a secured room.
    return bool(
        x["guide"]["rescuedAt"] is not None
        or x["haul"].get("retreat")
        or any(l["at"] > after and l["to"] in ("threshold", "junction", "village") for l in x["haul"]["legs"])
    )


def before(x, y):
    require(
        x["q"] == y["q"]
        and x["combat"] == y["combat"]
        and x["front"] == y["front"]
        and x["first"] == y["first"]
        and x["reply"] == y["reply"]
        and x["checkpoint"] == y["checkpoint"],
        "retroactive correction",
    )
    leg = lambda v: [t for t in v["haul"]["legs"] if t["at"] <= x["checkpoint"]["entered"]]
    require(leg(x) == leg(y), "different first entry")
    require(
        [t["roster"] for t in x["haul"]["legs"]] == [t["roster"] for t in y["haul"]["legs"]],
        "return changed route; investigate",
    )
    dead = {t[0] for t in x["remaining"] if t[2]}
    changes = 0
    for a, b in zip(x["haul"]["legs"], y["haul"]["legs"], strict=True):
        loss = a["seconds"] - b["seconds"]
        require(loss in (0, 3) and (not loss or dead - set(a["roster"])), "unexpected travel adjustment")
        if loss:
            changes += 1
        if (b["from"], b["to"]) in (("junction", "village"), ("threshold", "junction")) and b["at"] > y[
            "checkpoint"
        ]["entered"]:
            require(b["seconds"] == b["delta"], "delayed by a non-traveler")
    return changes


def correct(out, codes, key, side, rows, n):
    cases = [x["q"] for x in rows if needs(x)]
    print(key, len(rows), len(cases), flush=True)
    name = key + "-return"
    if not (out / (name + ".gz")).exists():
        result = I.j.stage.ed.ed.grid.play(out, codes, cases, side, n) if cases else []
        record(out, name, result)
    revised = load(out, name)
    require([x["q"] for x in revised] == cases, "missing return")
    convert = {I.a.addr(x): x for x in revised}
    data = []
    details = []
    for x in rows:
        y = convert.get(I.a.addr(x), x)
        if needs(x):
            count = before(x, y)
            details.append(
                {
                    "run": key,
                    "side": side,
                    "level": x["q"]["level"],
                    "grid": x["q"]["grid"],
                    "seed": x["q"]["seed"],
                    "legs": count,
                    "before": x["haul"].get("safe"),
                    "after": y["haul"].get("safe"),
                    "prior": digest(x),
                    "current": digest(y),
                    "sameGoals": int(x["goals"] == y["goals"]),
                    "sameCrew": int(x["final"] == y["final"] and x["remaining"] == y["remaining"]),
                }
            )
        data.append(y)
    item = {"parent": digest(rows), "replay": digest(revised), "result": digest(data), "cases": details}
    if (out / (key + "-proof.gz")).exists():
        require(load(out, key + "-proof") == item, "receipt mismatch")
    else:
        record(out, key + "-proof", item)
    if (out / (key + ".gz")).exists():
        require(load(out, key) == data, "output changed")
    else:
        record(out, key, data)
    print(key, "verified", len(details), sum(r["legs"] > 0 for r in details), flush=True)


def replay(parent, caches, old, wagon, first, out, n):
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "physical cores, external")
    solo = programs(parent, load(parent, "links"), out, True)
    for arm, src, side in batches():
        name = f"{arm}-{src}-{side}"
        z = load(caches, name)
        rows = load(parent, name)
        require(
            z["programs"] == load(parent, "links") and z["raw"] == [len(rows), digest(rows)],
            "changed original",
        )
        correct(out, solo, name, side, rows, n)
    store = out / "joint"
    clock = old / "clock"
    links = load(clock, "deliver-links")
    require(links == I.a.runs.gate.public()["clock"]["deliver"], "changed whole route")
    joint = programs(clock, links, store, False)
    for src in I.BLOCKS:
        for side in I.SIDES:
            rows = list(early.delivered(old, wagon, first, src, side).values())
            correct(store, joint, f"deliver-{src}-{side}", side, rows, n)


if __name__ == "__main__":
    replay(*(Path(p) for p in sys.argv[1:7]), int(sys.argv[7]))
