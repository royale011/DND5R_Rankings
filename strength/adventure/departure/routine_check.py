"""Held-out replay of the two apparent regressions. No new assignment after the die roll."""

import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

from strength.adventure.field_profiles import require
from strength.physical_workers import Job, run_jobs

from .routine_runner import SEEDS, get, load, save, trial

FRESH = (160037447, 901727561)


def inject(root, isolated):
    def update(name, old, new):
        p = root / "tier-adventure-days/trial" / name
        src = p.read_text()
        require(src.count(old) == 1, "drift: " + name)
        p.write_text(src.replace(old, new))

    if isolated:
        update(
            "actions.mjs",
            "  scout(ids,dc,opt={}){",
            """  scout(ids,dc,opt={}){
    // Pair the first map check independently of the later search and battle.
    // This stream changes no costs, actions or party state. The second scout
    // call in identify gets a distinct stream, not another shot at roll one.
    const saved=this.rd;
    const index=this.routineScouts=(this.routineScouts??0)+1;
    const seed=mix(this.envSeed^Math.imul(index,0x52f2138b)^0x3a719e21);
    this.rd=saved.map((_,i)=>new Dice(mix(seed^Math.imul(i+1,0x74717547))));
    try{return this.routineScout(ids,dc,opt);}finally{this.rd=saved;}
  }
  routineScout(ids,dc,opt={}){""",
        )
    update(
        "scenes.mjs",
        "  return out(lanes/3,console,Math.min(2,lanes)/2,console);",
        """  d.w.sceneCount?.('map/'+Number(map)+'/sneak/'+Number(sneak)+'/key/'+Number(key)+'/lanes/'+lanes+'/console/'+Number(console));
  return out(lanes/3,console,Math.min(2,lanes)/2,console);""",
    )


def run_one(parent, i):
    block = get(parent / "chunks" / f"{i}.json")
    lvl = block[0]["level"]
    low = lvl <= 10
    spec = load(parent / f"{lvl}.gz")["base"]
    spells = get(parent / "study/spells.json")
    jobs = trial.jobs(spec, True)[:20]
    slots = [4, 5, 6, 7] if low else [0, 1, 2, 3, 16, 17, 18, 19]
    spec["identities"]["candidate"] = block[0]["identity"]
    spec["jobs"] = []
    spec["samples"] = 128
    for p in spec["profiles"]:
        p.update(routinePet=False, routineTracked=False, routineNoStock=False)
    mapping = {}
    profiles = {}
    n = 0
    for z in block:
        ix = z["index"]
        m = mapping[ix] = {}
        arms = ("repack", "present") if low else ("repack", "focus", "earlier", "keep")
        for name in arms:
            p = deepcopy(z["choices"]["repack" if name == "keep" else name]["profile"])
            if name == "keep":
                p["routineEye"] = True
            h = trial.sha(p)
            m[name] = h
            if h in profiles:
                continue
            profiles[h] = n
            n += 1
            pid = len(spec["profiles"])
            for spell in p["known"] + p["ritual"]:
                if spell not in spec["world"]["spells"]:
                    spec["world"]["spells"][spell] = spells[spell]
            spec["profiles"].append(p)
            f = deepcopy(spec["families"])
            for shelf in f["candidate"]:
                for draws in shelf:
                    draws[0][0] = [pid]
            for seeds, samples in [(SEEDS, 128), (FRESH, 512)]:
                spec["jobs"].extend(
                    dict(
                        jobs[j],
                        seed=seeds[j % 2],
                        samples=samples,
                        families=f,
                        seats=["candidate", "reference"] if n == 1 else ["candidate"],
                    )
                    for j in slots
                )
    index = load(parent / "parts" / f"{i}.gz")["results"]
    output = {}
    for flow in (["original", "separate"] if low else ["original"]):
        binary = parent / ("probe-" + flow) / "function_vector_driver.mjs"
        res = subprocess.run(
            ["node", "--v8-pool-size=1", str(binary)],
            input=trial.encode(spec),
            capture_output=True,
            timeout=660,
        )
        require(res.returncode == 0, res.stderr.decode(errors="replace")[-800:])
        rows = json.loads(res.stdout)
        sources = list(profiles)
        v = {}
        for j, (r, job) in enumerate(zip(rows, spec["jobs"], strict=True)):
            band, k = divmod(j, len(slots) * 2)
            h = sources[band]
            require(job["seed"] == r["seed"] and job["samples"] == r["samples"], "study mismatch")
            a = r["seats"]["candidate"]
            x = a["mean"][0]
            events = a["costs"]
            if flow == "original" and k < len(slots) and h in index:
                require(x == index[h][slots[k]][0], "changed measured control")
            if not band:
                v.setdefault("reference", []).append(r["seats"]["reference"]["mean"][0])
            costs = {n: z for n, z in events.items() if n.startswith(("paid/", "map/", "familiar/"))}
            if low:
                require(
                    sum(z for n, z in costs.items() if n.startswith("map/")) == r["samples"],
                    "missing stage observations",
                )
            v.setdefault(h, []).append([x, costs])
        output[flow] = v
    save(parent / "checks" / f"{i}.gz", dict(level=lvl, slots=slots, mapping=mapping, observations=output))


def run(parent, count):
    for name in ("original", "separate"):
        dest = parent / ("probe-" + name)
        shutil.copytree(parent / "runner", dest)
        inject(dest, name == "separate")
    (parent / "checks").mkdir()
    keys = [
        i
        for i in range(180)
        if get(parent / "chunks" / f"{i}.json")[0]["level"] in (*range(5, 11), 17, 18, 19, 20)
    ]
    require(len(keys) == 90, "wrong holdout")
    queue = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.departure.routine_check",
                str(parent),
                "one",
                str(i),
            ),
            timeout=1200,
        )
        for i in keys
    ]
    for r in run_jobs(queue, count):
        if r.error or r.exitcode or r.timed_out:
            raise ValueError((r.key, r.error, r.stderr.decode(errors="replace")[-1000:]))
    records = [load(parent / "checks" / f"{i}.gz") for i in keys]
    save(parent / "controls.json.gz", dict(seeds=FRESH, prior=SEEDS, rankEligible=False, data=records))
    print(len(records))


if __name__ == "__main__":
    from strength.storage import ROOT

    folder = Path(sys.argv[1]).resolve()
    require(not folder.is_relative_to(ROOT), "external working copy required")
    if sys.argv[2] == "one":
        run_one(folder, int(sys.argv[3]))
    else:
        run(folder, int(sys.argv[2]))
