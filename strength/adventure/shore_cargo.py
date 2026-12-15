"""A visible transfer before extraction, with no choice made on future HP."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import shore_trials as earlier
from .contest_trials import eligible
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EXTRA = eligible(102615001, 64)


def requests(pilot=False):
    for mode, base, native, jobs in earlier.groups():
        rows = [q for q in jobs if q["world"]["situation"]["priority"] == "first"]
        if pilot:
            rows = [
                q
                for q in rows
                if q["world"]["seed"]
                in (
                    12104025,
                    12104038,
                    15634202,
                    89251132,
                    89251203,
                    89251211,
                    12104072,
                )
            ]
        if not pilot:
            require(
                {q["world"]["seed"] for q in rows}.isdisjoint(EXTRA),
                "overlapping comparison",
            )
            new = []
            for seed in EXTRA:
                q = deepcopy(rows[0])
                q["label"] = "cargo-check"
                q["world"]["seed"] = seed
                new.append(q)
            yield mode, base, native, False, new
            rows.extend(new)
        yield mode, base, native, True, rows


def apply(files):
    earlier.apply(files)
    install(
        files,
        "contest_day.mjs",
        [
            (
                "      if (id === scout && !u.form) {",
                """      // If both travellers volunteer and the other volunteer asked first,
      // hand the mission items to the caster instead of reserving a seat.
      const witnesses=relief.permits();
      if(id===scout && !u.form && witnesses[0]?.who===pilot && here('wizard') &&
          able('wizard') && b.eyes(u,b.by('wizard')) && b.eyes(u,b.by(pilot)) &&
          b.distance(u,b.by('wizard'))<=5 && b.distance(u,b.by(pilot))<=5) {
        const canSeeLoose=v.attempts.some(d=>d.adapterId==='take'&&d.item===gem);
        if(canSeeLoose||h.holder(gem)===scout) {
          const respond=v.attempts.find(d=>d.adapterId==='split-accept');
          if(respond)return respond;
          if(witnesses[1]?.who===scout) {
            const hand=v.attempts.find(d=>d.adapterId==='give'&&d.target==='wizard'&&d.channel==='free')??
              v.attempts.find(d=>d.adapterId==='give'&&d.target==='wizard'&&d.channel==='main');
            if(hand)return hand;
          }
        }
      }
      if (id === scout && !u.form) {""",
            )
        ],
    )
    install(
        files,
        "split_return.mjs",
        [
            (
                "      if (access.standby() && !inward && currentPassenger()) {",
                """      // Only an actual ground object within reach and a real free
      // interaction can be used on the same turn as a return spell.
      if(access.standby()&&!inward&&volunteers.length===2&&holder(gems[0])===u.id&&
          b().eyes(u,assign(gems[1],PAD.pilot))&&b().distance(u,assign(gems[1],PAD.pilot))<=5) {
        const pick=v.attempts.find(x=>x.adapterId==='take'&&x.item===gems[1]&&x.channel==='free'&&at(gems[1])===anchor);
        if(pick)return pick;
      }
      if (access.standby() && !inward && currentPassenger()) {""",
            )
        ],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "    gestures:actions",
                """    exchanges:end.filter(e=>(e.adapterId==='give'&&e.declaration.target==='wizard'||e.adapterId==='take'&&e.actorId==='wizard')&&
         e.changes.some(c=>c.at==='B13-entry')).map(e=>[e.at,e.actorId,e.actionId,e.channel,e.adapterId,e.declaration.item,e.changes]),
    gestures:actions""",
            )
        ],
    )


def label(pilot=False):
    return {
        "pilot": pilot,
        "rankEligible": False,
        "code": sha((HERE / "shore_cargo.py").read_bytes()),
        "source": earlier.plan(),
    }


def run(root, path, workers, pilot):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "external folder required",
    )
    path.mkdir(parents=True, exist_ok=True)
    meta = label(pilot)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(meta))
    require((path / "plan.json").read_bytes() == encode(meta), "different schedule")
    records = []
    for mode, base, native, enable, jobs in requests(pilot):
        verify_bundle(root / base, base)
        earlier.branch.clone(root, path, native)
        files = earlier.branch.trials.first.parent.reach_edition.load(root / base)
        if enable:
            apply(files)
        else:
            earlier.apply(files)
        prog = earlier.branch.seal(path, files)
        pins = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            file = path / f"{prog.name}-{i}.json"
            if not file.exists():
                data = earlier.branch.trials.first.driver.jobs(
                    [
                        *earlier.branch.trials.first.driver.NODE,
                        str(prog / "contest_observer.mjs"),
                    ],
                    batch,
                    workers,
                    1,
                )
                write(file, encode([digest(batch), digest(data), data]))
            q, pin, rows = json.loads(file.read_bytes())
            require(
                q == digest(batch) and pin == digest(rows) and len(rows) == len(batch),
                "unmatched trial",
            )
            pins.append(pin)
            print(
                mode,
                i + len(rows),
                sum(bool(r.get("exchanges")) for r in rows),
                flush=True,
            )
        records.append([mode, enable, prog.name, pins])
    write(path / "complete.json", encode([digest(meta), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("original", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.original.resolve(), a.dest.resolve(), a.workers, a.pilot)
