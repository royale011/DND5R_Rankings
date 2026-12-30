"""Check whether an apparently decisive quiver rests on an immobile opponent."""

import csv
import json
from pathlib import Path
import shutil
import sys
import tempfile

from strength.adventure import field_edition, seagrow_kit as kit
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
        shutil.copyfile(HERE / "fungi_pursuit.mjs", area / "fungi_pursuit.mjs")
        f = area / "fungi_turns.mjs"
        kit.change(
            f, "import {bindCommands}", "import {detour} from './fungi_pursuit.mjs';\nimport {bindCommands}"
        )
        kit.change(
            f,
            "if(!paths.length)return;",
            """if(!paths.length){
          const path=detour(old,t.xy,others.map(o=>o.xy),limit,distance);
          if(!path)return;
          r.xy=path.to;
          note({action:'movement',actorId:r.id,from:old,...path,limit});
          return;
        }""",
        )
        manifest = encode(tree(dest))
        path = folder / sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        dest.rename(path)
        field_edition.verify(parent)
        field_edition.verify(path)
        return path.name


def indices(src, prev):
    # All active pursuit cells, plus matched stationary guards on each
    # geometry as negative controls, never as additional active attempts.
    active = [i for i, r in enumerate(src) if r["pursuit"] == "active"]
    controls = [
        next(
            i
            for i, r in enumerate(src)
            if r["pursuit"] == "hold" and r["key"] == k and r["geometry"] == g and prev[i]["dry"]
        )
        for k in ["regular", "translation"]
        for g in ["near", "deep"]
    ]
    require(len(active) == 2048 and len(set(controls)) == 4, "wrong case count")
    return sorted(active + controls, key=lambda i: (not prev[i]["dry"], i))


def review(src, previous, results):
    keys = indices(src, previous)
    require(sorted(keys) == [z["index"] for z in results], "wrong pursuit cohort")
    out = []
    for y in results:
        i = y["index"]
        x = src[i]
        p = previous[i]
        a = y["blade"]
        b = y["spare"]
        require(
            p["index"] == i and (b is not None) == (bool(p["spare"]) or a["shots"] == 20), "unpaired kit"
        )
        require(x["pursuit"] == "active" or not a["turns"], "guard became pursuer")
        if not a["turns"]:
            require(all(v == p["blade"][k] for k, v in a.items() if k in p["blade"]), "drift without detour")
        if b:
            require(b["loan"] - a["loan"] == 200, "wrong supply budget")
        out.append(
            dict(
                index=i,
                **{k: x[k] for k in ("pursuit", "key", "part", "seed", "policy", "geometry", "armor")},
                originalStall=p["dry"],
                turns=a["turns"],
                snakes=a["snakes"],
                first=a["first"],
                before=kit.limits.status(p["blade"]),
                after=kit.limits.status(a),
                shots=a["shots"],
                beforeDead=sum(v["dead"] for v in p["blade"]["hp"]),
                dead=sum(v["dead"] for v in a["hp"]),
                spareBefore=kit.limits.status(p["spare"]) if p["spare"] else None,
                spareAfter=kit.limits.status(b) if b else None,
                spareShots=b["shots"] if b else None,
                spareDead=sum(v["dead"] for v in b["hp"]) if b else None,
            )
        )
    return out


def run(base, workers):
    require(not base.is_relative_to(ROOT), "external scratch only")
    source = load(kit.seagrow_check.INPUT)
    k = base / "kit/kit.json.gz"
    p = load(k)
    first = base / "limits/limits.json.gz"
    require(p["prior"] == sha(first.read_bytes()), "unmatched kit study")
    kit.trials(source, load(first), p["results"])
    folder = base / "pursuit"
    folder.mkdir()
    paths = {
        m: {k: edition(base / "kit" / name, folder) for k, name in v.items()} for m, v in p["paths"].items()
    }
    js = HERE / "seagrow_pursuit.mjs"
    spec = dict(
        rankEligible=False,
        prior=sha(k.read_bytes()),
        paths=paths,
        scripts={p.name: sha(p.read_bytes()) for p in [js, Path(__file__), HERE / "fungi_pursuit.mjs"]},
    )
    (folder / "targets.json").write_bytes(
        encode(
            dict(
                **spec,
                rows=source["results"],
                previous=p["results"],
                indices=indices(source["results"], p["results"]),
            )
        )
    )
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(js), str(folder), str(i), str(workers)), timeout=1800)
        for i in range(workers)
    ]
    for x in run_jobs(tasks, workers):
        require(
            not x.error and not x.exitcode and not x.timed_out,
            str((x.key, x.error, x.stderr.decode(errors="replace")[-1200:])),
        )
    results = sorted(
        [r for i in range(workers) for r in json.loads((folder / f"worker-{i}.json").read_bytes())],
        key=lambda r: r["index"],
    )
    output = review(source["results"], p["results"], results)
    path = folder / "pursuit.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=output[0], lineterminator="\n")
        w.writeheader()
        w.writerows(output)
    save(folder / "pursuit.json.gz", dict(**spec, results=results, summary=sha(path.read_bytes())))
    print(len(output))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), int(sys.argv[2]))
