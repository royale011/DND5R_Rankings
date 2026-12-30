"""Replay the cap for every battle reaching round 24, then offer every team a range step."""

import csv
import json
from collections import Counter
from itertools import product
from pathlib import Path
import shutil
import sys
import tempfile

from strength.adventure import field_edition, seagrow_check
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha, tree
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
LIMIT = 96


def edition(parent, folder, move):
    field_edition.verify(parent)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        dest = Path(tmp) / "test"
        shutil.copytree(parent, dest)
        (dest / "manifest.json").unlink()
        scripts = dest / "adventure"
        f = scripts / "fungi_turns.mjs"
        s = f.read_text()
        marker = "options:{rounds:24,reach:30}"
        require(s.count(marker) == 1, "review original stop condition")
        f.write_bytes(s.replace(marker, marker.replace("24", str(LIMIT))).encode())
        if move:
            f = scripts / "fungi_policy.mjs"
            s = f.read_text()
            marker = "??{kind:'wait',status:'ready'};"
            require(s.count(marker) == 1, "review wait policy")
            s = "import {rangeStep} from './fungi_range.mjs';\n" + s.replace(
                marker, "??rangeStep(view,moveOffer)" + marker
            )
            f.write_bytes(s.encode())
            shutil.copyfile(HERE / "fungi_range.mjs", scripts / "fungi_range.mjs")
        manifest = encode(tree(dest))
        path = folder / sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        dest.rename(path)
        field_edition.verify(parent)
        field_edition.verify(path)
        return path.name


def status(x):
    # No resurrection or replacement adventurer in either of these two
    # level-two teams. A defeated stable group still needs a continuation.
    if x["received"] is not None:
        require(
            x["verified"] and x["opened"] is not None and x["received"] == 64800 and x["delivered"] == 94824,
            "unverified custody transfer",
        )
        return "gift"
    require(x["delivered"] is None, "return without receipt")
    if not x["verified"]:
        return "cutoff"
    hp = x["hp"]
    require(
        len(hp) == 4 and all(z["hp"] == 0 and (z["dead"] or z["stable"]) for z in hp),
        "new outcome needs review",
    )
    if all(z["dead"] for z in hp):
        # Both sides can die in the same fight. Clearing B6 is not a receiver.
        return "dead"
    require(bool(x["active"]), "stable survivors in a cleared room need recovery")
    return "exposed"


def summarize(source, result):
    original = source["results"]
    ids = [(*seagrow_check.key(x), x["pursuit"]) for x in original]
    require(len(original) == len(set(ids)) == len(result) == 4096, "partial trial")
    rows = []
    for i, (x, y) in enumerate(zip(original, result, strict=True)):
        require(y["index"] == i, "missing or duplicate replay")
        require((x["rounds"] == 24) == (y["extension"] is not None), "wrong continuation cohort")
        a, b = y["extension"] or x, y["step"]
        if y["extension"] is not None:
            require(x["rounds"] == 24 and y["prefix"] > 0, "changed combat prefix")
            if x["verified"]:
                require(
                    all(a[k] == x[k] for k in a if k != "at") and a["at"] - x["at"] in (0, 1),
                    "round boundary changed a resolved battle",
                )
        if not y["moves"]:
            require(all(b[k] == a[k] for k in b), "non-moving path drift")
        for v in [a, b]:
            require(0 < v["rounds"] <= LIMIT, "invalid limit")
        rows.append(
            dict(
                index=i,
                **{k: x[k] for k in ("pursuit", "key", "part", "policy", "geometry", "armor", "seed")},
                original=status(x),
                extended=status(a),
                step=status(b),
                steps=y["moves"],
                rounds=a["rounds"],
                movingRounds=b["rounds"],
                dead=sum(z["dead"] for z in a["hp"]),
                movingDead=sum(z["dead"] for z in b["hp"]),
            )
        )
    return rows


def run(base, workers):
    require(not base.is_relative_to(ROOT), "external scratch only")
    source = load(seagrow_check.INPUT)
    require(json.loads((base / "folders.json").read_bytes()) == source["parents"], "unmatched opening")
    folder = base / "limits"
    folder.mkdir()
    paths = {
        mode: {k: edition(base / p, folder, mode == "step") for k, p in source["parents"].items()}
        for mode in ("extension", "step")
    }
    script = HERE / "seagrow_limits.mjs"
    info = dict(
        rankEligible=False,
        inputs=sha(seagrow_check.INPUT.read_bytes()),
        parents=source["parents"],
        paths=paths,
        limit=LIMIT,
        scripts={p.name: sha(p.read_bytes()) for p in [script, Path(__file__), HERE / "fungi_range.mjs"]},
    )
    (folder / "inputs.json").write_bytes(encode(dict(**info, rows=source["results"])))
    tasks = [
        Job(
            str(i),
            ("node", "--v8-pool-size=1", str(script), str(folder), str(i), str(workers)),
            timeout=1800,
        )
        for i in range(workers)
    ]
    for x in run_jobs(tasks, workers):
        require(
            not x.error and not x.exitcode and not x.timed_out,
            str((x.key, x.error, x.stderr.decode(errors="replace")[-1100:])),
        )
    result = sorted(
        (r for i in range(workers) for r in json.loads((folder / f"worker-{i}.json").read_bytes())),
        key=lambda r: r["index"],
    )
    rows = summarize(source, result)
    path = folder / "limits.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    save(folder / "limits.json.gz", dict(**info, summary=sha(path.read_bytes()), results=result))
    for which, mode in product(("active", "hold"), ("original", "extended", "step")):
        print(which, mode, Counter(r[mode] for r in rows if r["pursuit"] == which))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), int(sys.argv[2]))
