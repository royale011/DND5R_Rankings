"""A short stop before ending in reach, then an independent pursuit response."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import placement_archive as ledger
from . import placement_cover as cover
from . import placement_edition as ed
from . import placement_revival as life
from . import placement_trials as trial
from . import threshold_pursuit as threat
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest

STARTS = HERE / "placement_pursue.json"


def adapt(files, tag):
    press = tag == "close"
    if press:
        threat.attach(files)
    files = cover.apply(ed.adapt(files, "moon"))
    install(
        files,
        "wing_watch.mjs",
        [
            (
                "    act,",
                """    visibleThreats:p=>posts.filter(g=>sees(g.k,p,120)).map(g=>g.cell.slice()),
    buffer:(cell,p)=>near(rule,cell,2,p,10)||near(rule,[cell[0],cell[1],5],2,p,10),
    act,""",
            )
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "  let stopAt=null;",
                (HERE / "placement_pace.js.inc").read_text() + "\n  let stopAt=null;",
            ),
            (
                "            const pause=stepAside(v,k);",
                "            if(reserveDistance())return;\n            const pause=stepAside(v,k);",
            ),
            ("pause:stopAt,deep:", "spacing,pause:stopAt,deep:"),
        ],
    )
    return files


def select(root):
    options = {}
    for label in ("moon", "pace"):
        for k, _, r in ledger.restore(
            ed.store.read(root / (label + "-packed"), label), label
        ):
            if k[-1] == "out":
                continue
            row = threat.opportunity(k[0], r)
            if row:
                options[k] = row
    return threat.choices(options)


def schedule(pilot=False, tag="pace"):
    (old,) = ed.store.values(ed.PARENT.read_bytes())
    (post,) = ed.store.values((HERE / "placement_post.json").read_bytes())
    selected = set()
    if tag == "close":
        keys, paths = json.loads(STARTS.read_bytes())
        selected = set(map(tuple, keys))
    for _, m, native, uid, _, items in trial.schedule(tag="moon"):
        manifest, body = old["air/" + m]
        files = {k: v.encode() for k, v in {**body, **post}.items()}
        files["wing_watch.mjs"] = ed.store.values(life.BACK.read_bytes())[0][
            "wing_watch.mjs"
        ].encode()
        require(
            digest(manifest) == uid
            and all(sha(v) == manifest[k] for k, v in files.items()),
            "different approach",
        )
        hashes = {**manifest, **{n: sha(v) for n, v in adapt(files, tag).items()}}
        jobs = []
        for k, j in items:
            if k[-1] != "in":
                continue
            for case in ("pace",) if tag == "pace" else ("in", "pace"):
                key = (*k[:-1], case)
                if tag == "close":
                    if key not in selected:
                        continue
                    selected.remove(key)
                request = deepcopy(j)
                settings = request[-1]["world"]["situation"]
                settings["space"] = case == "pace"
                if tag == "close":
                    settings["intercepts"] = paths
                jobs.append((key, request))
        if jobs:
            yield tag, m, native, uid, digest(hashes), jobs
    require(not selected, "unknown pursuit")


if __name__ == "__main__":
    from . import placement_exit

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--tag", choices=("pace", "close"), default="pace")
    args = parser.parse_args()
    placement_exit.run(
        args.source.resolve(), args.out.resolve(), args.workers, False, args.tag
    )
