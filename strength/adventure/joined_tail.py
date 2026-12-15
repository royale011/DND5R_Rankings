"""Predeclare the union of outstanding clear-room cases. Rerun both grids and teams."""

import argparse
import json
from pathlib import Path

from . import joined_archive as archive
from . import joined_trials as engine
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, verify_bundle

CASES = {
    (68492725, "swift"),
    (71606325, "ward"),
    (71606325, "greater"),
    (73308105, "focus"),
    (73308105, "focus-step"),
}


def schedule():
    for q in archive.schedule():
        if (q["seed"], q["variant"]) in CASES:
            for duration, willing in [(3600, True), (14460, True), (14460, False)]:
                yield dict(**q, duration=duration, willing=willing)


def scripts():
    files = engine.scripts()
    name = "aftermath_crown_probe.mjs"
    install(
        files,
        name,
        [
            (
                "    begin,",
                "    begin,...(q.request.armor===undefined?{}:{prelude:h.camp}),",
            ),
            (
                "  return result;",
                """  const seal=structuredClone(result);
  seal.epilogue=h.follow(h,q);
  return seal;""",
            ),
            ("    return sealed;", "    return {...sealed,epilogue:null};"),
        ],
    )
    return files


def key(q):
    return q["variant"].startswith("focus"), q["mode"], q["control"]


def bind(v):
    files = engine.native.files(v)
    engine.native.add(files, "joined_tail.mjs")
    name = "adventure/icecrown.mjs"
    files[name] = b"import {extension} from './joined_tail.mjs';\n" + files[name]
    install(
        files,
        name,
        [
            ("const after=handover();", "const tail=extension(),after=handover();"),
            ("start.adapter,after.adapter", "start.adapter,after.adapter,tail.adapter"),
            (
                "watch:after.continueHall",
                "watch:after.continueHall,follow:tail.continueAfter",
            ),
        ],
    )
    install(
        files,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "&&!hp&&bonds==='bound','not this casualty'",
                "&&!hp&&(bonds==='bound'||bonds==='unbound'&&n===1&&penalty===4),'not this casualty'",
            )
        ],
    )
    return engine.native.seal(v.parent, files)


def label():
    return {
        "rankEligible": False,
        "plan": archive.plan(),
        "inputs": digest(list(schedule())),
        "driver": sha((HERE / "joined_tail.py").read_bytes()),
        "child": sha((HERE / "joined_tail.mjs").read_bytes()),
        "scripts": {n: sha(b) for n, b in scripts().items()},
    }


def run(root, priority, protection, workers):
    def build(path):
        refs = {}
        for kind, source in ((True, priority), (False, protection)):
            for m, ref, n in json.loads((source / "trials/actors.json").read_bytes()):
                p = source / "bases/icecrown_finish" / n
                verify_bundle(p, n)
                # The child is always built in the new run's folder.
                out = path / "icecrown_finish"
                out.mkdir(parents=True, exist_ok=True)
                copy = engine.native.seal(out, engine.native.files(p))
                require(copy.name == n, "changed ancestor")
                refs[kind, m, ref] = bind(copy)
        return refs

    engine.runner.execute(root, workers, "4A", label(), scripts(), build, schedule, key)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("out", "priority", "protection"):
        p.add_argument(n, type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.out.resolve(), a.priority, a.protection, a.workers)
