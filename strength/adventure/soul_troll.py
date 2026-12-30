"""A guard who gets back up during regrouping is still a threat. Echoes never teach the wizard about an unseen creature."""

import sys
from pathlib import Path

from . import handoff_door, roving
from . import soul_court as court
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "fa7e869e6dce0c8c9a69d9c626e1d8d89d30ac391296a20c05a317ae98b94132"


def build(root):
    orig = root / "vault" / PARENT
    if not orig.exists():
        orig = court.build(root)
    require(orig.name == PARENT, "new court")
    f = opened(orig)
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "  function view(id){return {",
                """  const seenGrowth=new Map();
  function view(id){return {
    burnNotice:w.proposal.preferFire&&area(id)==='32'&&seenGrowth.has(id),""",
            ),
            (
                "a.rev++;note(p.id==='troll35'?",
                """a.rev++;
          if(p.id==='troll35'&&a.hp>before&&area(p.id)==='32'){
            const viewers=pcIds.filter(id=>able(id)&&visible(id,p.id));
            for(const id of viewers)seenGrowth.set(id,clock());
            note('closes-wounds',{before,after:a.hp,viewers,point:at(p.id)});
          }
          note(p.id==='troll35'?""",
            ),
            (
                "unstable:troll(g)&&column.includes(g)&&!body(g).dead,",
                """unstable:troll(g)&&!body(g).dead&&(column.includes(g)||
          w.proposal.preferFire&&id==='wizard'&&area(id)==='32'&&seenGrowth.has(id)&&able(id)),""",
            ),
            (
                "if(ctx.attempt.target==='line33'){",
                """if(ctx.attempt.target==='troll35'&&name==='Fire Bolt'&&area(ctx.actorId)==='32'){
          note('burn-check',{actor:ctx.actorId,known:seenGrowth.has(ctx.actorId),weak:body('troll35').hp*2<=body('troll35').maxHp,
          seenAt:seenGrowth.get(ctx.actorId)??null,alternatives:options32(ctx.actorId),point:at('troll35'),
          hit:payload.hits.some(h=>h.id==='troll35'&&h.amount>0)});
        }
        if(ctx.attempt.target==='line33'){""",
            ),
        ],
    )
    policy = "doomvault_approach_policy.mjs"
    change(
        f,
        policy,
        [
            (
                "      for(const {point} of v.visible.spaces){",
                """      if(v.visible.burnNotice&&seen.some(g=>g.id==='troll35'&&g.bloodied)){
        const bolt=a.find(is('cast-fire-bolt',{target:'troll35'}));
        if(bolt)return bolt;
      }
      for(const {point} of v.visible.spaces){""",
            ),
            (
                "    if(!returning&&!clear())p.waitRound();",
                """    if(!returning&&!clear())p.waitRound();
    if(rounds===40&&!returning&&clear()){
      regroup(p);
      if(clear())return true;
      // Someone became a visible attacker while aid was being given.
      // All of the intervening actions remain spent.
      if(party.some(g=>p.view(g).visible.area==='32'&&enemies(p.view(g)).length))continue;
      return false;
    }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        court.driver()
        .replace("proposal:{lane:", "proposal:{preferFire:q.fire,lane:")
        .replace(
            "return {q,at:r.at",
            """const observations=r.history.filter(e=>['burn-check','closes-wounds','troll-regeneration'].includes(e.kind));
 const lastTroll=r.positions.find(x=>x.id==='troll35');
 return {q,observations,lastTroll,at:r.at""",
        )
    )


def cases(rows, scope):
    for q in court.cases(rows):
        if q["lane"] == "previous":
            continue
        key = digest(q)
        old = scope(key)
        require(
            old["q"] == q
            and old["code"] == PARENT
            and old["driver"] == digest(court.driver()),
            "bad parent",
        )
        # Recovery can only extend an interrupted attempt to leave the court.
        if old["stop"] == "courtyard":
            yield q | {"fire": False}
        # A changed preference is tested across both full cohorts, not just
        # in losses or in the four observations that led here.
        yield q | {"fire": True}


def run(root, n, name="heat", pilot=False):
    import json

    code = build(root)
    print(code.name, digest(driver()), flush=True)
    base = roving.sources()

    def fetch(stamp):
        return json.loads((root / "scope" / (stamp + ".json")).read_bytes())

    tasks = (
        cases(base, fetch)
        if not pilot
        else (
            q | {"fire": v}
            for q in court.cases(base)
            if q["lane"] == "square" and q["level"] == 9 and q["seed"] in (15, 23)
            for v in (False, True)
        )
    )
    handoff_door.execute(root, n, code, driver(), name, tasks)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
