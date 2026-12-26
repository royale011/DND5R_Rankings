"""A scoped, paired VEoR measurement. Full itineraries run outside the repository."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import ritual_sides as sides
from . import veor_results as prior
from . import veor_trials as trial
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

# Names without a briefing belong in the unit checks as well as the replay.
CROSS = ("observe", "order", "draw", "near", "names", "rod", "chime", "both")
PLANS = {
    "sight": CROSS,
    "change": CROSS,
    "parallel": ("observe", "order", "draw"),
    "warn": ("observe",),
    "knock": ("observe",),
}
ARMS = sides.SIDES
READINGS = (trial.MAIN, trial.CONTROL)


def cases(key, seeds=None):
    q = trial.questions("knock" if key == "sight" else key)
    return [
        {**v, **({"forecast": True} if key == "sight" else {}), "attention": mode}
        for mode in PLANS[key]
        for v in q
        if seeds is None or v["seed"] in seeds
    ]


def record(work, key, x):
    require(not (work / (key + ".gz")).exists(), "reuse of results folder")
    (work / (key + ".gz")).write_bytes(gzip.compress(encode(x), compresslevel=3, mtime=0))


def load(work, key):
    return json.loads(gzip.decompress((work / (key + ".gz")).read_bytes()))


def programs(work):
    meta = prior.public()
    trial.chime_report.sources()
    root = work / "assembled"
    root.mkdir()
    parent = trial.base.dismantle_edition.build(root)
    for idx, rule in enumerate((trial.CONTROL, trial.MAIN)):
        parent1 = trial.edition(root, parent, "finish", rule)
        parent2 = trial.edition(root, parent, "count", rule)
        require(
            [parent1.name, parent2.name] == [meta["programs"][f][idx] for f in ("finish", "count")],
            "changed VEoR parent",
        )
        for arm in ARMS:
            for controller in ("finish", "count"):
                p = sides.edition(root, parent1, arm, parent2 if controller == "count" else None)
                yield f"{arm}/{controller}/{rule}", p.name
    verify_bundle(parent, parent.name)


def run(work, workers):
    require(
        1 <= workers <= 16 and not work.resolve().is_relative_to(ROOT.resolve()),
        "external directory and physical cores",
    )
    work.mkdir()
    manifest = dict(programs(work))
    record(work, "manifest", manifest)
    print("editions", len(manifest), digest(manifest), flush=True)
    for key, modes in PLANS.items():
        for arm in ARMS:
            family = "count" if key == "change" else "finish"
            main, strict = [work / "assembled" / manifest[f"{arm}/{family}/{r}"] for r in READINGS]
            if key == "sight":
                # Probe a single complete itinerary for every seed. Only the
                # boss policy changes thereafter. Do not promote a stopped run.
                qs = [q for q in cases(key) if q["attention"] == "observe" and q["npcPolicy"] == "dagger"]
                probe = trial.execute(main, qs, workers)
                record(work, arm, probe)
            else:
                probe = load(work, arm)
            entrants = {x["q"]["seed"] for x in probe if x["entered"]}
            qs = cases(key, entrants)
            rows = trial.execute(main, qs, workers)
            require(all(x["entered"] for x in rows), "changed prelude")
            # Strict is a separate check on the main attention policy only.
            controls = trial.execute(strict, [q for q in qs if q["attention"] == "observe"], workers)
            checks = [{"i": i, "q": a["q"]} for i, a in enumerate(controls) if a["won"] != rows[i]["won"]]
            proof = (
                trial.jobs(
                    [*trial.NODE, str(trial.base.HERE / "chime_boundary.mjs"), str(strict), str(main)],
                    checks,
                    workers,
                    6,
                )
                if checks
                else []
            )
            payload = {"rows": rows, "controls": controls, "proof": proof}
            record(work, arm + "-" + key, payload)
            print(
                key,
                arm,
                len(entrants),
                len(rows),
                [sum(r["won"] for r in rows if r["q"]["attention"] == m) for m in modes],
                digest(payload),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
