"""XPHB crossing control and a fresh, isolated rescue comparison on each cohort."""

import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

from strength.adventure import (
    field_edition,
    seagrow_pursuit as chase,
    temple_return as temple,
    fungi_edition,
)
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha, tree
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def edition(parent, folder):
    field_edition.verify(parent)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        dest = Path(tmp) / "trial"
        shutil.copytree(parent, dest)
        (dest / "manifest.json").unlink()
        area = dest / "adventure"
        shutil.copyfile(HERE / "fungi_crossing.mjs", area / "fungi_crossing.mjs")
        turn = area / "fungi_turns.mjs"
        change = chase.kit.change
        change(turn, "import {detour}", "import {crossing} from './fungi_crossing.mjs';\nimport {detour}")
        mark = "const path=detour(old,t.xy,others.map(o=>o.xy),limit,distance);"
        change(
            turn,
            mark,
            """const occupants=others.map(o=>({point:o.xy,id:o.id,down:o.i!==undefined&&day.party[o.i].hp===0&&!day.party[o.i].dead}));
          const path=crossing(old,t.xy,occupants,limit,distance)??detour(old,t.xy,others.map(o=>o.xy),limit,distance);""",
        )
        manifest = encode(tree(dest))
        path = folder / sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        dest.rename(path)
        field_edition.verify(parent)
        field_edition.verify(path)
        return path.name


def jobs(js, root, num, prefix):
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(js), str(root), str(i), str(num)), timeout=1800)
        for i in range(num)
    ]
    for x in run_jobs(tasks, num):
        require(
            not x.error and not x.exitcode and not x.timed_out,
            str((x.key, x.error, x.stderr.decode(errors="replace")[-1200:])),
        )
    return sorted(
        [r for i in range(num) for r in json.loads((root / f"{prefix}-{i}.json").read_bytes())],
        key=lambda r: (r["index"], r.get("mode", "")),
    )


def eligible(x):
    return (
        x["verified"]
        and bool(x["active"])
        and len(x["hp"]) == 4
        and all(z["hp"] == 0 and z["stable"] and not z["dead"] for z in x["hp"])
    )


def review(src, p, r):
    require(len(r) == len(p) == 2052 and len({w["index"] for w in r}) == 2052, "incomplete crossing replay")
    out = []
    for v, w in zip(p, r, strict=True):
        i = w["index"]
        require(v["index"] == i, "wrong opening")
        a, b = v["blade"], w["outcome"]
        x = src[i]
        require(w["cross"] >= 0 and (w["first"] is not None) == bool(w["cross"]), "unknown crossing")
        if not w["cross"]:
            require(all(a[k] == u for k, u in b.items()), "changed without crossing")
        require(x["pursuit"] == "active" or not w["cross"], "changed guard")
        out.append(
            dict(
                index=i,
                **{k: x[k] for k in ("pursuit", "key", "part", "geometry", "policy", "armor", "seed")},
                cross=w["cross"],
                before=chase.kit.limits.status(a),
                after=chase.kit.limits.status(b),
                beforeDead=sum(z["dead"] for z in a["hp"]),
                dead=sum(z["dead"] for z in b["hp"]),
                shots=b["shots"],
                rescueBefore=eligible(a),
                rescueAfter=eligible(b),
            )
        )
    return out


def run(base, workers):
    require(not base.is_relative_to(ROOT), "external scratch only")
    src = load(chase.kit.seagrow_check.INPUT)["results"]
    prior = base / "pursuit/pursuit.json.gz"
    p = load(prior)
    folder = base / "crossing"
    folder.mkdir()
    spec = dict(
        rankEligible=False,
        prior=sha(prior.read_bytes()),
        sources={k: fungi_edition.RECORDS[k][2] for k in ("creature-space", "unconscious")},
        paths={k: edition(base / "pursuit" / n, folder) for k, n in p["paths"]["blade"].items()},
        scripts={
            f.name: sha(f.read_bytes())
            for f in [
                Path(__file__),
                HERE / "fungi_crossing.mjs",
                HERE / "seagrow_crossing.mjs",
                temple.HERE / "temple_return.py",
                temple.HERE / "temple_return.mjs",
            ]
        },
    )
    (folder / "targets.json").write_bytes(encode(dict(**spec, rows=src, previous=p["results"])))
    result = jobs(HERE / "seagrow_crossing.mjs", folder, workers, "worker")
    out = review(src, p["results"], result)
    path = folder / "crossing.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out[0], lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    rescue = {}
    for tag, root, choices, experiment, field in (
        ("detour", base / "pursuit", p["paths"]["blade"], p["results"], "blade"),
        ("cross", folder, spec["paths"], result, "outcome"),
    ):
        workspace = folder / tag
        workspace.mkdir()
        parents = {k: temple.assemble(root / n, workspace).name for k, n in choices.items()}
        cases = []
        for entry in experiment:
            i = entry["index"]
            x = src[i]
            z = entry[field]
            if x["pursuit"] != "active" or not eligible(z):
                continue
            cases.append(
                dict(
                    **{k: x[k] for k in ("key", "seed", "geometry", "policy", "armor")},
                    index=i,
                    terminal=True,
                    opened=z["opened"],
                    delivery=z["delivered"],
                    dead=[],
                    remaining=len(z["active"]),
                )
            )
        (workspace / "targets.json").write_bytes(encode(dict(parents=parents, cases=cases)))
        controls = jobs(temple.HERE / "temple_return.mjs", workspace, workers, "party")
        require(len(controls) == 4 * len(cases), "missing rescue scenario")
        rescue[tag] = dict(parents=parents, ids=[r["index"] for r in cases], rows=controls)
    save(
        folder / "crossing.json.gz",
        dict(**spec, results=result, summary=sha(path.read_bytes()), rescue=rescue),
    )
    print(len(out), len(rescue["detour"]["ids"]), len(rescue["cross"]["ids"]))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), int(sys.argv[2]))
