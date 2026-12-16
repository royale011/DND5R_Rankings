"""A wounded caster can pay for an actual Healing Word before re-entry.
Use both team assignments in the same controlled survey, even if no spell fires."""

import argparse
import json
from pathlib import Path

from . import vigil_partners as shared
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

CHANGES = ("vigil_sequence.mjs", "vigil_relay.mjs")


def build(src, out, uid, native):
    clone(src, out, native)
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "  const agree = s.view(W)",
                """  // Both actors are next eligible. Spend the Bard's bonus on
  // this turn while the ally confirms the trip. No DD until the next.
  if(v.eligible()){
     const record=s.view(B).observation.own.state;
     if(record.hp>0&&record.hp*2<=s.party.actors.find(x=>x.id===B).actor.p.hp)
       s.sceneTurn(B,t=>t.attempts.find(q=>q.adapterId==='vigil-heal'));
  }
  const agree = s.view(W)""",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "  const consent = operation(",
                """  let used=false;
  const selfOffer=id=>{
     if(id!==B||used||ready||!defender.location()||at(id)!==home||!able(id)||!channelFree(id,'bonus'))return [];
     const m=member(id);
     if(m.actor.hp*2>m.actor.p.hp)return [];
     return payments(m).filter(q=>q.claim.spell==='Healing Word'&&q.claim.rank===3&&q.channel==='bonus');
  };
  const heal=operation('vigil-heal','5etools-src/data/spells/spells-xphb.json#/spell/180',{
     propose:o=>selfOffer(o.actorId),
     precheck(o,d){
       assert.ok(selfOffer(o.actorId).some(x=>same(x,h.clean(d))));
       return {channel:'bonus',duration:0,occupancy:0,turn:leaseFor(B).token,payment:{timing:'start',claim:d.claim}};
     },
     resolve(ctx){
       assert.ok(ctx.paid&&ctx.actorId===B&&ctx.attempt.claim.rank===3&&at(B)===home);
       return {ok:true,apply:true,payload:{dice:Array.from({length:6},()=>random('preparation',4))}};
     },
     apply(ctx,r){
       const a=actor(B),before=a.hp,mod=a.p.prime;
       const amount=h.heal(a,r.payload.dice.reduce((s,t)=>s+t,mod));
       assert.ok(!used&&amount>0&&before+amount===a.hp);
       used=true;a.bonus=false;
       events.push({op:'healing',who:B,at:clock(),id:ctx.actionId,before,after:a.hp,mod,dice:r.payload.dice});
     }
  });
  const consent = operation(""",
            ),
            (
                "adapters: [defender.claim, consent, jump, lift, aid,help]",
                "adapters: [defender.claim,consent,jump,lift,aid,help,heal]",
            ),
        ],
    )
    return seal(out, files)


def protocol(sets):
    return {
        "rankEligible": False,
        "code": sha((HERE / "vigil_prepare.py").read_bytes()),
        "source": shared.plan(sets),
    }


def run(src, out, workers, probe):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external destination",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan, headers = json.loads((src / "complete.json").read_bytes())
    groups = list(shared.schedule())
    require(plan == digest(shared.plan(groups)), "different study")
    spec = protocol(groups)
    if probe:
        spec["probe"] = True
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "different schedule")
    heads = []
    for (m, r, p, c, native, jobs), (g, y, _, _, _, uid, pins) in zip(
        groups, headers, strict=True
    ):
        require((m, r) == (g, y), "wrong assignment")
        engine = build(src, out, uid, native)
        if probe:
            jobs = jobs[:2]
        pairs = []
        for i in range(0, len(jobs), 60):
            requests = [q for k, t, q, b in jobs[i : i + 60]]
            dest = out / f"{engine.name}-{i}.json"
            if not dest.exists():
                rows = shared.main.parent.transport.jobs(engine, requests, workers)
                write(dest, encode([digest(requests), digest(rows), rows]))
            x, y, rows = json.loads(dest.read_bytes())
            require(
                x == digest(requests)
                and y == digest(rows)
                and len(requests) == len(rows),
                "invalid records",
            )
            pairs.append([x, y])
            print(m, r, i + len(rows), len(jobs), flush=True)
        heads.append([m, r, uid, engine.name, pairs])
        verify_bundle(engine, engine.name)
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers, a.probe)
