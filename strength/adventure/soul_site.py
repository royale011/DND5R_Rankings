"""A deliberately conditional boundary. No automatic intervention on the ordinary route."""

import sys
from pathlib import Path

from . import handoff_door
from . import soul_journey as site
from . import soul_snapshot as initial
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "3a35f59744baf18688cbc5bc2f881916a98c35950bd07b85802d00e65be0cd4e"
VARIANTS = ("defer", "aid", "wait", "rest", "aimed")


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = site.build(root)
    require(path.name == PARENT, "changed search")
    f = opened(path)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  ordinary('leave-pack'",
                """  let bound=false;
  ordinary('present-remains',ref('contact-stones'),o=>!bound&&presentBody(o.actorId)&&proposal.accepts&&
    proposal.onSite&&!full.view(o.actorId).enemies.some(e=>!e.down)?[{}]:[],()=>yes(),()=>{
    const a=body(funeral);
    need(a.dead&&a.hp===0&&!a.exhaust&&!a.con,'unsupported condition');
    const slots=a.slots.slice();
    a.hp=1;a.dead=false;a.stable=false;a.failures=0;a.successes=0;
    awaiting.delete(funeral);lifeRecovery.delete(funeral);collapse.delete(funeral);deathDue.delete(funeral);
    bound=true;
    notes('conditional-return',{subject:funeral,place:at(funeral),hp:a.hp,slots,hd:a.hd});
  });
  ordinary('leave-pack'""",
            ),
            ("const ledger=()=>({appeal,", "const ledger=()=>({bound,appeal,"),
            # Substitute one legal allocation within the same recovery transaction.
            # No extra slot or independent application is awarded.
            (
                "      const r=restCall('apply',[restCall('finish',[req.actorId]).recovery]);",
                """      const a=body(req.actorId),old=[...a.slots],had=a.used.has('recovery');
      const r=restCall('apply',[restCall('finish',[req.actorId]).recovery]);
      if(r.status==='applied'&&proposal.priority&&req.actorId===rescuer&&bound){
        need(!had&&a.used.has('recovery')&&onPerson('wizard-book',rescuer)&&
             onPerson('ritual-note',rescuer)&&old[2]<a.p.slots[2],'no supported change');
        const supplied=[...a.slots];
        const cap=Math.ceil(level/2);
        const chosen=[...old];
        let budget=cap;
        for(const n of [3,2,1,5,4])while(n<=budget&&chosen[n-1]<a.p.slots[n-1]){
          chosen[n-1]++;budget-=n;
        }
        need(chosen[2]===old[2]+1&&supplied.every((s,j)=>s>=old[j]),'invalid target slot');
        for(let j=0;j<chosen.length;j++)a.slots[j]=chosen[j];
        notes('slot-choice',{old,chosen,cap,budget,book:onPerson('wizard-book',rescuer)});
      }""",
            ),
            # This route is a separate safe-hour control, not a new rest site for the parent.
            (
                "['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))",
                """(['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))||
          bound&&proposal.shelter&&o.actorId==='wizard'&&at(o.actorId)==='area31'&&
          full.view(o.actorId).laboratoryCeasefire&&!full.view(o.actorId).enemies.some(x=>!x.down)&&onPerson('wizard-book',o.actorId))""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = site.driver()
    trigger = "  if(q.variant.startsWith('survey')){"
    require(
        s.count(trigger) == 1 and s.count("  const rr=day.result();") == 1,
        "wrong continuation",
    )
    return (
        s.replace(
            "proposal:{load:",
            "proposal:{onSite:q.site,accepts:q.willing,shelter:['rest','aimed'].includes(q.group),priority:q.group==='aimed',load:",
        )
        .replace(
            trigger,
            """  touch('present-remains');
  const patient=()=>p.view(C);
  const injured=()=>patient().visible.people.find(e=>e.id===A&&e.prone&&!e.conscious);
  if(patient().visible.prone)assert.ok(select(p,C,'stand'));
  if(injured()&&q.group==='aid'){
    assert.ok(select(p,C,'cast-healing-word',{target:A,rank:1,route:'slot'}));
  }
  if(injured()&&q.group==='wait')assert.ok(p.keepWatch());
  const gather=()=>{
    if(p.view(A).own.state.hp&&p.view(A).visible.at==='area32'){
      if(p.view(A).visible.prone)assert.ok(select(p,A,'stand'));
      assert.ok(walkTo(p,A,'area31'));
    }
  };
  gather();
  assert.ok(walkTo(p,C,'area31'));
"""
            + trigger,
        )
        .replace(
            "  const rr=day.result();",
            """  if(['rest','aimed'].includes(q.group)){
    p.waitRound();
    p.rest([id]);
    gather();
  }
  const rr=day.result();
  assert.ok(rr.soul.bound&&rr.soul.issue.holder===id);
  const extra={states:rr.positions.filter(x=>[W,C,A,'rogue'].includes(x.id)),
      events:rr.history.filter(x=>['slot-choice','conditional-return','healing','stable-recovery','guarded-wait','reinforcements','patrol-order','patrol-post'].includes(x.kind)&&x.at>=when),
      resources:actors(),rest:rr.restReceipts,held:rr.soul.slots,
      moves:day.session.audit().slice(mark).filter(e=>e.type==='completion'&&e.actorId!==id&&[C,A].includes(e.actorId))
          .map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.to??e.declaration?.target??null,e.declaration?.rank??null])};
""",
        )
        .replace("transfer={when,moves,", "transfer={extra,when,moves,")
    )


def cases(calls):
    for q, prior in calls.values():
        for delay in VARIANTS:
            yield site.request(q, "survey") | {
                "site": True,
                "willing": True,
                "group": delay,
            }


def run(root, n, name="at-table"):
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    handoff_door.execute(root, n, code, driver(), name, cases(initial.calls()))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
