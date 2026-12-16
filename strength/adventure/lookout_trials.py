"""Paired B6 decisions. Never use the ending to select an opening or an arm."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import bearing_passage as cases
from . import bearing_trials as base
from . import lookout_edition as edition
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

PRIOR = base.PUBLIC
PUBLIC = PRIOR.with_name("lookout-20261216")
STRIDE = 36
CONDITIONS = {
    "usual": {},
    "approach": {"inside": True},
    "departure": {"outside": True},
    "pace": {"inside": True, "outside": True},
    "pace-search": {"inside": True, "outside": True, "infer": "positive"},
    "remain": {"mobile": False},
    "early": {"prep": "always"},
    "unprepared": {"prep": "never"},
    "narrow": {"detect": "explicit"},
    "search": {"infer": "positive"},
    "at-post": {"infer": "positive", "mobile": False},
    "local": {"sound": "local"},
    "voice": {"sound": "voice"},
    "local-search": {"infer": "positive", "sound": "local"},
}
NORMAL = {
    "inside": False,
    "outside": False,
    "mobile": True,
    "prep": "door",
    "detect": "inclusive",
    "infer": "repeat",
    "sound": "shout",
}


def schedule():
    meta = json.loads((PRIOR / "passage.json").read_bytes())[0]
    for (n, m, uid, native, rows), head in zip(
        cases.schedule(), meta["info"][1], strict=True
    ):
        require(head[:4] == [n, m, uid, native], "wrong formation")
        planned = []
        for role, arm, _, q in rows:
            for label, settings in CONDITIONS.items():
                job = deepcopy(q)
                job["world"]["situation"]["lookout"] = {**NORMAL, **settings}
                planned.append((role, arm, label, job))
        yield m, head[-2], native, planned


def protocol():
    return {
        "source": sha((PRIOR / "summary.json").read_bytes()),
        "base": digest(cases.protocol()),
        "controls": CONDITIONS,
        "settings": NORMAL,
        "files": {
            k: sha((HERE / k).read_bytes())
            for k in (
                *edition.NEW,
                "bearing_escape.mjs",
                "lookout_edition.py",
                "lookout_trials.py",
            )
        },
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
        app = edition.build(src, uid, out)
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
