"""Run the prior 4C engine for each material branch, checking the full original receipt."""

import json
import lzma
import sys
import time
from collections import Counter
from pathlib import Path

import branch
import bridge
import bridgecheck as old
import library
import play
import receipts

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent
GOLD = ROOT / "docs/work-notes/options-20261228/cases.json.xz"
SOURCE = "95419648891211a7e54b9a96dd4ede99754cbbc53de0ea5789fea31d5e760f52"
IDS = "2cd42853953102d8f844747acbc3a2003791069a5fbfba2ae0edabc2445c7563"


def expected():
    require(checksum(GOLD) == SOURCE, "recheck independent inputs")
    return json.loads(lzma.decompress(GOLD.read_bytes()))["bridge"]


def launch(cache, root, where, mode, limit=False):
    require(
        mode in ("faces", "dice", "backwards", "packed", "plain", "single", "swap"),
        "unknown scope",
    )
    old.safety(where)
    where.mkdir()
    meta = play.read(root / "ids.json")
    require(
        checksum(root / "ids.json") == IDS
        and checksum(root / "run.mjs") == meta["driver"],
        "unaudited decision",
    )
    body = (root / "run.mjs").read_text()
    start = body.index("const allowHelp=process.argv[7]")
    code = where / "roll.mjs"
    text = old.edit(
        body[:start],
        "proof, item.owner, +joint];",
        "proof, item.owner, +joint,{log:[a.session.verificationHeader(),...prefix],tail:item.tail}];",
    )
    code.write_text(text + (HERE / "last_die.inc").read_text())
    style = "alone" if mode == "single" else "support"
    if mode == "plain":
        code = root / "run.mjs"
    table, _ = library.validate(cache, "4C", branch.CACHE)
    tasks = old.cartesian(table, "team", style == "support")
    positions = []
    jobs = []
    for key, arms in sorted(tasks.items()):
        unit = root / "runners" / meta["map"][key]
        ids = bridge.index(unit)
        slots = sorted({r["slot"] for r in arms})
        positions.extend(slots)
        for n in range(8 if not limit else 1):
            chosen = [a for a in arms if a["slot"] in slots[n::8]]
            if limit:
                chosen = chosen[:240]
            if mode in ("backwards", "swap"):
                chosen.reverse()
            idx = str(len(jobs))
            raw = where / (idx + ".json")
            raw.write_bytes(encode(chosen))
            jobs.append(
                Job(
                    idx,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(code),
                        str(raw),
                        str(unit),
                        encode(ids).decode(),
                        "audit",
                        "group",
                        style,
                        str(where / (idx + ".gz")),
                    ],
                    timeout=620,
                    env={
                        "SHARE_UNUSED": "yes" if mode in ("packed", "swap") else "no",
                        "CROSS_FACES": "no" if mode == "dice" else "yes",
                    },
                )
            )
    require(len(positions) == 40 and len(set(positions)) == 40, "wrong cohorts")
    t = time.perf_counter()
    runs = run_jobs(jobs, 16)
    seconds = time.perf_counter() - t
    tally = []
    stats = Counter()
    for r in runs:
        require(
            not r.error and not r.exitcode and not r.timed_out,
            (r.key, r.stderr.decode(errors="replace")[-1100:]),
        )
        for i, face, die, data, *mark in play.data(where / (r.key + ".gz")):
            require(table[i]["request"] == data["q"], "opening changed")
            vals = receipts.bridge_one(data, i, face, die, "team")
            stats[mark[0] if mode != "plain" else "live"] += 1
            tally.append(vals)
    prior = expected()["team-" + style]
    if limit:
        active = {(r[0], r[1], r[2]) for r in tally}
        prior = [r for r in prior if tuple(r[:3]) in active]
    a, b = sorted(tally), sorted(prior)
    require(len(a) == len(b), "missing positions")
    for left, right in zip(a, b, strict=True):
        require(
            left == right,
            (left[:3], right[:3], [k for k in range(10) if left[k] != right[k]]),
        )
    data = {
        "slots": len(tally),
        "seconds": seconds,
        "work": [r.elapsed for r in runs],
        "summary": dict(stats),
        "proof": digest(a),
        "mode": mode,
        "rankEligible": False,
    }
    (where / "stats.json").write_bytes(encode(data))
    print(
        mode,
        len(tally),
        round(seconds, 3),
        round(sum(data["work"]), 2),
        stats,
        flush=True,
    )


if __name__ == "__main__":
    launch(*map(Path, sys.argv[1:4]), sys.argv[4], len(sys.argv) > 5)
