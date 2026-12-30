"""Untouched paired controls on the previously unseen road census."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_openings as start
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

old = start.old


def launch(out, folder, tag, h, qs, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "physical cores, external only",
    )
    out.mkdir(parents=True, exist_ok=True)
    base = folder / "programs" / h
    verify_bundle(base, h)
    stamp = {"code": h, "questions": digest(qs)}
    stamp_name = tag + "-inputs"
    if not (out / (stamp_name + ".gz")).is_file():
        record(out, stamp_name, stamp)
    require(load(out, stamp_name) == stamp, "new batch at old address")
    if not (out / (tag + ".gz")).is_file():
        data = []
        for i in range(0, len(qs), 126):
            part = qs[i : i + 126]
            name = tag + "-part" + str(i)
            if not (out / (name + ".gz")).is_file():
                record(out, name, old.f.engine.run_block(base, part, n))
            rows = load(out, name)
            require([x["q"] for x in rows] == part, "changed part")
            print(tag, i, len(rows), flush=True)
            data.extend(rows)
        record(out, tag, data)
    verify_bundle(base, h)
    rows = load(out, tag)
    require([x["q"] for x in rows] == qs, "missing calls")
    print("complete", tag, len(rows), flush=True)
    return rows


def run(home, prior, work, n):
    codes = old.anchor(prior)
    out = work / "ordinary"
    chosen = start.choices(home, work / "starts")
    for key in old.pool.KEYS:
        cases = chosen[key]
        qs = [x[-1] for x in cases]
        for phase in ("aid", "faces"):
            tag = phase + "-" + key
            data = launch(out, prior / "pool", tag, codes[tag], qs, n)
            if phase == "aid":
                for row, (snapshot, _, _) in zip(data, cases, strict=True):
                    require(
                        snapshot["won"]
                        == (row["road"]["finished"] and not row["road"].get("lost")),
                        "road changed",
                    )
                qs = [q for x in data for q in old.pool.complement(x)]


if __name__ == "__main__":
    run(*(Path(i) for i in sys.argv[1:4]), int(sys.argv[4]))
