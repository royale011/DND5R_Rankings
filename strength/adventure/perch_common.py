"""Identical displacement at the rendezvous, conditional on an outside survey.
This cannot establish that either party obtained a survey in the adventure."""

import argparse
import json
from pathlib import Path

from . import perch_reserve as reserve
from . import perch_trials as base
from . import treasury_carry as cargo
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EDITS = ("storm_cove.mjs", "treasury_finish.mjs", "cove_west_run.mjs")


def build(src, out, uid, native):
    from .harbor_trials import clone

    clone(src, out, native)
    parent = cargo.build(src, out, uid)
    first = base.child.build(out, out, parent.name, native)
    same = reserve.build(out, out, first.name, native)
    files = {k: (same / k).read_bytes() for k in verify_bundle(same, same.name)}
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "    const routeFor=id=>{",
                """    let packet=null;
    const basis='project:2D-common-survey-control';
    const canReadSurvey=id=>id==='warlock'&&!packet&&holder('B6-gem')==='cleric'&&
      ['wizard','warlock','cleric','rogue'].every(p=>at(p)==='cove'&&able(p))&&
      Array.isArray(h.reachInput.situation.packet)&&!leaseFor(id);
    const read=operation('compare-directions',basis,{
      propose:o=>canReadSurvey(o.actorId)?[{}]:[],
      precheck(o,d){check(canReadSurvey(o.actorId)&&Object.keys(clean(d)).length===0,'no chart');
        return {channel:'exclusive',duration:6,payment:null};},
      resolve(ctx){
         check(canReadSurvey(ctx.actorId),'reading interrupted');
         const off=h.reachInput.situation.packet;
         return {ok:true,apply:true,payload:{from:'cove',to:'B13-entry',origin:'cove',offset:off,feet:off,
            returnOffset:off.map(v=>-v||0),sourceRef:basis,basis:'reported-course',event:ctx.actionId,at:clock()}};
      },apply(ctx,result){packet=result.payload;}
    });
    const knows=id=>['wizard','warlock'].includes(id)&&packet?packet:null;
    const routeFor=id=>{""",
            ),
            (
                "const r=briefings.get(id)?.itinerary??vision.itinerary(id)",
                "const r=knows(id)??briefings.get(id)?.itinerary??vision.itinerary(id)",
            ),
            (
                "survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?",
                "survey:knows(id)??briefings.get(id)?.itinerary??(vision.itinerary(id)?",
            ),
            (
                "adapters:[...reach.adapters,shop.sale",
                "adapters:[read,...reach.adapters,shop.sale",
            ),
        ],
    )
    s = files["treasury_finish.mjs"].decode()
    i = s.index("  if (!study.prepared) return end('no-eye');")
    j = s.index("  const note = game.view(courier)", i)
    use = s[s.index("  if(policy.inspect)", s.index("if (first.stop")) :].splitlines()[
        0
    ]
    s = s[:i] + "  assert.ok(instant(courier,'compare-directions'));\n" + s[j:]
    s = s.replace(
        "  if (study.prepared) assert.ok(instant(guide, 'describe-return-route'));", ""
    )
    if use not in s:
        s = s.replace(
            "  assert.ok(instant(courier,'compare-directions'));",
            use + "\n  assert.ok(instant(courier,'compare-directions'));",
        )
    files["treasury_finish.mjs"] = s.replace(
        "  assert.equal(note.origin, 'cove');",
        "  assert.equal(note.origin,'cove');study.shared=note;",
    ).encode()
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  console.log(JSON.stringify(complete(s,prefix,world.situation)));",
                """  const fight=['entry-contact','guide-contact','hand-contact'].includes(last.stage);
  console.log(JSON.stringify(fight?complete(s,prefix,world.situation):{prior:prefix,after:null}));""",
            )
        ],
    )
    return parent.name, first.name, same.name, seal(out, files)


def batches():
    sources = base.edge.study.run.report
    prev = sources.store.restore(sources.PUBLIC)
    meta = json.loads((sources.PUBLIC / "inputs.json").read_bytes())
    for (m, ref, _, native, batch), (g, side, uid, _) in zip(
        sources.run.batches(False), meta["headers"], strict=True
    ):
        require(m == g and side == ref, "changed party")
        jobs = []
        for q, r in zip(batch, prev["eye", m, ref], strict=True):
            if (
                sources.option(q, ref) not in ("far", "no-eye")
                or r["stop"] != "returned"
            ):
                continue
            for arm, location in (("back", base.edge.OLD), ("edge", base.edge.NEW)):
                ask = reserve.order(cargo.case(q, "back"), "overdue")
                ask["world"]["situation"].update(ledge=location, packet=[-215, -380, 0])
                jobs.append((arm, ask, r))
        yield m, ref, uid, native, jobs


def protocol(groups):
    return {
        "rankEligible": False,
        "condition": "outside-survey-only",
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "perch_common.py",
                "perch_edition.py",
                "perch_reserve.py",
                "treasury_carry.py",
            )
        },
        "groups": [
            [m, r, uid, digest([[a, q] for a, q, _ in jobs])]
            for m, r, uid, _, jobs in groups
        ],
    }


def execute(src, dest, workers, probe):
    require(
        not dest.is_relative_to(ROOT)
        and not dest.is_relative_to(src)
        and not (dest / "complete.json").exists(),
        "new output required",
    )
    groups = list(batches())
    dest.mkdir(parents=True, exist_ok=True)
    plan = protocol(groups)
    if probe:
        plan["probe"] = True
    if not (dest / "plan.json").exists():
        write(dest / "plan.json", encode(plan))
    require((dest / "plan.json").read_bytes() == encode(plan), "changed plan")
    heads = []
    for m, ref, uid, native, jobs in groups:
        carry, first, watch, engine = build(src, dest, uid, native)
        if probe:
            jobs = jobs[:2]
        pins = []
        for i in range(0, len(jobs), 48):
            batch = jobs[i : i + 48]
            requests = [q for _, q, _ in batch]
            file = dest / f"{engine.name}-{i}.json"
            if not file.exists():
                rows = base.transport.jobs(engine, requests, workers)
                write(file, encode([digest(requests), digest(rows), rows]))
            a, b, rows = json.loads(file.read_bytes())
            require(digest(requests) == a and digest(rows) == b, "different cases")
            for (k, q, original), r in zip(batch, rows, strict=True):
                old = base.reproduce(original, r["prior"]["initial"]["prior"])
                require(
                    all(
                        r["prior"][key] == value
                        for key, value in old.items()
                        if key != "next"
                    ),
                    "diverged before experiment",
                )
            pins.append([a, b])
            print(m, ref, i + len(rows), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, ref, uid, carry, first, watch, engine.name, pins])
    write(dest / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    execute(a.src.resolve(), a.dest.resolve(), a.workers, a.probe)
