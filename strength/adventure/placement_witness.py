"""Pressure test: the observer actually sees a carried object on their turn."""

import argparse
import json
from pathlib import Path

from . import placement_archive as archive
from . import placement_cover as cover
from . import placement_edition as ed
from . import placement_exit as bank
from . import placement_relay as relay
from . import placement_revival as life
from . import placement_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode

STARTS = HERE / "placement_looks.json"
PARENTS = ("air", "moon", "exit", "window", "revive")


def exposed(r):
    return any(
        w["dir"] == 1 and 0 < w["dc"] <= 16 for w in r["route"]["lookout"]["windows"]
    )


def select(path):
    claims = []
    for label in PARENTS:
        for k, _, r in archive.restore(
            ed.store.read(path / (label + "-packed"), label), label
        ):
            if exposed(r):
                claims.append((*k, label))
    return encode(sorted(claims))


def sources(label):
    if label == "revive":
        return life.schedule(tag=label)
    if label in ("window", "exit"):
        return bank.schedule(tag=label)
    return trial.schedule(tag=label)


def adapt(files, key):
    label, group = key.split("/")
    files = ed.adapt(files, group)
    if label == "revive":
        life.adapt(files)
    elif label in ("window", "exit"):
        bank.edition_for(label)(files)
    else:
        cover.apply(files)
    relay.adapt(files, "ready")
    install(
        files,
        "lookout_watch.mjs",
        [
            (
                "        row.action = 'search';",
                """        row.action = 'search';
        if (w.dir===1 && row.see && h.held.get(traveler).includes('B13-gem')){
          // A successful Hide still needs to beat this particular observer.
          // No alert to B2 without its own perception or an audible call.
          assert.ok(w.dc>0 && w.dc<=16 && inSight(position[id],i));
          row.observed={index:i,point:position[id].slice(),time:at};
          row.reason='seen-cargo';
        }""",
            ),
            (
                "        if (cfg.infer === 'positive'",
                "        else if (cfg.infer === 'positive'",
            ),
        ],
    )
    return files


def schedule(pilot=False, tag="witness"):
    selected = set(map(tuple, json.loads(STARTS.read_bytes())))
    (index,) = ed.store.values(ed.PARENT.read_bytes())
    (post,) = ed.store.values((HERE / "placement_post.json").read_bytes())
    (more,) = ed.store.values(relay.ORIGINAL.read_bytes())
    (extra,) = ed.store.values(life.BACK.read_bytes())
    for label in PARENTS:
        for group, m, native, base, _, jobs in sources(label):
            batch = []
            key = label + "/" + group
            for k, j in jobs:
                start = (*k, label)
                if start not in selected:
                    continue
                selected.remove(start)
                if not pilot or not batch:
                    batch.append((start, j))
            if not batch:
                continue
            manifest, body = index["air/" + m]
            files = {
                k: s.encode()
                for k, s in {**body, **post, **more["files"], **extra}.items()
            }
            require(
                base == digest(manifest)
                and all(sha(b) == manifest[n] for n, b in files.items()),
                "wrong threshold programs",
            )
            hashes = {**manifest, **{k: sha(v) for k, v in adapt(files, key).items()}}
            yield key, m, native, base, digest(hashes), batch
    require(not selected, "missing cargo sighting")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    bank.run(args.source.resolve(), args.out.resolve(), args.workers, False, "witness")
