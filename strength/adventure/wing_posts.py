"""Bound the cost of treating an ordinary-looking owl as a possible intruder.

Every inward B2/B6 contact gets the same control. Even a tolerated observer
can be seen. It loses the benefit of hiding, and B12's ambush is unchanged.
"""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_transfer as transfer
from . import wing_trials as bard
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 33
NEW = ()
EDITS = ("wing_flight.mjs",)


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "  function observe() {",
                """  const sightings=[];
  function contact(post){
    if(direction>0){reason=post;return;}
    if(sightings.some(v=>v.post===post))return;
    const tolerate=post==='B2'||plan.response==='ordinary';
    sightings.push({i,at:clock(),post,tolerate});
    if(!tolerate)reason=post;
  }
  function observe() {""",
            ),
            ("if (alert) reason = alert;", "if(alert)contact(alert);"),
            (
                "if (clear(g, p) && dc <=",
                "if (clear(g,p) && (incoming&&sightings.length?0:dc) <=",
            ),
            ("reason = 'B6';", "contact('B6');"),
            ("        peek,", "        sightings,peek,"),
        ],
    )
    return seal(out, files)


def schedule():
    found = json.loads((HERE / "wing_posts.json").read_bytes())
    for m, uid, native, cases in transfer.schedule():
        contacts = {(r, a, s): p for r, a, s, p in found[m]}
        group = []
        for role, arm, q in cases:
            label = contacts.pop((role, arm, q["world"]["seed"]), None)
            if not label:
                continue
            for name in (("ordinary", "heard") if label == "B2" else ("ordinary",)):
                req = deepcopy(q)
                req["world"]["situation"]["wing"]["response"] = name
                group.append((role, arm + "-" + name, req))
        require(not contacts, "lost contact")
        yield m, uid, native, group


def protocol():
    return {
        "parent": digest(transfer.protocol()),
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in ("wing_posts.py", "wing_posts.json")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new lab",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require(encode(plan) == (out / "plan.json").read_bytes(), "plan")
    prev, heads = json.loads((src / "complete.json").read_bytes())
    require(prev == plan["parent"], "parent")
    result = []
    for (m, uid, native, cases), h in zip(schedule(), heads, strict=True):
        require(h[:3] == [m, uid, native] and len(cases) == STRIDE, "different case")
        clone(src, out, h[3])
        engine = build(src, h[-2], out)
        jobs = [q for _, _, q in cases]
        dest = out / f"{engine.name}-0.json"
        if not dest.exists():
            rows = bard.jobs(engine, jobs, workers)
            write(dest, encode([digest(jobs), digest(rows), rows]))
        x, y, rows = json.loads(dest.read_bytes())
        require(
            x == digest(jobs) and y == digest(rows) and len(rows) == len(jobs),
            "missing witness",
        )
        print(m, len(rows), flush=True)
        verify_bundle(engine, engine.name)
        result.append([m, uid, native, h[3], h[-2], engine.name, [[x, y]]])
    write(out / "complete.json", encode([digest(plan), result]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
