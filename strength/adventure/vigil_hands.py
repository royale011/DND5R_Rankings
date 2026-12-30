"""Use the waiting Wizard's previous turn for one real object interaction."""

import argparse
import json
from pathlib import Path

from . import vigil_sprint as sprint
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def version():
    return sha((HERE / "vigil_hands.py").read_bytes())


def run(src, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "new output")
    out.mkdir(parents=True)
    tag, headers = json.loads((src / "complete.json").read_bytes())
    require(tag == sprint.version(), "wrong signal")
    native = next(sprint.main.parent.edge.study.run.parent.batches(False))[3]
    clone(src, out, native)
    heads = []
    for (m, u, cases), (g, _, uid, _) in zip(
        sprint.main.groups(), headers, strict=True
    ):
        require(m == g, "wrong actors")
        files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
        install(
            files,
            "contest_day.mjs",
            [
                (
                    "    reach.battle(true);",
                    """    reach.battle(true);
    const W="wizard";
  // The reserve remains on shore. Stow the tool before the combatants'
  // first round, regardless of how the party will return or what they saw.
  assert.ok(at(W)==='cove' && s.session.nextOwnTurnAt(W)<=alert.at);
  s.sceneTurn(W,v=>v.attempts.find(d=>d.adapterId==='stow'&&d.item==='wizard-crowbar'&&d.channel==='free'));
  assert.equal(s.session.now,alert.at);
  assert.ok(time>=alert.at+6);""",
                )
            ],
        )
        engine = seal(out, files)
        jobs = [q for _, _, q, _ in sprint.choose(cases)]
        pins = []
        for i in range(0, len(jobs), 60):
            part = jobs[i : i + 60]
            rows = sprint.main.parent.transport.jobs(engine, part, workers)
            verify_bundle(engine, engine.name)
            a, b = digest(part), digest(rows)
            write(out / f"{engine.name}-{i}.json", encode([a, b, rows]))
            pins.append([a, b])
        heads.append([m, uid, engine.name, pins])
        print(m, len(jobs), flush=True)
    write(out / "complete.json", encode([version(), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers)
