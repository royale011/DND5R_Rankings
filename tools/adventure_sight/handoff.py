"""A late, newly requested capability must invalidate an earlier safe grouping."""

import sys
from collections import Counter
from itertools import product
from pathlib import Path

import adapt
import batch
import bench
import fire
import play

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.storage import checksum


def create(src, dest):
    batch.check(dest)
    require(
        checksum(src / "setup.json")
        == "dcc8273a14caf7bfef466d1f089793613df980df11b69bd6d1c5a4d7c8572078",
        "changed scope",
    )
    dest.mkdir()
    f = bench.load(src / "setup.json")
    k = next(n for n in f["units"] if n.startswith("road/"))
    files = opened(src / f["units"][k])
    key = "adventure/steading_turns.mjs"
    edit = bench.edit
    text = edit(
        files[key].decode(),
        " function regular(_,i){",
        (adapt.HERE / "backup.inc").read_text() + "\n function regular(_,i){",
    )
    text = edit(
        text,
        "  let choice=delta.light(v,chooseSteading(v));",
        "  let choice=delta.light(v,chooseSteading(v));\n  if(handoff(r,v,choice))return true;",
    )
    text = edit(
        text,
        " return Object.freeze({actors:rows.map(",
        " return Object.freeze({handoff:()=>structuredClone(choiceProbe),actors:rows.map(",
    )
    files[key] = text.encode()
    program = seal(dest, files)
    tab = src / "3A.mjs"
    require(checksum(tab) == f["driver"]["3A"], "observer")
    driver = edit(
        tab.read_text(),
        "assert.equal(now(),splitAt);\nconst fork",
        """assert.equal(now(),splitAt);
const entry=digest([now(),party(),plan.ledger,history.map(e=>{
 if(!e.view||!Object.hasOwn(e.view,'coverageGaps'))return e;
 return {...e,view:{...e.view,coverageGaps:null}};
})]);
const fork""",
    )
    driver = edit(
        driver,
        "send(job.file,answer);",
        "send(job.file,{...answer,entry,duty:reg.handoff()});",
    )
    dst = dest / "3A.mjs"
    dst.write_text(driver)
    (dest / "setup.json").write_bytes(
        encode(
            {
                "driver": {"3A": checksum(dst)},
                "units": {k: program.name},
                "rules": fire.pin(),
                "rankEligible": False,
            }
        )
    )
    print("bound", checksum(dest / "setup.json"), flush=True)


def pairs():
    return [(i, i + 1) for i in range(500, 516, 2)]


def units(key):
    # Profiles 0, 1 and 3 of the ordinary wizard. The scout instead of the
    # wizard is the control with a different companion role.
    which = (0,) if key == "scout" else (0, 1, 3)
    return [(ix, (w, c, 0, 0)) for ix, w, c in product(pairs(), which, (0, 1))]


def execute(cache, src, dest, key, sample):
    tasks = units(key)
    if sample:
        tasks = tasks[:12]
    bench.execute(cache, src, dest, "3A", "Cleric", tasks, per=2, options={"ACT0": key})
    report = Counter()
    for pair, h in tasks:
        for i in pair:
            u = play.data(batch.file(dest, i, h))
            p = u["duty"]
            u["value"]["record"]
            report[h[:2], bool(p["read"]), p["spent"][1] if p["spent"] else None] += 1
            if h[1]:
                a = play.data(batch.file(dest, i, (h[0], 0, 0, 0)))
                require(u["entry"] == a["entry"], "first sortie mismatch")
    print(report, flush=True)


if __name__ == "__main__":
    j, cache = map(Path, sys.argv[1:3])
    if sys.argv[3] == "setup":
        create(j / "common", j / sys.argv[4])
    else:
        execute(cache, j / sys.argv[4], j / sys.argv[5], sys.argv[3], len(sys.argv) > 6)
