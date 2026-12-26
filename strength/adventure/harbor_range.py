"""Controlled sight-range changes at the same points after a real approach."""

import argparse
import json
from pathlib import Path

from . import aid_edition as old
from . import harbor_matching as matching
from . import stone_days as driver
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

MODES = ("edge", "square", "alternating", "square-screened")
SUBJECT = "Wizard:10:0:0:0:0"
SOURCES = (
    (
        "book/book-xphb.json",
        "/bookData/0/data/1/entries/16/entries/3/entries/5/entries/2",
        "fb0a7e1131d771212d28aefe447bab7c856b08ecc1520b1bb90d49d3e6bda83d",
    ),
    (
        "book/book-xdmg.json",
        "/bookData/0/data/1/entries/9/entries/5/entries/7",
        "656be9ec2cbc5d9d17208f763833a6e44e3cad74bb85380c4a93278eb8b0179f",
    ),
    (
        "book/book-xphb.json",
        "/bookData/0/data/10/entries/1/entries/16",
        "0d68f4e63b536479dd089051870063749062fb347b4eb645dd45f5a9a9bb6248",
    ),
    (
        "bestiary/bestiary-xmm.json",
        "/monster/5",
        "1f5cf64fdd0758f9a6b2d89aba35f762cb3ac6145adee51e03b492b4314c7709",
    ),
    (
        "adventure/adventure-drde-bts.json",
        "/adventureData/0/data/1/entries/7/entries/0/images/0",
        "04607395420f1669b8804444c8b0b47dcfc6aacf8bfe3b7e28e371d099214e1b",
    ),
)


def sources():
    for file, pointer, stamp in SOURCES:
        row = json.loads((ROOT / "5etools-src/data" / file).read_bytes())
        for t in pointer.split("/")[1:]:
            row = row[int(t)] if t.isdecimal() else row[t]
        require(digest(row) == stamp, "review room and range rules")
    # Region membership is only a check against accidentally using another
    # room. The viewer's polygon specifies neither the hoard nor line of sight.
    (p,) = [r["points"] for r in row["mapRegions"] if r["area"] == "2e6"]
    for i, j in [
        (20, 10),
        (29, 13),
        (29, 16),
        (27, 12),
        (25, 11),
        (24, 10),
        (32, 18),
        (31, 20),
        (30, 22),
    ]:
        x = i * 10.91 * row["width"] / 900
        y = j * 10.92 * row["height"] / 1166
        require(
            sum(
                (v > y) != (w > y) and x < (c - u) * (y - v) / (w - v) + u
                for (u, v), (c, w) in zip(p, p[1:] + p[:1])
            )
            % 2
            == 1,
            "outside B13 region",
        )
    return {"map": matching.MAP_SHA, "sources": [list(v) for v in SOURCES]}


def jobs(mode):
    require(mode in MODES, "unknown range condition")
    rows = []
    for q in matching.schedule([SUBJECT], "slope"):
        if q["world"]["partner"] != matching.pairs.team.REF:
            continue
        cover = "total" if mode == "square-screened" else "three-quarters"
        rows.append(dict(q, world=dict(q["world"], b13Cover=cover)))
    return rows


def branch(work, parent, mode):
    require(mode in MODES, "unknown range condition")
    d = work / parent
    files = {k: (d / k).read_bytes() for k in verify_bundle(d, parent)}
    files["harbor_range.mjs"] = (HERE / "harbor_range.mjs").read_bytes()
    rule = mode.split("-")[0]
    install(
        files,
        "storm.mjs",
        [
            (
                "import {guideChecks}",
                "import {sightRange} from './harbor_range.mjs';\nimport {guideChecks}",
            ),
            (
                "blind=(p.senses??[]).includes('Blindsight 60 ft.')&&d<=60;",
                f"""reading=g.id==='Sablewing'?sightRange(g.point,coords[zone],'{rule}'):d,
         blind=(p.senses??[]).includes('Blindsight 60 ft.')&&reading<=60;""",
            ),
            (
                "distanceFt:d,cover,blindsight:blind",
                "distanceFt:d,reading,cover,blindsight:blind",
            ),
        ],
    )
    install(
        files,
        "harbor_rolls.mjs",
        [("d.stealthDC, d.found]", "d.stealthDC, d.found,d.reading]")],
    )
    return old.seal(work, files)


def run(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "ranges.json").exists(),
        "external work required",
    )
    records = json.loads((work / "teams.json").read_bytes())
    matches = json.loads((work / "matched.json").read_bytes())
    (guest,) = [r["edition"] for r in records["groups"] if SUBJECT in r["subjects"]]
    groups = [r for r in matches["groups"] if r["parent"] == guest]
    require([g["placement"] for g in groups] == list(matching.PLACES), "wrong route")
    out = []
    evidence = sources()
    for group in groups:
        for mode in MODES:
            tasks = jobs(mode)
            d = branch(work, group["edition"], mode)
            print(group["placement"], mode, d.name, len(tasks), flush=True)
            destination = work / (group["placement"] + "-" + mode + ".jsonl")
            if destination.exists():
                rows = list(map(json.loads, destination.read_bytes().splitlines()))
            else:
                rows = driver.jobs(
                    [*driver.NODE, str(d / "verify.mjs"), str(d)], tasks, workers, 2
                )
            verify_bundle(d, d.name)
            require(
                [(x["seed"], x["label"]) for x in rows]
                == [(x["world"]["seed"], x["label"]) for x in tasks],
                "wrong timer",
            )
            if not destination.exists():
                write(destination, driver.lines(rows))
            out.append(
                {
                    "parent": group["edition"],
                    "placement": group["placement"],
                    "mode": mode,
                    "edition": d.name,
                    "records": digest(rows),
                    "plan": digest(tasks),
                }
            )
    write(
        work / "ranges.json",
        encode({"entries": out, "evidence": evidence, "rankEligible": False}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.workers)
