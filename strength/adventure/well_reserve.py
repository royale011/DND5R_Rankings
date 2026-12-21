"""Spend the last low-level slot on ordinary offense or keep it for an unknown emergency."""

import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import well_grid as grid
from . import well_home as home
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
main = home.main


def build(work, parent):
    files = opened(parent)
    require(b"const wardFall=()=>protect" in files[grid.SCENE], "expected wizard seat")
    work.mkdir(exist_ok=True)
    install(
        files,
        grid.SCENE,
        [
            (
                "    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);",
                """    const conserve=i===0&&range<=120&&a.prepared.has('Magic Missile')&&
      a.slots.reduce((total,n)=>total+n,0)===1&&!a.slotTurn;
    if(conserve)frontLog.push({kind:'reserved',id:ids[i],room:current,round:frame.boundary.round,slots:a.slots.slice()});
    if(i===0&&range<=120&&!conserve){const rank=cast(i,'Magic Missile',1);""",
            )
        ],
    )
    return seal(work, files)


def run(parent, work, n):
    require(0 < n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external")
    work.mkdir()
    first = parent / "programs" / load(parent, "links")["main"]
    p = build(work / "programs", first)
    record(work, "links", {"main": p.name})
    rows = grid.play(work, {"main": p.name}, grid.cases("full"), "full", n)
    record(work, "hold", rows)
    print(len(rows), digest(rows))


def project(q):
    return q["level"], q["seed"], q["grid"]


def measurements(row, variant):
    q = row["q"]
    contact = next((v for v in row["log"] if v["type"] == "contact" and v["room"] == "h8"), None)
    events = [v for *_, v, _ in row["steps"] if v]
    seen = [v for v in events if v.get("action") == "lost-grip" and v["seen"]]
    h8 = contact["group"][0][3][0] if contact else 0
    skipped = [v for v in row["front"] if v["kind"] == "reserved"]
    require(all(sum(r["slots"]) == 1 and r["room"] in ("road", "h6") for r in skipped), "future information")
    team, _ = home.geo.audit.inspect(row, "full", variant)
    return {
        "panel": "initial" if main.panel(q["seed"]) in ("a", "b") else "repeat",
        "grid": q["grid"],
        "level": q["level"],
        "seed": q["seed"],
        "arm": variant,
        "refused": len(skipped),
        "changed": int(bool(skipped)),
        "missiles": sum(k[2] == "Magic Missile" for k in row["combat"]),
        "answered": int(row["answered"]),
        "reached": int(bool(contact)),
        "available": int(h8 > 0),
        "slots": h8,
        "seen": len(seen),
        "seenWithoutSlot": int(bool(seen) and not h8),
        "priorFall": sum(v["type"] == "self-arrest" for v in row["log"]),
        "wellFall": team["feather"],
        "delivered": team["delivered"],
        "dead": team["dead"],
        "safe": team["safe"],
        "open": team["open"],
        "proof": digest(row),
    }


def basis(out):
    return {
        "home.json": sha((out / "home.json").read_bytes()),
        "well_reserve.py": sha(Path(__file__).read_bytes()),
    }


def report(ground, parent, work, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external evidence")
    accepted = home.public(out)
    p = work / "programs" / load(work, "links")["main"]
    verify_bundle(p, p.name)
    with tempfile.TemporaryDirectory(dir=work) as d:
        require(
            build(Path(d), parent / "programs" / accepted["programs"]["main"]).name == p.name,
            "different reservation",
        )
    late = load(parent, "full")
    require(digest(late) == accepted["hashes"]["full"], "changed return")
    changed = {digest(t["q"]): t for t in late}
    arms = load(work, "hold")
    require([t["q"] for t in arms] == grid.cases("full"), "changed openings")
    before = load(ground, "full-exit")
    require(digest(before) == home.geo.public(out)["raw"]["full-exit"][1], "changed active arm")
    details = []
    batches = {m: {} for m in grid_policy.MODES}
    for x, b in zip(before, arms, strict=True):
        a = changed.get(digest(x["q"]), x)
        q = b["q"]
        mode = q["grid"]
        u, v = measurements(a, "spend"), measurements(b, "hold")
        if not v["changed"]:
            # The full return driver also stamps every successful descent.
            # The no-fall baseline has no such stamps. All other fields,
            # dice, actions, clocks and inventory must match exactly.
            trace = b if a is not x else dict(b, log=[e for e in b["log"] if e["type"] != "foot-arrival"])
            require(a == trace, "change without held slot")
        details.extend((u, v))
        home.geo.paired.study.check_draws(b, "event")
        batches[mode][q["level"], q["seed"]] = dict(
            b, front=[v for v in b["front"] if v["kind"] != "reserved"]
        )
    geometry = grid_policy.choose(batches, home.geo.geometry)
    tally = []
    for panel, gridname, level, arm in product(main.SETS, grid_policy.MODES, (1, 2), ("spend", "hold")):
        for part in ("all", "a", "b") if panel == "initial" else ("all", "c", "d"):
            selected = [
                r
                for r in details
                if (r["panel"], r["grid"], r["level"], r["arm"]) == (panel, gridname, level, arm)
                and part in ("all", main.panel(r["seed"]))
            ]
            s = Counter()
            for r in selected:
                s.update(
                    {
                        k: v
                        for k, v in r.items()
                        if k not in ("panel", "grid", "level", "arm", "seed", "proof")
                    }
                )
            require(
                len({r["seed"] for r in selected})
                == len(selected)
                == (48 if panel == "initial" else 128) * (2 if part == "all" else 1),
                "missing choice",
            )
            tally.append(
                dict(panel=panel, grid=gridname, level=level, part=part, arm=arm, n=len(selected), **s)
            )
    report = {
        "rankEligible": False,
        "basis": basis(out),
        "program": p.name,
        "hash": digest(arms),
        "grid": geometry,
        "files": [save(out, "slots", tally), save(out, "cost", details, compress=True)],
    }
    (out / "reserve.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=main.PUBLIC):
    base = home.public(folder)
    doc = json.loads((folder / "reserve.json").read_bytes())
    require(
        doc["basis"] == basis(folder)
        and not doc["rankEligible"]
        and doc["grid"]["primary"] == base["primary"],
        "changed reservation",
    )
    require({k: n for k, n, h in doc["files"]} == {"slots.csv": 48, "cost.csv.gz": 2816}, "incomplete")
    for file, n, h in doc["files"]:
        p = folder / file
        require(sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "bad hold data")
    return doc


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(*(Path(t) for t in sys.argv[2:]))
    else:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
