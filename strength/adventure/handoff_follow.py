"""The barracks guard has a real key. Compare pursuit after witnessed departure."""

import sys
from pathlib import Path

from . import handoff_door as door
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root):
    parent = door.build(root)
    files = opened(parent)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "return yes([moveEffect([ctx.actorId],at(ctx.actorId),p.landing)],{feet:10});",
                """return yes([moveEffect([ctx.actorId],at(ctx.actorId),p.landing)],{feet:10,witness:
        !!full&&able('troll35')&&at('troll35')==='white35-rim'&&full.visible('troll35',ctx.actorId)});""",
            ),
            (
                "turnLease.moved+=payload.feet;if(full)queue.push({event:'approach-arrival',actor:ctx.actorId});",
                """turnLease.moved+=payload.feet;if(payload.witness)full.witness(ctx.actorId);if(full)queue.push({event:'approach-arrival',actor:ctx.actorId});""",
                2,
            ),
        ],
    )
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  function install({adapters,ordinary,mutation,yes}){",
                """  let trail=null;
  function witness(id){
    trail={at:clock(),seen:id};
    note('saw-crossing',{observer:'troll35',...trail,atRim:at('troll35')});
  }
  // No clairvoyant pursuit into the next room. Only an immediate crossing
  // after witnessing the party and finding no active opponent left here.
  function follows(){
    return trail&&clock()>trail.at&&clock()<=trail.at+6&&at('troll35')==='white35-rim'&&
      able('troll35')&&!intruders.some(id=>able(id)&&visible('troll35',id));
  }
  function install({adapters,ordinary,mutation,yes}){""",
            ),
            (
                "    npcAction('2e-guard-move'",
                """    npcAction('follow-white','area35',id=>id==='troll35'&&follows()&&
      body(id).speed>=10&&!gateState().fieldActive('white35/32')?[{}]:[],ctx=>{
      const moveTo=gateState().whiteCrossing(ctx.actorId,'white35/32');
      const from=at(ctx.actorId);
      if(moveTo.blocked||moveTo.landing!=='white32-rim')throw Error('invalid passage');
      return yes([move([ctx.actorId],from,moveTo.landing)],{from,landing:moveTo.landing,feet:10,trail});
    },(ctx,{payload})=>{note('crossed-after-party',{...payload,actor:ctx.actorId,held:held.get(ctx.actorId).has('key-troll')});trail=null;},'movement');
    npcAction('2e-guard-move'""",
            ),
            (
                "          if(able(id)&&(guardAttack(id).length||npcDestination(id)))act(id,['2e-guard-move','2e-guard-attack']);",
                """          if(id==='troll35'&&follows()){
            const needsKey=gateState().fieldActive('white35/32');
            if(!needsKey||gateState().canApply(id,'key-troll','white35/32'))
               act(id,needsKey?['apply-key','follow-white','2e-guard-attack']:['follow-white','2e-guard-attack']);
          }else if(able(id)&&(guardAttack(id).length||npcDestination(id)))act(id,['2e-guard-move','2e-guard-attack']);""",
            ),
            (
                "if(!body('troll35').dead&&(intruders.some(id=>area(id)==='35')||fireHit.has('troll35')))",
                "if(!body('troll35').dead&&(intruders.some(id=>area(id)===area('troll35'))||fireHit.has('troll35')))",
            ),
            (
                "const thisApproach={keys,roster,visible,",
                "const thisApproach={keys,roster,witness,visible,",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver():
    return door.driver().replace(
        "return {q,start,phases,stop,line,earlier,foe,problem,",
        """const trail=r.history.filter(e=>['saw-crossing','crossed-after-party'].includes(e.kind));
 const passage=audit.filter(e=>e.actorId==='troll35'&&e.type==='completion'&&['apply-key','follow-white'].includes(e.adapterId)).map(e=>[e.at,e.adapterId,e.channel,e.declaration?.key??null]);
 return {q,start,phases,stop,line,earlier,foe,problem,trail,passage,""",
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    door.execute(root, int(sys.argv[2]), build(root), driver(), "pursuit", door.plans())
