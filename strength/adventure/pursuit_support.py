"""Change only prior orders, a group initiative or a stated exterior condition."""

import argparse
import json
from pathlib import Path

from . import outpost_fire
from . import pursuit_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = trial.LAB
REAR = ["wizard", "cleric", "warlock", "Trobriand", "ordinary-shell", "rogue"]


def driver():
    files = trial.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "      const pick=patient??(id==='wizard'?ally:choose('wizard')??ally);",
                """      // The second seat is the agreed passenger. Leave an able
      // second ferryman free to transport themself or do another trip.
      const pick=patient??(q.method==='pair'||id==='wizard'?ally:choose('wizard')??ally);
      const otherFerry=plenty.find(d=>d.target!==id&&d.target!=='cleric');
      if(q.method==='pair'&&otherFerry&&!pick&&t.round<q.limit-1){
        spend(find('life-dodge'));h.end();return;
      }""",
            ),
            (
                "    const target = pillars.find((p) => p.humming);",
                """    const target=pillars.filter(p=>p.clear&&p.humming)
      .sort((a,b)=>a.feet-b.feet)[0];""",
            ),
            (
                "t.round >= q.limit-1 ? 'withdraw-dash' : 'withdraw-disengage'",
                "t.round >= q.limit-1 && !(q.step && here.room==='passage-13' && q.tail<=20) ? 'withdraw-dash' : 'withdraw-disengage'",
            ),
            (
                "    const spell = target ? find('dispel-pillar',",
                """    const reserve=q.reserve&&id==='warlock'&&
      m(id).actor.slots[4]===1&&m(id).actor.prepared.has('Dimension Door');
    const spell = target && !reserve ? find('dispel-pillar',""",
            ),
            (
                "  prefix.doors.push([now(),'11a-north','open']);",
                """  if(q.investigate){
"""
                + (trial.HERE / "pursuit_alert.js.inc").read_text()
                + """  }
  prefix.doors.push([now(),'11a-north','open']);""",
            ),
            (
                "    const target=guard();",
                """    if(q.investigate){
      const a=prefix.alert;
      if(a.first===null && arrows<20 && !a.silence &&
         a.distanceRoll.reduce((u,v)=>u+v)*a.guardSound>=a.within+a.leader)a.first=prefix.shots[0].at;
      if(a.first!==null && now()>=a.first+12){
        // Leader flew 40 and cast on its first response turn. Its next
        // action operates the door (legacy Mage Hand). Six other skulls
        // have their action. Clear ray, compact party, prior to a PC turn.
        a.open=now();
        if(a.silence){a.silence.end=now();m('cleric').actor.con='';}
        h.spendShots(20-arrows);
        prefix.arrows=arrows;prefix.enemies=enemies;
        return salvo();
      }
    }
    const target=guard();""",
            ),
            (
                "  prefix.enemies=enemies;\n  mark('11b-clear');",
                """  if(prefix.alert?.silence){
    assert.ok(now()<prefix.alert.silence.at+600 && m('cleric').actor.con==='Silence');
    prefix.alert.silence.end=now();m('cleric').actor.con='';
  }
  prefix.enemies=enemies;
  mark('11b-clear');""",
            ),
            ("const { openWorkshopExit }", "const { openWorkshopExit,atTrigger }"),
        ],
    )
    # The opener has no third action. Preserve the six independent spell
    # and reaction windows from the earlier volley, rebind actual resources.
    fire = (outpost_fire.HERE / "outpost_fire.js.inc").read_text()
    fire = fire[
        fire.index("  const casters=") : fire.index("  return {q,rankEligible:")
    ]
    fire = fire.replace("i<7;i++", "i<6;i++")
    files["life_runtime.mjs"] = outpost_fire.main.sim.HERE.joinpath(
        "life_runtime.mjs"
    ).read_bytes()
    files["driver.mjs"] = (
        b"import {injureAtZero} from './life_runtime.mjs';\n" + files["driver.mjs"]
    )
    install(
        files,
        "driver.mjs",
        [
            (
                "  const before=start(h);",
                """  function salvo(){
    const pre=start(h);
"""
                + fire
                + """    const v=unopened('skulls-in-11a');
    v.observation.volley={pre,log,after:state(h)};
    return v;
  }
  const before=start(h);""",
            )
        ],
    )
    return files


def version(parent):
    # The two symmetrical attempts use the same face on equal checks.
    # Only the random stream name uses the same identifier. Resolution,
    # witnessing, counterspell, payment and the outcome keep the real target.
    files = LAB.base.files(trial.child(parent))
    install(
        files,
        "workshop.mjs",
        [
            (
                "exit.extra('dispel/'+ctx.actorId+'/'+ctx.attempt.target,20)",
                "exit.extra('dispel/'+ctx.actorId+'/pillar-west',20)",
            )
        ],
    )
    return outpost_fire.actor(LAB.base.seal(parent.parent, files))


def schedule():
    for who in trial.SUBJECTS:
        yield who, "two", "pair", "west"
        yield who, "two", "pair", "step"
        yield who, "two", "walk", "east"
    for who in trial.SUBJECTS[:2]:
        yield who, "two", "pair", "reserve"
        for way in ("pair", "linked"):
            yield who, "two", way, "east"
        for way in ("pair", "linked"):
            yield who, "two", way, "last"
        for opt in ("normal", "clash", "hush"):
            yield who, "two", "pair", opt


def sample(who, plan, method, opt, n=trial.field.N):
    return [
        {
            **q,
            "step": opt in ("step", "reserve"),
            "reserve": opt == "reserve",
            "initiative": REAR if opt == "last" else q["initiative"],
            "investigate": opt in ("normal", "clash", "hush"),
            "hush": opt == "hush",
            "loud": opt in ("clash", "hush"),
            "policy": "interrupt",
        }
        for q in trial.sample(who, plan, method, opt, n)
    ]


def run(root, out, workers=1, pilot=False):
    require(
        not out.exists()
        and not out.is_relative_to(ROOT)
        and not root.is_relative_to(ROOT),
        "external only",
    )
    out.mkdir()
    config = json.loads((root / "entry/complete.json").read_bytes())
    entry = LAB.base.seal(out, driver()) / "driver.mjs"
    sealed = {}
    for who in trial.SUBJECTS[:1] if pilot else trial.SUBJECTS:
        base = root / "all/bases/workshop_exit" / config["actors"][who]
        verify_bundle(base, base.name)
        sealed[who] = version(base)
    results = []
    for key in schedule():
        who = key[0]
        if who not in sealed:
            continue
        batch = trial.field.execute(
            entry, sealed[who], sample(*key, n=2 if pilot else trial.field.N), workers
        )
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(batch))
        results.append([name, digest(batch)])
        print(name, len(batch), sum("volley" in b for b in batch), flush=True)
    for path in [*sealed.values(), entry.parent]:
        verify_bundle(path, path.name)
    write(
        out / "complete.json",
        encode(
            {
                "versions": {k: v.name for k, v in sealed.items()},
                "driver": entry.parent.name,
                "pilot": pilot,
                "rankEligible": False,
                "results": results,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.root.resolve(), args.out.resolve(), args.workers, args.pilot)
