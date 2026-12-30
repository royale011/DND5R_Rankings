"""Can a real cantrip conserve slots when only one threat and a prisoner remain?"""

import json
import sys
import tempfile
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import captive_order as order
from . import captive_report as table
from . import captive_signal as signal
from . import grid_policy as grid
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest, verify_bundle

trial = order.trial
ARMS = ("ordinary", "able")


def build(dest, parent):
    files = opened(parent)
    dest.mkdir(exist_ok=True)
    install(
        files,
        trial.ed.ROOM,
        [
            (
                "    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);",
                """    const saveSlot=current==='road'&&i===0&&!!prisoner&&active().length===1&&
        day.party.every(able)&&a.slots.some(Boolean)&&range<=60;
    if(saveSlot)(observed.reserve??=[]).push({at:frame.now,target:t.id,range,slots:a.slots.slice()});
    if(i===0&&range<=120&&!saveSlot){const rank=cast(i,'Magic Missile',1);""",
            )
        ],
    )
    return seal(dest, files)


def eligible(x):
    # Only a scheduling superset. One witnessed captive and two other
    # defeated foes are necessary before the wizard can change a spell.
    if x["checkpoint"]["capture"] is None:
        return False
    fallen = 0
    for room, actor, attack, _, _, _, after in x["combat"]:
        if room != "road":
            continue
        if fallen >= 2 and actor == "wizard" and attack == "Magic Missile":
            return True
        if after == 0:
            fallen += 1
    return False


def requests(g):
    return {
        trial.addr(x) + (x["q"]["captive"]["flight"],): x
        for rows in g.values()
        for x in rows.values()
        if eligible(x)
    }


