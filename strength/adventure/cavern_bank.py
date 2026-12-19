"""A distinct movement policy. Leave a few feet unused rather than end over the pool."""

import argparse
import json
import time
from pathlib import Path

from . import cavern_edition as base
from . import cavern_factor as factor
from . import cavern_trial as trial
from . import signal_ledger as blocks
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def apply(files):
    base.apply(files)
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "if(i===45&&direction===1)return mind.act(v,true);",
                """if(i===45&&direction===1)return mind.act(v,true);
            if(i===31&&direction===1&&lease().movement===120){
              // The traveller saw the bubbling crossing on the inbound leg.
              // Charge the trip to the next dry cell, with this turn's carry.
              assert.ok(legs.some(a=>a[0]===40));
              let left=lease().movement-lease().moved, odd=lease().diagonal??0;
              for(let j=31;j<40;j++){
                const bill=rule.cost(pointAt(j,true),pointAt(j+1,true),odd);
                left-=bill.feet;
                odd=bill.carry;
              }
              if(left<0)return mind.act(v,true);
            }""",
            )
        ],
    )
    return files


def manifest(before):
    (blob,) = blocks.values(base.PARENT.read_bytes())
    files = {n: v.encode() for n, v in blob.items()}
    require(
        set(files) == set(base.EDIT)
        and all(sha(b) == before[n] for n, b in files.items()),
        "unverified parent",
    )
    return {**before, **{n: sha(b) for n, b in apply(files).items()}}


def schedule():
    for m, uid, native, group in trial.schedule():
        yield m, uid, native, [("bank", j) for _, j in group if factor.panel(j)]


def protocol():
    return {
        "ancestor": digest(factor.protocol()),
        "movement": sha((HERE / "cavern_bank.py").read_bytes()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external run only",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = {"version": digest(protocol()), "jobs": None}
    file = out / "plan.json"
    if not file.exists():
        write(file, encode(plan))
    require(file.read_bytes() == encode(plan), "different movement study")
    heads = []
    for m, uid, native, group in schedule():
        trial.clone(src, out, native)
        prior = verify_bundle(src / uid, uid)
        app = seal(out, apply({n: (src / uid / n).read_bytes() for n in prior}))
        require(digest(manifest(prior)) == app.name, "different crossing")
        start = time.monotonic()
        pins = []
        for i in range(0, len(group), trial.STRIDE):
            qs = [j[-1] for _, j in group[i : i + trial.STRIDE]]
            f = out / f"{app.name}-{i}.json"
            if not f.exists():
                rs = trial.jobs(app, qs, workers)
                write(f, encode([digest(qs), digest(rs), rs]))
            a, b, rs = json.loads(f.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(rs) == len(qs),
                "wrong bank group",
            )
            pins.append([a, b])
            print(
                m,
                i + len(rs),
                len(group),
                round(time.monotonic() - start, 2),
                flush=True,
            )
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([plan, heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
