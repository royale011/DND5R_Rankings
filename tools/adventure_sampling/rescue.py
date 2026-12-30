"""Hold out alternate rescue seeds. A block includes both waves, full card shares and both rulers."""

import csv
import gzip
import itertools
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_deal as trial
from strength.adventure import lily_shares as shares
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = ROOT / "strength/adventure"
SIGNED = shares.PUBLIC / "blocks.csv.gz"
ID = shares.DETAIL
REF = 337
PEOPLE = tuple(i for i in ID if i != REF)
MODES = ("square", "alternating")


def handles(where):
    with gzip.open(SIGNED, "rt", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    require(
        len(rows) == 1024 and all(r["rankEligible"] == "False" for r in rows), "blocks"
    )
    return {
        (int(v["series"]), int(v["i"]), v["mode"], int(v["batch"]), int(v["id"])): v
        for v in rows
    }


def setup(root, temp):
    people, volume, doses = (root / name for name in ("people", "volume", "doses"))
    script = HERE / "lily_deal.mjs"
    manifest, _ = trial.lily_rights.grants(people, volume)
    contract = doses / "contracts"
    doc = json.loads(
        (
            trial.lily_roles.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
        ).read_bytes()
    )
    require(
        digest(json.loads(contract.read_bytes())) == doc["assignments"], "stale choices"
    )
    json.loads((volume / "engines.json").read_bytes())
    packet = json.loads((people / "party.json").read_bytes())
    require(
        len(packet["teams"]) == 286
        and len(packet["rows"]) == 570
        and packet["rows"][REF][0] == "Ref",
        "party changed",
    )
    game, driver = trial.sim.prepare(temp)
    (temp / "grants").write_bytes(encode(manifest))
    return script, volume, people / "party.json", game, driver, contract


def dispatch(args, work, tasks, seed, workers=16):
    script, volume, people, game, driver, contract = args
    js = []
    for i, j, mode in tasks:
        key = f"{i}-{mode}-{j:02}"
        js.append(
            Job(
                key,
                [
                    "node",
                    str(script),
                    str(volume),
                    str(people),
                    str(game),
                    str(driver),
                    str(contract),
                    json.dumps([i]),
                    mode,
                    str(seed + 1000 * j),
                    str(work / (key + ".part")),
                ],
                timeout=900,
            )
        )
    logs = run_jobs(js, workers)
    for log in logs:
        require(
            not (log.error or log.exitcode or log.timed_out),
            log.key + " " + log.stderr.decode(errors="replace")[-620:],
        )
    return sum(z.elapsed for z in logs)


def read(work, ix, j, mode):
    rows = json.loads((work / f"{ix}-{mode}-{j:02}.part").read_bytes())
    require(
        [r["wave"] for r in rows] == [1, 2]
        and all((r["mode"], r["i"]) == (mode, ix) for r in rows),
        "shifted seed",
    )
    result = []
    for v in rows:
        key = v["choices"]
        for c in key:
            shares.valid(c["all"], 286)
        require(sum(F(c["p"]) for c in key) == 1, "missing card")
        result.append(
            [
                v["pairing"],
                str(sum(F(c["p"]) * c["all"]["equal"] for c in key) / (286 * 48)),
            ]
        )
    return result


def verify(work, seed, samples):
    truth = handles(work)
    for (ix, j, mode), rows in samples.items():
        for w, (stamp, n) in enumerate(rows, 1):
            r = truth[seed, ix, mode, w, j]
            require(
                stamp == r["matched"] and F(n) == F(r["declared"]),
                "unmatched arm or output",
            )


if __name__ == "__main__":
    base, where = map(Path, sys.argv[1:])
    t = time.perf_counter()
    args = setup(base, where)
    tasks = list(itertools.product(ID, [0], MODES))
    cost = dispatch(args, where, tasks, 56000000)
    verify(where, 56000000, {item: read(where, *item) for item in tasks})
    print(
        "whole first block",
        round(time.perf_counter() - t, 2),
        "occupied",
        round(cost, 2),
    )
