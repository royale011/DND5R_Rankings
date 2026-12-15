"""Diagnostic pairing by the dragon's action rather than the last actor.
Actual legendary opportunities, availability and targets remain endogenous."""

import argparse
import json
from pathlib import Path

from . import perch_ledger as ledger
from . import perch_pickup as pickup
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def build(source, out, uid, native, relief):
    if relief:
        parent = pickup.build(source, out, uid, native)
        body = out / parent.name
    else:
        clone(source, out, native)
        body = source / uid
    files = {
        name: (body / name).read_bytes() for name in verify_bundle(body, body.name)
    }
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "  const roll = (key, n) => die(round + '/' + owner + '/' + key, n);",
                """  let epoch=0,slot=null;
  const use=new Map();
  function costKey(effect,target){
    const token=JSON.stringify(['legend',epoch,effect,target.id]);
    const count=(use.get(token)??0)+1;
    use.set(token,count);
    slot=token+'/'+count;
  }
  const roll=(key,n)=>die(round+'/'+(slot??owner)+'/'+key,n);""",
            ),
            (
                "const address=individual(round,owner,u.id,name,v.id);",
                "const address=individual(round,slot??owner,u.id,name,v.id);",
            ),
            ("    boss.legend = 4;", "    epoch++;boss.legend = 4;"),
            (
                "      record('legend', 'insects', v.id, boss.legend);",
                "      costKey('insects',v);record('legend','insects',v.id,boss.legend,slot);",
            ),
            (
                "      record('legend', 'pounce', v.id, boss.legend);",
                "      costKey('pounce',v);record('legend','pounce',v.id,boss.legend,slot);",
            ),
            (") legendary();", ") {assert.equal(slot,null);legendary();slot=null;}"),
        ],
    )
    return body.name, seal(out, files)


def groups(headers):
    natives = {
        (m, r): n for m, r, _, n, _ in ledger.main.edge.study.run.parent.batches(False)
    }
    for phase, _, sets in ledger.schedules(headers):
        for (m, r, _, rows), meta in zip(sets, headers[phase], strict=True):
            if m != "square":
                continue
            jobs = [
                z for z in rows if z[0] == "edge" and z[1] not in ("escape", "clear")
            ]
            require(
                len(jobs) == (88 if phase == "assisted" else 44), "unpaired control"
            )
            yield phase, r, natives[m, bool(r)], meta[-2], jobs


def run(work, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "external workspace")
    out.mkdir(parents=True)
    headers = {
        p: json.loads((work / p / "complete.json").read_bytes())[1]
        for p in ledger.PHASES
    }
    index = []
    for phase, ref, native, uid, jobs in groups(headers):
        intermediate, engine = build(work / phase, out, uid, native, phase != "base")
        requests = [q for k, t, q, b in jobs]
        results = ledger.main.transport.jobs(engine, requests, workers)
        a, b = digest(requests), digest(results)
        write(out / f"{engine.name}-0.json", encode([a, b, results]))
        index.append([phase, ref, uid, intermediate, engine.name, a, b])
        print(phase, ref, len(results), flush=True)
    write(
        out / "complete.json",
        encode([sha((HERE / "perch_repeat.py").read_bytes()), index]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.out.resolve(), a.workers)
