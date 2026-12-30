"""Deaths after a failed black-gate action have an exact own-turn anchor.
Do not infer an initiative for earlier off-turn losses in the approach."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import handoff_gates
from . import handoff_vault as previous
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent


def build(root):
    work = root / "vault"
    parent = previous.build(work)
    files = opened(parent)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  function applyHits(hits){",
                """  const collapse=new Map();
  function applyHits(hits){""",
            ),
            (
                "const r=gates.disrupt(ctx.actorId,ctx.attempt.gate,p.q.proof);applyHits(p.hits);",
                """const r=gates.disrupt(ctx.actorId,ctx.attempt.gate,p.q.proof);applyHits(p.hits);
      const hit=body(ctx.actorId);
      if(pcIds.includes(ctx.actorId)&&p.hits.length&&hit.hp===0&&!hit.dead){
        collapse.set(ctx.actorId,clock());
        notes('gate-casualty',{actor:ctx.actorId,gate:ctx.attempt.gate,point:at(ctx.actorId),hp:hit.hp});
      }""",
            ),
            (
                "      if(d.event==='life'){",
                """      if(d.event==='gate-save'){
        const a=body(d.actor);
        if(deathDue.get(d.actor)!==d.due||a.dead||a.hp>0||a.stable||collapse.get(d.actor)!==d.fell)return;
        need(clock()===d.due && clock()>d.fell && (clock()-d.fell)%6===0,'wrong owner time');
        const before=health(d.actor);
        a.deathSave(dice);deathDue.delete(d.actor);
        notes('gate-save',{actor:d.actor,before,after:health(d.actor),sourceRef:ref('life')});
        return;
      }
      if(d.event==='life'){""",
            ),
            (
                "        }else if(!a.stable){gap('Unstable zero-HP",
                """        }else if(!a.stable&&collapse.has(id)){
          if(!deathDue.has(id)){
            const fell=collapse.get(id),due=fell+6*(Math.floor((clock()-fell)/6)+1);
            if(due<horizon){
              deathDue.set(id,due);
              session.schedule({at:due,adapterId:world.id,sourceRef:ref('life'),event:'gate-save',actor:id,due,fell});
            }
          }
        }else if(!a.stable){gap('Unstable zero-HP""",
            ),
        ],
    )
    return seal(work, files)


def script():
    old = handoff_gates.JS.read_text()

    def patch(a, b):
        nonlocal old
        require(old.count(a) == 1, "unknown step " + a[:42])
        old = old.replace(a, b)

    patch(
        "      phase.healed=!!chooseOne(p,C,v=>v.attempts.filter(d=>d.adapterId==='cast-healing-word'&&\n       d.route==='slot'&&d.target===id).sort((a,b)=>a.rank-b.rank)[0]);",
        "      phase.healed=false;\n      p.turn(C,v=>{\n        if(phase.healed)return null;\n        const spell=v.attempts.filter(d=>d.adapterId==='cast-healing-word'&&d.route==='slot'&&d.target===id)\n             .sort((a,b)=>a.rank-b.rank)[0];\n        phase.healed=!!spell;\n        return spell??null;\n      });",
    )
    patch(
        "    phase.up=!!current().own.state.hp;",
        """    phase.up=!!current().own.state.hp;
    if(phase.up&&current().visible.prone)phase.stood=!!select(p,id,'stand');
    if(phase.up&&!carries(p.view(W),key))phase.recovered=!!select(p,W,'take',{item:key});""",
    )
    patch(
        "'cast-healing-word','open-black'", "'cast-healing-word','stand','open-black'"
    )
    patch(
        " const r=day.result(),audit=",
        """ // If recovery didn't occur immediately, settle only the emergency
 // window while the casualty is still unstable. Time does not buy a key.
 const gap=phases.find(z=>z.down&&!z.up);
 if(gap)for(let i=0;i<5;i++){
   const status=p.view(gap.id).own.state;
   if(status.dead||status.hp>0||status.stable)break;
   p.waitRound();
 }
 const r=day.result(),audit=""",
    )
    patch(
        "return {q,start,phases,stop,",
        """return {q,start,phases,stop,
   emergencies:r.history.filter(x=>['gate-save','gate-casualty','healing'].includes(x.kind)&&x.at>=start.at),""",
    )
    # Normalize only the new bundle address, never a die, event or position.
    patch("import {resolve}", "import {basename,resolve}")
    patch(
        "update(JSON.stringify(value))",
        "update(JSON.stringify(value).replaceAll(basename(resolve(dir)),'ef03e5005366c0612abee87d3f34014ee3a2c648a26b9e706ddae9148f9e898d'))",
    )
    return old


def targets(root):
    for s in handoff_gates.plans():
        f = root / "2E" / (digest(s) + ".json")
        former = json.loads(f.read_bytes())
        require(
            former["q"] == s
            and former["driver"] == digest(handoff_gates.JS.read_text()),
            "missing parent",
        )
        if any(t.get("down") for t in former["phases"]) or s["seed"] == 3:
            yield s, former


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    code = build(root)
    js = root / "after-key.mjs"
    if not js.exists():
        js.write_text(script())
    require(js.read_text() == script(), "changed driver")
    folder = root / "rescue"
    folder.mkdir(exist_ok=True)
    req = []
    old = {}
    for spec, prior in targets(root):
        key = digest(spec)
        old[key] = prior
        req.append(
            Job(key, ["node", str(js), str(code), json.dumps([spec])], timeout=100)
        )
    print(len(req), flush=True)
    for t in run_jobs(req, n):
        if t.error or t.timed_out or t.exitcode or t.stdout_truncated:
            raise ValueError(str(t.stderr[:660]))
        x = json.loads(t.stdout)
        q = old[t.key]
        require(
            x["start"] == q["start"] and x["q"] == q["q"] and not x["rankEligible"],
            "prior changed",
        )
        if not any(e.get("down") for e in q["phases"]):
            require(
                q["stamp"] == x["stamp"]
                or (
                    x["receipts"] == q["receipts"]
                    and x["actors"] == q["actors"]
                    and x["rolls"] == q["rolls"]
                    and x["halted"] == q["halted"]
                    and x["passed"] == q["passed"]
                ),
                "untriggered change",
            )
        dest = folder / (t.key + ".json")
        value = encode(x | dict(driver=digest(script()), code=code.name))
        if dest.exists():
            require(dest.read_bytes() == value, "different outcome")
        else:
            dest.write_bytes(value)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
