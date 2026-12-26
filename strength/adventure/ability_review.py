"""Publish reproducible observational evidence with no score export."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure import ability_outcomes as study
from strength.adventure import ability_paths as paths
from strength.adventure import ability_sources as sources
from strength.adventure import ability_summary as summary
from strength.adventure import longsword_station
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import longsword_results as swords
else:
    import longsword_results as swords

PUBLIC = ROOT / "docs/work-notes/ability-review-20261226"
LIST = "sources.json.xz"
FILES = {
    study.OPEN: study.trial.stamp,
    study.FORT: study.repeat.stamp,
    swords.FIRST: swords.sword.stamp,
    swords.SECOND: longsword_station.stamp,
}
CHECKS = {
    "fighter": (23, 24, 26, 30, 35, 38, 40, 41),
    "monk": (36, 37, 39, 40, 50, 51, 56),
    "barbarian": (25, 29),
}


def fingerprint(folder):
    baseline = [
        Path(__file__),
        *(Path(t.__file__) for t in (sources, study, summary, paths, swords)),
        *study.PRIOR,
        *sources.PAIRS,
    ]
    require(all(p.is_file() for p in baseline), "missing dependency")
    names = study.rules
    mobs = {
        **{uid: names.battle.monster(uid) for uid in names.battle.INDEX},
        **{
            uid: read(
                "bestiary/bestiary-"
                + ("aud" if uid in (names.army.DANCER, names.army.R) else "xmm")
                + ".json",
                f"/monster/{i}",
            )
            for uid, i in names.army.MONSTERS.items()
        },
    }
    return {
        "rankEligible": False,
        "level": 13,
        "trialShares": {"eachPatrolMember": 1, "allianceAndHandoff": 9, "total": 12},
        "grids": study.GRIDS,
        "openings": 572,
        "repeats": list(summary.REPEATS),
        "sourceRoster": 85,
        "endpoints": sha((study.exit_confirm.PUBLIC / "evidence.json").read_bytes()),
        "prior": {
            p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in baseline
        },
        "tapes": {k: sha((folder / k).read_bytes()) for k in (*FILES, LIST)},
        "code": {k: fun() for k, fun in FILES.items()},
        "creatures": {uid: [names.creature(uid), digest(t)] for uid, t in mobs.items()},
        "classes": {
            c: {
                str(i): digest(read("class/class-" + c + ".json", f"/classFeature/{i}"))
                for i in indexes
            }
            for c, indexes in CHECKS.items()
        },
    }


def compute(folder):
    with lzma.open(folder / LIST) as f:
        rows = sources.inspect_rows(json.load(f))
    return (
        rows
        | paths.summarize(study.read_all(folder), summary.measure)
        | swords.total(folder)
    )


def gather(work, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "use new external folder",
    )
    require(len(work) == 4, "need all data")
    out.mkdir()
    for (key, signature), source in zip(FILES.items(), work, strict=True):
        require(
            (source / "inputs.txt").read_bytes() == encode(signature()),
            "wrong producer",
        )
        require(
            {p.name for p in source.glob("*.json")}
            == {f"{j}.json" for j in range(572)},
            "partial data",
        )
        with lzma.open(out / key, "wb", preset=4) as f:
            for j in range(572):
                f.write((source / f"{j}.json").read_bytes() + b"\n")
    with lzma.open(out / LIST, "wb", preset=4) as f:
        f.write(encode(sources.candidates()))


def publish(work, out):
    gather(work, out)
    tables = compute(out)
    checks = [save(out, k, rows) for k, rows in tables.items()]
    (out / "evidence.json").write_bytes(
        encode(fingerprint(out) | {"tables": checks}) + b"\n"
    )


def verify(folder=PUBLIC):
    basis = json.loads((folder / "evidence.json").read_bytes())
    sheets = basis.pop("tables")
    require(
        encode(basis) == encode(fingerprint(folder)), "source, tape or program mismatch"
    )
    results = compute(folder)
    for (table, rows), (name, n, h) in zip(results.items(), sheets, strict=True):
        require(
            name == table + ".csv"
            and n == len(rows)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(v) for k, v in row.items()} for row in rows],
            "wrong rows: " + table,
        )
    return {name: len(rows) for name, rows in results.items()}


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 5:
        publish(args[:-1], args[-1])
    else:
        print(verify(*args))
