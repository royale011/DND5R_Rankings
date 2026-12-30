"""B6: a carried rapier and, separately, a second supplied quiver. Diagnostics only."""

import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

from strength.adventure import chain_catalog, field_edition, seagrow_check, seagrow_limits as limits
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha, tree
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
PINS = {
    "Quiver": (
        "items.json",
        "/item/1786",
        "bc8ff60934b73132968d68d9d6baf3b79ad4740c7fc50664047d92ee2201cb49",
    ),
    "Arrows (20)": (
        "items-base.json",
        "/baseitem/7",
        "f6cc8fa608fd86b395a82e44239d6404db41786297f39879c54155984c830857",
    ),
}


def supply():
    rows = {}
    for name, (file, pointer, signature) in PINS.items():
        r = chain_catalog.read(file, pointer)
        require(digest(r) == signature and r["source"] == "XPHB" and r["name"] == name, "supply changed")
        rows[name] = dict(sourceRef=f"5etools-src/data/{file}#{pointer}", cp=r["value"], weight=r["weight"])
    return rows


def change(f, before, after):
    s = f.read_text()
    require(s.count(before) == 1, "unexpected kit binding " + before)
    f.write_bytes(s.replace(before, after).encode())


def edition(parent, folder, extra):
    field_edition.verify(parent)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        dest = Path(tmp) / "trial"
        shutil.copytree(parent, dest)
        (dest / "manifest.json").unlink()
        scripts = dest / "adventure"
        shutil.copyfile(HERE / "fungi_blade.mjs", scripts / "fungi_blade.mjs")
        policy = scripts / "fungi_policy.mjs"
        change(
            policy, "import {rangeStep}", "import {bladeStep} from './fungi_blade.mjs';\nimport {rangeStep}"
        )
        mark = "??rangeStep(view,moveOffer)"
        change(policy, mark, mark + "??bladeStep(view,moveOffer)")
        if extra:
            path = scripts / "fungi-binding.json"
            rules = json.loads(path.read_bytes())
            gear = supply()
            rules["gear"]["Quiver"] = gear["Quiver"]
            path.write_bytes(encode(rules))
            room = scripts / "fungi.mjs"
            change(room, "stock={arrows:20}", "stock={arrows:40}")
            change(
                room,
                "    gearBy.set(id,kit);",
                """    if(i===3){
      lend(id,'Arrows (20)','extra-arrows',20);
      lend(id,'Quiver','extra-quiver');
    }
    gearBy.set(id,kit);""",
            )
            # The original arrows and the reserve travel with their owner.
            # Do not expose the extra quiver as an additional strong tool.
            turns = scripts / "fungi_turns.mjs"
            check = "position('Arrows (20)').holder===ids[i]"
            change(
                turns,
                "stock.arrows>0&&" + check,
                "stock.arrows>0&&"
                + check
                + "&&position('extra-arrows').holder===ids[i]&&position('extra-quiver').holder===ids[i]",
            )
        manifest = encode(tree(dest))
        path = folder / sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        dest.rename(path)
        field_edition.verify(parent)
        field_edition.verify(path)
        return path.name


def trials(source, previous, rows):
    require(len(rows) == len(previous["results"]) == len(source["results"]) == 4096, "partial replay")
    out = []
    for i, (x, prior, y) in enumerate(zip(source["results"], previous["results"], rows, strict=True)):
        require(i == prior["index"] == y["index"], "wrong case")
        base = prior["step"]
        a, b = y["blade"], y["spare"]
        require((b is not None) == (a["shots"] == 20), "unmatched arrow count")
        require(a["shots"] <= 20 and (b is None or 20 <= b["shots"] <= 40), "extra arrows")
        if not a["advance"]:
            require(all(a[k] == v for k, v in base.items()), "unchanged strategy drift")
        if not base["verified"]:
            require(a["shots"] == 20 and y["dry"], "unexpected unresolved case")
        # Retain the original when the extra gear was never studied. Only
        # report results on the paired subset for the resupply experiment.
        out.append(
            dict(
                index=i,
                pursuit=x["pursuit"],
                key=x["key"],
                part=x["part"],
                seed=x["seed"],
                policy=x["policy"],
                geometry=x["geometry"],
                armor=x["armor"],
                start=limits.status(base),
                blade=limits.status(a),
                advance=a["advance"],
                rapier=a["melee"],
                heat=a["heat"],
                shots=a["shots"],
                dead=sum(z["dead"] for z in a["hp"]),
                rogueDead=a["hp"][3]["dead"],
                spare=limits.status(b) if b else None,
                spareShots=b["shots"] if b else None,
                spareDead=sum(z["dead"] for z in b["hp"]) if b else None,
                spareRogueDead=b["hp"][3]["dead"] if b else None,
            )
        )
    return out


def run(base, workers):
    require(not base.is_relative_to(ROOT), "external scratch only")
    source = load(seagrow_check.INPUT)
    info = base / "limits/limits.json.gz"
    previous = load(info)
    require(previous["inputs"] == sha(seagrow_check.INPUT.read_bytes()), "wrong combat inputs")
    limits.summarize(source, previous["results"])
    folder = base / "kit"
    folder.mkdir()
    parents = previous["paths"]["step"]
    paths = {
        m: {k: edition(base / "limits" / p, folder, m == "spare") for k, p in parents.items()}
        for m in ("blade", "spare")
    }
    js = HERE / "seagrow_kit.mjs"
    spec = dict(
        rankEligible=False,
        prior=sha(info.read_bytes()),
        supply=supply(),
        parents=parents,
        paths=paths,
        scripts={p.name: sha(p.read_bytes()) for p in [js, Path(__file__), HERE / "fungi_blade.mjs"]},
    )
    (folder / "targets.json").write_bytes(
        encode(dict(**spec, rows=source["results"], previous=previous["results"]))
    )
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(js), str(folder), str(i), str(workers)), timeout=1800)
        for i in range(workers)
    ]
    for x in run_jobs(tasks, workers):
        require(
            not x.error and not x.exitcode and not x.timed_out,
            str((x.key, x.error, x.stderr.decode(errors="replace")[-1100:])),
        )
    results = sorted(
        [r for i in range(workers) for r in json.loads((folder / f"worker-{i}.json").read_bytes())],
        key=lambda r: r["index"],
    )
    output = trials(source, previous, results)
    path = folder / "kit.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=output[0], lineterminator="\n")
        w.writeheader()
        w.writerows(output)
    save(folder / "kit.json.gz", dict(**spec, results=results, summary=sha(path.read_bytes())))
    print(len(output))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), int(sys.argv[2]))
