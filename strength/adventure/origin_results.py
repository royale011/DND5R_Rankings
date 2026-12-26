"""Replace only the archived bow hand. Preserve each matched fighter and the independently replayed reserve."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure import same_origin as trial
from strength.adventure import style_report as parent
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/common-origin-20261226"
TAPE = "archers.jsonl.xz"
read = parent.read


def routes(name):
    base = parent.history(name)
    return base | {"archer": digest([base["archer"], trial.stamp()])}


def join(original, candidate):
    first, seat, group = original
    new, slot, archers = candidate
    old = [r for r in group if r[0] == "archer"]
    require(
        first == new
        and slot == seat
        and len(archers) == len(parent.GROUPS)
        and all(x[:4] == y[:4] for x, y in zip(old, archers, strict=True)),
        "changed team, order or allocation",
    )
    return [first, seat, [group[0], *archers, *[r for r in group if r[0] == "front"]]]


def replacement(folder):
    with (
        lzma.open(parent.PUBLIC / read.TAPE) as earlier,
        lzma.open(folder / TAPE) as now,
    ):
        for x, y in zip(earlier, now, strict=True):
            yield join(json.loads(x), json.loads(y))


def compute(folder):
    reports = parent.summarize(
        *read.paired_runs(replacement(folder), alternate=True), routes=routes
    )
    # The retained role and the reserve are common records, not additional replications.
    for row, base in zip(
        reports["outcomes"], data(parent.PUBLIC / "outcomes.csv"), strict=True
    ):
        if row["style"] != "archer":
            require({k: str(v) for k, v in row.items()} == base, "changed comparison")
    keys = ("grid", "batch", "exit", "repeat", "left", "right")
    crossed = []
    samples = data(parent.PUBLIC / "pairs.csv")
    for b, e in zip(samples, reports["pairs"], strict=True):
        require(
            all(str(e[k]) == b[k] for k in keys) and str(e["front"]) == b["front"],
            "lost match",
        )
        if e["repeat"] != read.study.N:
            continue
        crossed.append(
            {
                **{k: e[k] for k in keys},
                "before": b["point"],
                "after": e["point"],
                "beforeBow": b["archer"],
                "afterBow": e["archer"],
                "front": e["front"],
                "beforeReversal": b["matchedFlip"],
                "afterReversal": e["matchedFlip"],
                "changedDirection": int(parent.F(b["point"]) * e["point"] < 0),
                "rankEligible": False,
            }
        )
    require(len(crossed) == 180, "partial panel")
    return reports | {"contrasts": crossed}


def stamp(folder):
    return {
        "script": sha(Path(__file__).read_bytes()),
        "trial": trial.stamp(),
        "roles": {k: routes(k) for k in parent.GROUPS},
        "earlier": sha((parent.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
        "data": sha((folder / TAPE).read_bytes()),
    }


def publish(root, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (root / "inputs.txt").read_bytes() == encode(trial.stamp()),
        "external scratch and bound producer",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((root / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, z) for k, z in compute(out).items()]
    (out / "evidence.json").write_bytes(encode(stamp(out) | {"tables": tables}) + b"\n")


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    tables = meta.pop("tables")
    require(encode(meta) == encode(stamp(folder)), "wrong inputs")
    for (k, z), (name, n, h) in zip(compute(folder).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(z) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{k: str(v) for k, v in q.items()} for q in z],
            "changed summary",
        )
    return sum(t[1] for t in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
