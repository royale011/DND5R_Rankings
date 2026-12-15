"""4D conditional entry with a named depiction, a witnessed face and local communication."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as sealing
from . import table_trials as study
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

PINS = {
    "51b": "e126bddc72f2c78a18f32182b14173ee49165543ac75140b2c6906ae7e28e423",
    "b72": "c18c96fab72b5b7d550ea40c80c73915aeb9fd1a3a1182c2a0e297545f6f4ed0",
    "b3c": "4b5514ea6d7527eaadd2759b0b1a9eec8aa3b6ff4ac1e0f885ca1954f1099ad9",
}


def source():
    data = json.loads(
        (ROOT / "5etools-src/data/adventure/adventure-wdmm.json").read_bytes()
    )["adventureData"][0]["data"]
    paths = ((9, 3, 31), (23, 4, 9), (23, 3, 12, 3))
    out = {}
    for key, nodes in zip(PINS, paths, strict=True):
        x = data[nodes[0]]
        for j in nodes[1:]:
            x = x["entries"][j]
        require(x["id"] == key and digest(x) == PINS[key], "changed discovery")
        out[key] = {
            "source": "adventure-wdmm.json#/adventureData/0/data/"
            + "/entries/".join(map(str, nodes)),
            "name": x["name"],
            "digest": digest(x),
        }
    return out


ORDERS = {
    "name": {"memory": {"rogue": "name"}},
    "cloth": {"memory": {"rogue": "51b", "cleric": "51b"}},
    "only-rogue": {"memory": {"rogue": "51b"}},
    "late-report": {"memory": {"rogue": "51b"}, "speak": True, "reverse": True},
    "listen": {
        "memory": {"rogue": "51b"},
        "speak": True,
        "reverse": True,
        "hold": True,
    },
    "listen-silent": {"memory": {"rogue": "51b"}, "hold": True},
    "listen-muted": {
        "memory": {"rogue": "51b"},
        "speak": True,
        "reverse": True,
        "hold": True,
        "muted": True,
    },
    "listen-name": {
        "memory": {"rogue": "name"},
        "speak": True,
        "reverse": True,
        "hold": True,
    },
    "portraits": {"memory": {"rogue": "b72", "cleric": "b72"}},
    "silent": {"memory": {"cleric": "51b"}},
    "relay": {"memory": {"cleric": "51b"}, "speak": True},
    "inaudible": {"memory": {"cleric": "51b"}, "speak": True, "muted": True},
    "name-relay": {"memory": {"cleric": "name"}, "speak": True},
}
STARTS = (("first", 96320001), ("second", 97240001))


def build(root):
    output = {}
    for control, base in study.edition.build(root).items():
        data = sealing.files(base)
        sealing.add(data, "inscription.mjs", "")
        file = "workshop.mjs"
        data[file] = b"import {likeness} from './inscription.mjs';\n" + data[file]
        study.edition.install(
            data,
            file,
            [
                ("openWorkshop({seed=1,", "openWorkshop({memory,muted=false,seed=1,"),
                (
                    "const hears=(a,b)=>a!==b",
                    "const hears=(a,b)=>!muted&&at(a)==='11c'&&a!==b",
                ),
                (
                    "    observations.push(...peers.map",
                    """    const recognition=likeness(memory,id,v);
    if(recognition)observations.push(recognition);
    observations.push(...peers.map""",
                ),
            ],
        )
        output[control] = sealing.seal(base.parent, data)
    return output


def scripts():
    files = study.edition.scripts()
    files["inscription.mjs"] = (HERE / "inscription.mjs").read_bytes()
    src = files["table.mjs"].decode()
    pos = src.index("const decision=act(")
    end = src.index("    // Independent branch", pos)
    scene = """const evidence=()=>understood(h.player.view(id).observation.facts);
    const receipt=evidence();
    let sent=false;
    const speaker=briefing.reverse?'rogue':'cleric', listener=briefing.reverse?'cleric':'rogue';
    if(here.room==='11c'&&id===speaker&&receipt&&briefing.speak){
      const say=find('report',d=>d.to===listener&&d.factId===receipt.id);
      if(say)sent=spend(say);
    }
    const view={round:t.round,room:here.room,carrying:!!carry,humming:!!target,quiet:!!stoppedHere(here),work:!!spell,vessel:!!find('dagger-body')};
    const listen=briefing.hold&&id==='cleric'&&here.room==='11c'&&t.round===0&&!carry&&!receipt;
    const decision=listen?'wait':act({...prior,recognized:!!receipt},view);
    awareness.push({id,sent,receipt,view,decision});
"""
    src = src[:pos] + scene + src[end:]
    src = "import {understood} from './inscription.mjs';\n" + src
    for old, new in [
        (
            "function run(q, prior, checkOnly=null) {",
            "function run(q, briefing, checkOnly=null) {\n  const prior=agreement(briefing.action);const awareness=[];",
        ),
        (
            "entry: 'outer-and-secret-door-reached',",
            "entry: 'outer-and-secret-door-reached',memory:briefing.memory,muted:!!briefing.muted,",
        ),
        ("    gap: [],", "    gap: [], awareness,messages:r.messages,"),
        (
            "briefings.map(agreement).map(prior=>run(q,prior))",
            "briefings.map(prior=>run(q,prior))",
        ),
        (
            "run(q,agreement(briefings[i]),point.post.checksum)",
            "run(q,briefings[i],point.post.checksum)",
        ),
    ]:
        require(src.count(old) == 1, "changed script " + old)
        src = src.replace(old, new)
    files["table.mjs"] = src.encode()
    return files


def inputs(pilot):
    for cohort, start in STARTS[:1] if pilot else STARTS:
        for seed, layout, control in product(
            range(start, start + (1 if pilot else 64)), ("near", "apart"), (False, True)
        ):
            yield {
                "day": "4D",
                "mode": "straight",
                "seed": seed,
                "cohort": cohort,
                "layout": layout,
                "control": control,
                "plan": "mass",
                "blocked": False,
            }


def header(pilot):
    return {
        "rankEligible": False,
        "source": source(),
        "programs": {n: sha(b) for n, b in scripts().items()},
        "config": ORDERS,
        "action": study.briefing("unknown"),
        "labels": list(ORDERS),
        "pilot": pilot,
        "cases": digest(list(inputs(pilot))),
        "driver": sha((HERE / "inscription.py").read_bytes()),
    }


def run(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "external folder required")
    dest = root / "hall"
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    plan = header(pilot)
    keep = study.draws.keep
    keep(dest / "plan.json", encode(plan))
    for n, b in scripts().items():
        keep(dest / n, b)
    actors = build(root / "bases")
    keep(dest / "actors.json", encode([actors[c].name for c in (False, True)]))
    jobs = list(inputs(pilot))
    print(len(jobs), digest(plan), flush=True)
    records = []
    for j in range(0, len(jobs), 32):
        batch = []
        parts = []
        for q in jobs[j : j + 32]:
            k = digest(q)
            folder = actors[q["control"]]
            path = dest / (k + ".json.gz")
            part = dest / (k + ".part")
            parts.append((path, part, q, folder.name))
            if part.exists() or path.exists():
                continue
            task = [
                {
                    **q,
                    "briefings": [
                        {**briefing, "action": study.briefing("unknown")}
                        for briefing in ORDERS.values()
                    ],
                    "where": str(part),
                }
            ]
            batch.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "table.mjs"),
                        str(folder),
                        json.dumps(task),
                    ],
                    timeout=200,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        if batch:
            for r in run_jobs(batch, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    r.key + " " + r.stderr.decode(errors="replace")[-1120:],
                )
        for p, part, q, v in parts:
            x = study.draws.old.load(p if p.exists() else part)
            require(
                x["input"] == q
                and x["edition"] == v
                and not x["rankEligible"]
                and len(x["result"]) == len(ORDERS),
                "changed conditions",
            )
            records.append(digest(x))
            if not p.exists():
                part.replace(p)
        print(len(records), flush=True)
    for path in actors.values():
        verify_bundle(path, path.name)
    keep(dest / "complete.json", encode({"plan": digest(plan), "records": records}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.root.resolve(), a.workers, a.pilot)
