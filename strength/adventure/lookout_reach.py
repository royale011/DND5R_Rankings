"""Correct every blocked approach, keeping the original decision prefix for audit."""

import argparse
import json
from pathlib import Path

from . import lookout_clock as clock
from . import lookout_trials as watch
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = watch.STRIDE
NEW = watch.edition.NEW
EDITS = watch.edition.EDITS
SELECTION = HERE / "lookout_blocked.json"


def blocked(job, f):
    if not f or not job[-1]["world"]["situation"]["lookout"]["mobile"]:
        return False
    return any(
        v["id"] in (clock.MAGE, clock.EYES)
        and v["known"] is not None
        and not v["motion"]
        and (not v["see"] or v["id"] == clock.MAGE and v["feet"] > 30)
        for w in f["lookout"]["windows"]
        for v in w["turns"]
    )


def extras():
    files = watch.edition.extras()
    install(
        files,
        "lookout_watch.mjs",
        [
            (
                "  const path = route(m, origin, goal, { floor: 'around', occupied: friends });",
                """  let path = route(m, origin, goal, { floor: 'around', occupied: friends });
  // One west entrance and the two cells leading to it. No test for where
  // the scout actually stopped beyond the threshold.
  if(!path && goal===west){
    for(const cell of [track[65],track[64]]){
      path=route(m,origin,cell,{floor:'around',occupied:friends});
      if(path)break;
    }
  }""",
            )
        ],
    )
    return files


def build(src, uid, out):
    raw = watch.edition.build(src, uid, out)
    files = {k: (raw / k).read_bytes() for k in verify_bundle(raw, raw.name)}
    files.update(extras())
    return seal(out, files)


def schedule():
    selection = set(map(tuple, json.loads(SELECTION.read_bytes())))
    for m, uid, native, rows in watch.schedule():
        wanted = []
        for row in rows:
            key = (m, *row[:3], row[-1]["world"]["seed"])
            if key in selection:
                selection.remove(key)
                wanted.append(row)
        yield m, uid, native, wanted
    require(not selection, "unknown contact")


def protocol():
    return {
        "parent": digest(watch.protocol()),
        "selection": sha(SELECTION.read_bytes()),
        "file": sha((HERE / "lookout_reach.py").read_bytes()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule():
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
