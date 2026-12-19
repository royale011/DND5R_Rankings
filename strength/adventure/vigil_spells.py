"""Read actual preparations and resistances at withdrawal before interpreting an option.
Replay the hand case only. The observer cannot mutate the session or try a spell."""

import argparse
import json
from pathlib import Path

from . import vigil_prepare as medicine
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EXTRACT = """  const trial=output('departed');
  return {
    exit:trial.after,seed:prior.seed,remaining:s.league.encounter().boss.resists,
    roster:s.party.actors.map(x=>({
      id:x.id,cls:x.actor.p.cls,dc:x.actor.p.dc??null,spells:[...x.actor.prepared].sort(),
      cantrips:x.sourceInventory.filter(y=>y.families?.includes('cantrip')).map(y=>y.resource).sort()
    }))
  };"""


def schedule():
    main = medicine.shared.main
    native = next(main.parent.edge.study.run.parent.batches(False))[3]
    for m, _, samples in main.groups():
        yield "main", m, None, native, [
            q for k, t, q, _ in main.batch(samples) if k == "hand" and t == "secure"
        ]
    for m, ref, _, _, actor, samples in medicine.shared.schedule():
        yield "healed", m, ref, actor, [
            q for k, t, q, _ in samples if k == "hand" and t == "pair"
        ]


def run(work, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "external path")
    out.mkdir(parents=True)
    heads = []
    for name, m, side, native, jobs in schedule():
        src = work / name
        rows = json.loads((src / "complete.json").read_bytes())[1]
        (uid,) = [r[-2] for r in rows if r[0] == m and (side is None or r[1] == side)]
        clone(src, out, native)
        files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
        install(
            files,
            "perch_day.mjs",
            [("  return nextPhase(s,structuredClone(output('departed')));", EXTRACT)],
        )
        engine = seal(out, files)
        samples = medicine.shared.main.parent.transport.jobs(engine, jobs, workers)
        verify_bundle(engine, engine.name)
        a, b = digest(jobs), digest(samples)
        write(out / f"{engine.name}-0.json", encode([a, b, samples]))
        heads.append([name, m, side, uid, engine.name, a, b])
        print(name, m, side, len(samples), flush=True)
    write(
        out / "complete.json",
        encode([sha((HERE / "vigil_spells.py").read_bytes()), heads]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.out.resolve(), a.workers)
