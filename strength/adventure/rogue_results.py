"""New full rotations for a fixed comparison. Later outcomes cannot select a policy."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import rogue_holdout as trial
    from . import skirmish_report as study
else:
    import rogue_holdout as trial
    import skirmish_report as study

PUBLIC = ROOT / "docs/work-notes/rogue-confirm-20261226"
TAPE = "independent.jsonl.xz"


def assess(raw, case, stats):
    seed, slot, pack, rows = raw
    require(
        seed == case[0]
        and slot == case[1].index(0)
        and len(pack) == 4
        and pack[0] >= 0,
        "changed opening",
    )
    observed = {}
    for (grid, option), (plan, idx, row) in zip(
        product(study.base.archive.GRIDS, trial.OPTIONS), rows, strict=True
    ):
        label, name, arm = option
        hero = name == trial.previous.SWORD
        require(
            plan == label and idx == (292 if hero else 271) and row[:2] == [grid, arm],
            "wrong role",
        )
        trace = defaultdict(Counter)
        entries = study.points(slot, row, "both" if hero else "parent", trace)
        for site, u in entries.items():
            observed[grid, label, hero, site] = u
            straight = observed[grid, "aim", hero, site]
            peer = observed[grid, label, False, site]
            if label == "aim":
                require(not u["engagedStart"], "switched tactic")
            if not u["engagedStart"]:
                require(u == straight, "changed without taking a step")
            if not u["firedStart"] and not (
                label == "pressure" and u["engagedStart"] != peer["engagedStart"]
            ):
                require(u == peer, "unexplained difference")
            for b in ("all", str(seed // 10000)):
                c = stats[grid, label, site, b, hero]
                c.update(u)
                c["higher"] += u["lower"] > peer["lower"]
                c["worse"] += u["lower"] < peer["lower"]
                c["switchPlus"] += u["lower"] > straight["lower"]
                c["switchMinus"] += u["lower"] < straight["lower"]
                c["againstRogue"] += u["lower"] - peer["lower"]
                c["againstAim"] += u["lower"] - straight["lower"]
                c["rescueChange"] += int(
                    u["lower"] == peer["lower"]
                    and any(u[k] != peer[k] for k in study.base.archive.FIELDS)
                )
                for k in study.base.archive.FIELDS:
                    c[k + "Diff"] += u[k] - peer[k]
                if site == "road":
                    places = ("trail", "station")
                else:
                    places = ("den", "mouth", "overhang")
                for (_, _, room), v in trace.items():
                    if room in places:
                        for k in (
                            "duel",
                            "opportunity",
                            "saved",
                            "dash",
                            "leave",
                            "closeFeet",
                            "backFeet",
                        ):
                            c["used_" + k] += v[k]


def tabulate(folder):
    totals = defaultdict(Counter)
    with lzma.open(folder / TAPE) as f:
        for case, line in zip(trial.draws(), f, strict=True):
            try:
                assess(json.loads(line), case, totals)
            except Exception as exc:
                raise ValueError(case[0]) from exc
    result = []
    for (g, policy, task, b, hero), c in sorted(totals.items()):
        n = c["starts"]
        k = n * (8 if task == "road" else 1)
        require(
            n == (572 if b == "all" else 286)
            and sum(c[i] for i in study.base.archive.FIELDS) == 4 * k
            and c["lower"] <= c["upper"]
            and (not c["used_closeFeet"] or policy == "step"),
            "partial or voluntary advance",
        )
        result.append(
            dict(
                grid=g,
                plan=policy,
                task=task,
                batch=b,
                subject="swash" if hero else "rogue",
                n=n,
                denominator=k * (12 if task == "road" else 1),
                **{
                    v: c[v]
                    for v in (
                        "engagedStart",
                        "firedStart",
                        "attackStart",
                        "positionStart",
                        "used_duel",
                        "used_opportunity",
                        "used_saved",
                        "used_dash",
                        "used_leave",
                        "used_closeFeet",
                        "used_backFeet",
                        "first",
                        "arrived",
                        "finish",
                        "unresolved",
                        "higher",
                        "worse",
                        "rescueChange",
                        "switchPlus",
                        "switchMinus",
                        "againstRogue",
                        "againstAim",
                        *study.base.archive.FIELDS,
                        *[k + "Diff" for k in study.base.archive.FIELDS],
                        "lower",
                        "upper",
                    )
                },
                rankEligible=False,
            )
        )
    require(len(result) == 108, "missing arm")
    return result


def inputs(folder):
    return {
        "stamp": trial.stamp(),
        "checker": sha(Path(__file__).read_bytes()),
        "validation": [sha(Path(p.__file__).read_bytes()) for p in (study, study.base)],
        "roster": sha(encode(trial.draws())),
        "source": study.base.sources(),
        "trace": sha((folder / TAPE).read_bytes()),
        "rankEligible": False,
    }


def publish(src, out):
    require(
        (src / "inputs.txt").read_bytes() == encode(trial.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    info = inputs(out)
    info["table"] = save(out, "observed", tabulate(out))
    (out / "evidence.json").write_bytes(encode(info) + b"\n")


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    name, n, h = meta.pop("table")
    require(
        encode(inputs(folder)) == encode(meta)
        and name == "observed.csv"
        and sha((folder / name).read_bytes()) == h,
        "wrong setting",
    )
    rows = tabulate(folder)
    require(
        n == len(rows)
        and data(folder / name)
        == [{k: str(v) for k, v in row.items()} for row in rows],
        "changed result",
    )
    return n


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
