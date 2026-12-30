"""Observe the same F2 initiative through the sixth round and the aftermath."""

import json

from .aftermath_edition import add, constants, ordinary
from .cove_eye_edition import install
from .field_profiles import require
from .validation import encode

SPACE = "adventure/icecrown_geometry.mjs"
ACT = "adventure/icecrown_npcs.mjs"
PLAN = "adventure/icecrown_finish_policy.mjs"


def apply(body, parent, mode, policy, control):
    require(
        mode in ("square", "alternating") and policy in ("care", "usual", "firstAid"),
        "unknown chamber trial",
    )
    constants(body, policy, mode)
    for k in ("aftermath_distance.mjs", "aftermath_crown.mjs"):
        add(body, k)
    if control:
        key, _, _ = ordinary(body, 19, "Cleric")
        path = "adventure/icecrown-binding.json"
        b = json.loads(body[path])
        require(b["picks"][1] == "Cleric:19:0:0:0:0", "wrong source seat")
        b["picks"][1] = key
        body[path] = encode(b)
        install(
            body,
            ACT,
            [("m.actor.p.cls===ids[i]", "m.actor.p.cls===(i===1?'Ref':ids[i])")],
        )
        install(
            body,
            "adventure/icecrown.mjs",
            [
                (
                    "wearingArmor:['Cleric','Rogue'].includes(id)",
                    "wearingArmor:id==='Rogue'",
                )
            ],
        )
    raw = body[SPACE].decode()
    old = raw[raw.index("  function next(") : raw.index("  const walkAcross=")]
    install(
        body,
        SPACE,
        [
            (
                "const dist=(a,b)=>5*Math.max(0,a.x-b.x-b.w+1,b.x-a.x-a.w+1,a.y-b.y-b.w+1,b.y-a.y-a.w+1);",
                "import {distance as dist,walks} from './aftermath_crown.mjs';",
            ),
            ("  const seats=", "  const walk=walks();\n  const seats="),
            (
                "if(remaining<5||dist(p,q)!==5||!free(q,p.zone,id))return false;",
                "if(!walk.move(id,p,q,remaining,k=>free(k,p.zone,id)))return false;",
            ),
            (
                old,
                """  function next(id,goal){const z=zone(id);return walk.next(id,at.get(id),p=>goal(p,z),p=>free(p,z,id));}\n""",
            ),
            (
                "return {zone,pos,distance,targets,move,",
                "return {walk,zone,pos,distance,targets,move,",
            ),
        ],
    )
    install(
        body,
        ACT,
        [
            (
                "    if(!a.hp&&!a.dead)a.deathSave(day.rd[a.sccIndex]);",
                """    space.walk.begin(id);
    if(!a.hp&&!a.dead&&!a.stable){
      const prior=[a.failures,a.successes];
      a.deathSave(day.rd[a.sccIndex]);
      log('mortality',{id,prior,after:[a.failures,a.successes],hp:a.hp,dead:a.dead,stable:a.stable});
    }""",
            ),
            ("left-=5;log('move'", "left-=space.walk.spent(id);log('move'"),
            (
                "const boundary={kind:'turn',round,actorId:owner};step++;",
                """const boundary={kind:'turn',round,actorId:owner};step++;
      log('roster',{crew:ids.map(k=>{const a=unit(k);return [a.hp,a.dead,a.stable,a.failures,a.successes]}),
         liberated:dragon.bonds==='unbound',dragonHP:dragon.hp,hostile:monsters.map(e=>e.hp)});""",
            ),
        ],
    )
    install(
        body,
        PLAN,
        [
            (
                "export function finishPolicy(api,config){",
                """import {tend} from './aftermath_crown.mjs';
import {plan as recovery} from './aftermath_config.mjs';
export function finishPolicy(api,config){""",
            ),
            ("  const rescued=", "  const care=tend({...api,ids});\n  const rescued="),
            (
                "    if(roomCleared()&&rescued()&&z(id)===real){",
                """    if(roomCleared()&&care.help(id,ctx))return;
    if(roomCleared()&&rescued()&&z(id)===real){""",
            ),
            (
                "a.hit(raw,day.r,false,critical);",
                "a.hit(raw,day.r,false,critical);if(from>0&&!a.hp)prone.add(id);",
            ),
            (
                "terminal:()=>!!failed||ids.every(id=>unit(id).dead)||roomCleared()&&(dragon.dead||delivered()||delivery==='hold'&&holder()!==D||plan==='none')",
                """terminal:()=>{
        if(failed)return true;
        const nobody=ids.every(id=>!able(id));
        if(nobody&&!roomCleared()&&!dragon.dead)return false;
        if(nobody&&!care.needsDecision())return true;
        return roomCleared()&&(dragon.dead||delivered()||delivery==='hold'&&holder()!==D||plan==='none')&&
             (recovery==='usual'||!ids.some(id=>!unit(id).dead&&unit(id).hp===0&&!unit(id).stable));
      }""",
            ),
        ],
    )


def plans(pilot):
    for start in ([1] if pilot else [23146101, 23679201]):
        for i in range(3 if pilot else 32):
            for strategy in ("mass", "heal"):
                for name, control in (
                    ("usual", False),
                    ("care", False),
                    ("firstAid", False),
                    ("care", True),
                ):
                    if control and strategy == "heal":
                        continue
                    for mode in ("square", "alternating"):
                        yield {
                            "day": "4A",
                            "mode": mode,
                            "seed": start + i,
                            "plan": name,
                            "control": control,
                            "opening": strategy,
                        }