def run(baseline, out, n):
    require(0 < n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir(exist_ok=True)
    code = build(out / "programs", baseline / "programs" / load(baseline, "links")["main"]).name
    versions = {"main": code}
    if (out / "links.gz").exists():
        require(load(out, "links") == versions, "different rules")
    else:
        record(out, "links", versions)
    batch = requests(signal.action.parents(baseline, "full"))
    for k in ("living", "fighting"):
        qs = [x["q"] for key, x in batch.items() if key[-1] == k]
        print(k, len(qs), flush=True)
        if (out / (k + ".gz")).exists():
            continue
        record(out, k, trial.ed.grid.play(out, versions, qs, "full", n))


def slot(x):
    c = x["checkpoint"]
    return c["arrival"]["body"][0][3][0] if "arrival" in c else None


def casts(x):
    return sum(r[0] == "road" and r[2] == "Magic Missile" for r in x["combat"])


def survival(x):
    saved = [
        i
        for (i, location), p in zip(x["final"], x["remaining"], strict=True)
        if location == "village" and not p[2]
    ]
    dead = sum(p[2] for p in x["remaining"])
    return {
        "safe": len(saved),
        "seat": int("wizard" in saved),
        "others": len(saved) - int("wizard" in saved),
        "missing": 4 - len(saved) - dead,
        "open": int(x["goals"][1] is None and not x["guide"]["dead"] and dead < 4),
    }


def pair(arm, x, y):
    touched = y["checkpoint"].get("reserve", [])
    if touched:
        a = next(
            n
            for n, z in enumerate(y["combat"])
            if z[:3] == ["road", "wizard", "Ray of Frost"] and z[3] == touched[0]["target"]
        )
        require(
            x["combat"][:a] == y["combat"][:a]
            and x["combat"][a][:4] == ["road", "wizard", "Magic Missile", touched[0]["target"]],
            "inconsistent spell opportunity",
        )
        require(x["checkpoint"]["capture"] == y["checkpoint"]["capture"], "premature change")
    else:
        require(y == x, "changed without a cast")
    q = x["q"]
    old, new = survival(x), survival(y)
    return {
        **{field + "Delta": new[field] - old[field] for field in old},
        "arm": arm,
        "grid": q["grid"],
        "level": q["level"],
        "seed": q["seed"],
        "switched": len(touched),
        "standard": casts(x),
        "careful": casts(y),
        "slotsBefore": slot(x),
        "slotsAfter": slot(y),
        "started": int(x["checkpoint"]["openH6"]),
        "reached": int(y["checkpoint"]["openH6"]),
        "usual": int(x["delivered"]),
        "held": int(y["delivered"]),
        "deathsBefore": sum(v[2] for v in x["remaining"]),
        "deathsAfter": sum(v[2] for v in y["remaining"]),
        "proof": digest(y),
    }


def basis(out):
    return {
        "order.json": sha((out / "order.json").read_bytes()),
        "captive_resource.py": sha(Path(__file__).read_bytes()),
    }


def report(baseline, work, out):
    require(all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (baseline, work, out)), "external")
    book = order.public(out)
    code = load(work, "links")["main"]
    verify_bundle(work / "programs" / code, code)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        require(
            build(Path(tmp), baseline / "programs" / book["programs"]["main"]).name == code,
            "unsealed spell choice",
        )
    group = signal.action.parents(baseline, "full")
    for arm in ARMS:
        key = arm + "-full"
        require(digest(load(baseline, key)) == book["inputs"][key][1], "changed opening")
    pending = requests(group)
    fresh = {}
    for k in ("living", "fighting"):
        raw = load(work, k)
        require(
            [t["q"] for t in raw] == [x["q"] for j, x in pending.items() if j[-1] == k], "unmatched spell"
        )
        for x in raw:
            order.audit_initiative(x)
            table.audit.inspect(x, "full", "reserve")
            fresh[(*trial.addr(x), k)] = x
    checks = {m: {} for m in grid.MODES}
    rows = []
    for arm in ARMS:
        for (level, seed, mode), x in group[arm].items():
            z = (level, seed, mode, x["q"]["captive"]["flight"])
            y = fresh.get(z, x)
            checks[mode][arm, level, seed] = y
            rows.append(pair(arm, x, y))
    verified = grid.choose(checks, table.audit.geometry)
    summary = []
    for mode, level in product(grid.MODES, (1, 2)):
        cases = [r for r in rows if r["grid"] == mode and r["level"] == level]
        a, b = ([t for t in cases if t["arm"] == arm] for arm in ARMS)
        require(len(a) == len(b) == 256 and [t["seed"] for t in a] == [t["seed"] for t in b], "pairing")
        both = [(x, y) for x, y in zip(a, b, strict=True) if x["started"] and y["started"]]
        gains = [(x, y) for x, y in both if y["usual"] > x["usual"]]
        for arm, group_rows in zip(ARMS, [a, b], strict=True):
            common = [r for r in group_rows if r["started"] and r["reached"]]
            summary.append(
                {
                    "grid": mode,
                    "level": level,
                    "arm": arm,
                    "n": len(group_rows),
                    "bothAtCave": len(both),
                    "flightSlots": sum(y["slotsBefore"] - x["slotsBefore"] for x, y in both),
                    "flightGains": len(gains),
                    "withMore": sum(y["slotsBefore"] > x["slotsBefore"] for x, y in gains),
                    "changed": sum(bool(r["switched"]) for r in group_rows),
                    "castDelta": sum(r["careful"] - r["standard"] for r in group_rows),
                    "bothAfter": len(common),
                    "slotDelta": sum(r["slotsAfter"] - r["slotsBefore"] for r in common),
                    "delivered": sum(r["usual"] for r in group_rows),
                    "conserved": sum(r["held"] for r in group_rows),
                    "up": sum(r["held"] > r["usual"] for r in group_rows),
                    "down": sum(r["held"] < r["usual"] for r in group_rows),
                    **{
                        k + "Delta": sum(r[k + "Delta"] for r in group_rows)
                        for k in ("safe", "seat", "others", "missing", "open")
                    },
                    "deadDelta": sum(r["deathsAfter"] - r["deathsBefore"] for r in group_rows),
                }
            )
    meta = {
        "basis": basis(out),
        "parent": book["programs"]["main"],
        "program": code,
        "executed": len(fresh),
        "raw": digest(list(fresh.values())),
        "rankEligible": False,
        "geometry": verified,
        "primary": table.primary(book, {"reserve": verified}),
        "files": [save(out, "cost", rows, compress=True), save(out, "spells", summary)],
    }
    (out / "cost.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    public(out)


def public(out=table.PUBLIC):
    book = order.public(out)
    obj = json.loads((out / "cost.json").read_text())
    require(
        obj["rankEligible"] is False
        and obj["parent"] == book["programs"]["main"]
        and obj["basis"] == basis(out)
        and obj["primary"] == table.primary(book, {"reserve": obj["geometry"]})
        and {k: n for k, n, _ in obj["files"]} == {"cost.csv.gz": 2048, "spells.csv": 8},
        "unverified spell",
    )
    for k, n, h in obj["files"]:
        require(sha((out / k).read_bytes()) == h and len(table.data(out / k)) == n, "bad evidence")
    return obj


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(*(Path(z) for z in sys.argv[2:]))
    else:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
