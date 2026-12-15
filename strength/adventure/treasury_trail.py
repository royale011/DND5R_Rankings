"""A second preparation point, before the final mile. Test time, spell
and inspiration on the live party. No animal is granted a warning in advance.
"""

import argparse
import json
from pathlib import Path

from . import treasury_basin as lower
from . import treasury_transport as receipts
from . import treasury_trials as trials
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EDITS = (
    "storm.mjs",
    "storm_cove.mjs",
    "storm_cove_policy.mjs",
    "cove_west.mjs",
    "cove_inspire.mjs",
    "cove_west_run.mjs",
    "cove_haze.mjs",
)


def split(files):
    install(
        files,
        "storm.mjs",
        [
            (
                "'rest-stop':[0,0,0],cove:",
                "'rest-stop':[0,0,0],'last-mile':[0,0,0],cove:",
            ),
            (
                "['rest-stop','cove',15840]",
                "['rest-stop','last-mile',10560],['last-mile','cove',5280]",
            ),
            (
                "duration=e.ft===15840?",
                "duration=e.ft===10560?trailTime({miles:2,affected:0}):e.ft===5280?trailTime({miles:1,affected:1}):e.ft===15840?",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "if(e.from==='rest-stop')return received(id)&&['square','cove'].includes(e.to);",
                """if(e.from==='rest-stop')return received(id)&&['square','last-mile'].includes(e.to);
      if(e.from==='last-mile')return received(id)&&e.to==='cove';""",
            )
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "  if(!travel('cove'))return end();",
                "  if(!travel('last-mile'))return end();",
            )
        ],
    )
    install(
        files,
        "cove_inspire.mjs",
        [
            ("at(bard) === 'cove'", "at(bard) === 'last-mile'"),
            ("at(recipient) === 'cove'", "at(recipient) === 'last-mile'"),
        ],
    )
    install(
        files,
        "cove_west.mjs",
        [
            ("at(W) === 'cove'", "at(W) === 'last-mile'"),
            ("at(G) === 'cove'", "at(G) === 'last-mile'"),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            ("at(id) === 'cove') && r.fireOut", "at(id) === 'last-mile') && r.fireOut"),
            (
                "  for (let n = 0; n < 120 && !stop; n++) {",
                """  assert.ok(policy.veil);
  const party=['wizard','cleric','warlock','rogue'];
  s.session.advanceTo(start+6);
  s.journey(party,'cove');
  assert.ok(party.every(id=>at(id)==='cove'));
  const checkIn={at:s.session.now,con:bard.actor.con,slots:[...bard.actor.slots],uses:bard.actor.inspire};
  for (let n = 0; n < 120 && !stop; n++) {""",
            ),
            (
                "e.type === 'completion' && [G, W].includes(e.actorId)",
                "e.type === 'completion' && [G, W].includes(e.actorId) && e.adapterId!=='journey'",
            ),
            (
                "    visit:s.west.visit(),initial,\n    rankEligible:",
                "    visit:s.west.visit(),initial,checkIn,\n    rankEligible:",
            ),
        ],
    )
    install(
        files,
        "cove_haze.mjs",
        [
            (
                "['rest-stop', 'cove', 'square']",
                "['rest-stop','last-mile','cove','square']",
            ),
            ("e.at - e.startedAt >= 3600", "e.at - e.startedAt >= 2400"),
        ],
    )


def schedule(probe=False):
    for m, ref, uid, native, jobs in trials.schedule():
        cases = [trials.declare(q, "walk") for q in jobs if q["policy"]["veil"]]
        yield m, ref, uid, native, cases[:2] if probe else cases


def plan(probe):
    return {
        "rankEligible": False,
        "probe": probe,
        "parent": digest(lower.plan()),
        "code": sha((HERE / "treasury_trail.py").read_bytes()),
        "cases": [[m, r, digest(jobs)] for m, r, _, _, jobs in schedule(probe)],
    }


def run(source, work, probe, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "complete.json").exists(),
        "new destination",
    )
    work.mkdir(exist_ok=True, parents=True)
    protocol = plan(probe)
    if not (work / "plan.json").exists():
        write(work / "plan.json", encode(protocol))
    require((work / "plan.json").read_bytes() == encode(protocol), "different route")
    stamps = []
    for mode, ref, uid, native, jobs in schedule(probe):
        prior = lower.build(source, work, uid, native)
        files = {k: (prior / k).read_bytes() for k in verify_bundle(prior, prior.name)}
        split(files)
        engine = lower.edition.seal(work, files)
        parts = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            f = work / f"{engine.name}-{i}.json"
            if not f.exists():
                rows = receipts.jobs(engine, batch, workers)
                write(f, encode([digest(batch), digest(rows), rows]))
            x, y, rows = json.loads(f.read_bytes())
            require(
                x == digest(batch) and y == digest(rows) and len(batch) == len(rows),
                "wrong trail",
            )
            parts.append([x, y])
            print(mode, ref, i + len(rows), flush=True)
        verify_bundle(engine, engine.name)
        stamps.append([mode, ref, engine.name, parts])
    write(work / "complete.json", encode([digest(protocol), stamps]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("path", type=Path)
    p.add_argument("--probe", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.path.resolve(), a.probe, a.workers)
