"""Observe the real B6 control timeline. Do not insert an NPC or a free recovery."""

import csv
import gzip
import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.adventure import chain_catalog
from strength.adventure.departure.routine_runner import load
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
INPUT = ROOT / "docs/work-notes/routine-preparation-20261218/seagrow.json.gz"
PINS = {
    "/1/entries/4/entries/7/entries/3": "8130e70b016fcf999f6da95be7f7ff8b144c7ce3d98db5567b1f246f990c6222",
    "/2/entries/4/entries/0": "4bb8c27e207928662c0d9d95171be18e46b64893627420a4bbaa28b3b17681ff",
    "/2/entries/3/entries/6/entries/7": "fc3f2732445d0180198bdae29bd579df339b2fd46e071d6bc500d878b434fb38",
}


def key(r):
    return r["geometry"], r["policy"], r["armor"], r["seed"], r["key"]


def classify(rows):
    for path, code in PINS.items():
        require(
            digest(chain_catalog.read("adventure/adventure-dosi.json", "/adventureData/0/data" + path))
            == code,
            "source changed",
        )
    measured = load(INPUT)
    sealed = {key(r): r for r in measured["results"] if r["pursuit"] == "active"}
    require(set(sealed) == {key(x) for x in rows} and len(rows) == len(sealed) == 2048, "incomplete replay")
    for r in rows:
        x = sealed[key(r)]
        require(
            x["opened"] == r["opened"]
            and x["delivered"] == r["delivery"]
            and x["verified"] != r["unresolved"]
            and len(r["dead"]) == sum(m["dead"] for m in x["hp"])
            and len(x["active"]) == r["remaining"],
            "different initial outcome",
        )
        require(r["back"] is None or r["first"] is not None and r["back"] >= r["first"], "unbound revival")
        require(
            not r["terminal"]
            or (
                r["first"] is not None
                and not r["dead"]
                and all(r["stable"])
                and r["remaining"]
                and not r["unresolved"]
            ),
            "not four living unconscious PCs",
        )
        require(
            len(r["arrived"]) <= 1 and bool(r["arrived"]) == (r["opened"] is not None),
            "arrival does not settle work",
        )
        if r["arrived"]:
            w = r["arrived"][0]
            require(
                w["low"] > 0 and w["at"] <= r["opened"] and w["paid"] and not w["fell"],
                "incomplete worker handoff",
            )
    output = []
    for choice, policy in product(("regular", "translation"), ("both", "sweep", "rush")):
        xs = [r for r in rows if r["key"] == choice and policy in ("both", r["policy"])]
        workers = [m for x in xs for m in x["arrived"]]
        fallen = [r for r in xs if r["first"] is not None]
        output.append(
            dict(
                choice=choice,
                policy=policy,
                records=len(xs),
                approached=len(workers),
                sameTurn=sum(w["sameTurn"] for w in workers),
                hurtWaiting=sum(w["lostHP"] for w in workers),
                hostiles=sum(bool(w["foes"]) for w in workers),
                downTogether=len(fallen),
                ventAlreadyOpen=sum(r["openedAtCollapse"] for r in fallen),
                stoodAgain=sum(x["back"] is not None for x in fallen),
                laterDelivered=sum(x["delivery"] is not None for x in fallen),
                atEnd=sum(r["terminal"] for r in xs),
                lateDeaths=sum(bool(r["dead"]) for r in fallen),
                unknown=sum(r["unresolved"] for r in fallen),
            )
        )
    return output


def collect(work, out):
    require(not out.is_relative_to(ROOT), "external scratch")
    out.mkdir()
    rows = sorted(
        [x for f in (work / "contact-check").glob("*.json") for x in json.loads(f.read_bytes())], key=key
    )
    result = classify(rows)
    with (out / "contact.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(result[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(result)
    record = dict(
        rankEligible=False,
        inputs=sha(INPUT.read_bytes()),
        pins=PINS,
        results=rows,
        script=sha((HERE / "seagrow_check.mjs").read_bytes()),
        summary=sha((out / "contact.csv").read_bytes()),
    )
    (out / "contact.json.gz").write_bytes(gzip.compress(encode(record), mtime=0))
    print(result[0], result[3])


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    require(not root.is_relative_to(ROOT), "external scratch only")
    workers = int(sys.argv[2])
    (root / "contact-check").mkdir()
    tasks = [
        Job(
            str(i),
            ("node", "--v8-pool-size=1", str(HERE / "seagrow_check.mjs"), str(root), str(i), str(workers)),
            timeout=1300,
        )
        for i in range(workers)
    ]
    for r in run_jobs(tasks, workers):
        require(
            not (r.error or r.exitcode or r.timed_out),
            str((r.key, r.error, r.stderr.decode(errors="replace")[-600:])),
        )
    collect(root, root / "contact")
