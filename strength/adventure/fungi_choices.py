"""Rebuild each visible tie and cone from the current B6 geometry."""

import json
import math
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import fungi_focus as f
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .validation import digest, encode, verify_bundle
from .veor_results import total

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/bell-20261220"
NUM = [
    "ties",
    "shifted",
    "cone",
    "tail",
    "waitTail",
    "fallDown",
    "gift",
    "delivered",
    "dead",
    "home",
    "fromCave",
    "open",
    "left",
    "unsure",
]


def inside(origin, direction, p):
    dx, dy = direction[0] - origin[0], direction[1] - origin[1]
    u, v = p[0] - origin[0], p[1] - origin[1]
    h = math.hypot(dx, dy)
    if not h:
        return False
    along = (u * dx + v * dy) / h
    return 0 < along <= 15 + 1e-8 and abs(u * dy - v * dx) / h <= along / 2 + 1e-8


def validate(r, mode, seed):
    stats = Counter()
    marked = set()
    for e in r["selection"]:
        k = e["actor"], e["round"], e["part"]
        require(k not in marked, "duplicate target draw")
        marked.add(k)
        if e["part"] == "down":
            require(mode == "compare" and e["actor"] == "fire-snake", "unexpected second decision")
            stats["waitTail"] += int(not e["keep"])
            continue
        options = {n: (x, y) for n, x, y, _ in e["options"]}
        require(len(options) == len(e["options"]), "duplicate seat")
        if e["part"] == "approach":
            live = options
        if e["part"] == "cone":
            require(mode == "compare" and e["actor"].startswith("drake-"), "wrong breath")
            expected = {i: p for i, p in live.items() if inside(e["point"], p, p)}
            require(expected == options, "different legal angles")
            counts = {i: sum(inside(e["point"], pos, p) for p in live.values()) for i, pos in options.items()}
            require(counts == {n: v for n, _, _, v in e["options"]}, "wrong cone count")
            ranks = {i: (-count, i != e["prior"]) for i, count in counts.items()}
            best = [n for n, k in ranks.items() if k == min(ranks.values())]
            stats["cone"] += int(e["prior"] != e["target"])
        else:
            gap = {i: math.dist(e["point"], p) for i, p in options.items()}
            best = [i for i, v in gap.items() if v <= min(gap.values()) + 1e-8]
            if e["part"] == "tail":
                require(
                    mode == "compare"
                    and e["actor"] == "fire-snake"
                    and e["prior"] not in options
                    and max(gap.values()) <= 5 + 1e-8,
                    "invalid second target",
                )
                stats["tail"] += 1
            else:
                require(e["prior"] in best, "not a nearest tie")
        require(sorted(best) == sorted(e["candidates"]), "wrong finalist")
        if mode == "order":
            require(e["die"] is None and e["prior"] == e["target"], "changed baseline")
        else:
            die = roll(seed, len(best), "target-tie", "1B", "B6", *k) if len(best) > 1 else None
            require(e["die"] == die and e["target"] == sorted(best)[(die or 1) - 1], "shifted die")
        stats["ties"] += int(len(best) > 1)
        stats["shifted"] += int(len(best) > 1 and e["prior"] != e["target"])
    require(
        not r["reroll"]
        and r["received"] in (None, 64800)
        and (r["delivered"] is None or r["received"] and r["delivered"] > r["received"]),
        "false delivery",
    )
    return stats


def gather(work):
    spec = json.loads((work / "openings.json").read_bytes())
    require(spec["records"] == f.battle.inputs(), "different openings")
    for h in spec["paths"].values():
        verify_bundle(work / h, h)
    files = list(work.glob("worker-*.jsonl"))
    n = len(files)
    require(1 <= n <= 16, "incomplete worker list")
    observations = []
    stamps = {}
    for j in range(n):
        sample = json.loads((work / f"worker-{j}.jsonl").read_bytes())
        for i, batch in zip(range(j, len(spec["records"]), n), sample, strict=True):
            case = spec["records"][i]
            stamps[i] = digest(batch)
            for mode in f.MODES:
                scenario = batch[mode]
                w = scenario["wait"]
                require((w["first"] is None) == (scenario["fuel"] is None), "unpaired fire choice")
                for policy in ("wait", "fuel"):
                    r = scenario[policy] or w
                    stats = validate(r, mode, case["seed"])
                    vals = {k: case[k] for k in ("key", "panel", "seed", "policy", "geometry")}
                    state = r["states"]
                    observations.append(
                        {
                            "index": i,
                            "arm": policy,
                            "mode": mode,
                            **vals,
                            "armor": int(case["armor"]),
                            **{k: stats[k] for k in NUM[:5]},
                            "fallDown": int(r["first"] is not None),
                            "gift": int(r["received"] is not None),
                            "delivered": int(r["delivered"] is not None),
                            "dead": state.count("D"),
                            "home": r["home"],
                            "fromCave": state.count("E") + state.count("A"),
                            "open": int(r["opened"] is not None),
                            "left": int(r["cutoff"]),
                            "unsure": state.count("U") + state.count("S"),
                            "state": state,
                            "trace": digest(r),
                        }
                    )
    require(len(stamps) == 3200, "incomplete openings")
    return (
        sorted(observations, key=lambda r: (r["index"], r["arm"], r["mode"])),
        digest([stamps[i] for i in range(len(stamps))]),
        spec["paths"],
    )


def pairs(data):
    index = {}
    for row in data:
        k = row["panel"], row["seed"], row["policy"], row["geometry"], row["arm"], row["mode"]
        g = index.setdefault(k, {})
        seat = row["key"], row["armor"]
        require(seat not in g, "repeated assignment")
        g[seat] = row
    out = []
    for (panel, seed, plan, room, arm, mode), g in index.items():
        b = g["reference", 0]
        for (key, armor), a in g.items():
            if key == "reference":
                continue
            row = {
                "part": panel,
                "key": key,
                "armor": armor,
                "arm": arm,
                "mode": mode,
                "seed": seed,
                "policy": plan,
                "geometry": room,
            }
            for k in ("gift", "delivered", "home", "dead", "unsure", "open"):
                row[k + "Full"] = a[k]
                row[k + "Ref"] = b[k]
                row[k + "Net"] = a[k] - b[k]
            out.append(row)
    return total(out, ["arm", "mode", "key", "armor"], list(out[0])[8:])


def build(work, dest):
    require(not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, dest)), "external only")
    data, pin, versions = gather(work)
    summary = total([{**v, "part": v["panel"]} for v in data], ["arm", "mode", "key", "armor"], NUM)
    dest.mkdir()
    m = {
        "input": pin,
        "versions": versions,
        "rankEligible": False,
        "raw": len(data),
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "fungi_choices.py",
                "fungi_aim.mjs",
                "fungi_focus.py",
                "fungi_focus.js.inc",
                "fungi_parent.py",
                "target_draw.mjs",
                "outpost_gate.mjs",
                "seagrow_blackout.mjs",
            )
        },
        "tables": [
            save(dest, "cave", data, compress=True),
            save(dest, "cave_summary", summary),
            save(dest, "cave_pair", pairs(data)),
        ],
    }
    (dest / "cave.json").write_bytes(encode(m) + b"\n")
    print(len(data), digest(m))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
