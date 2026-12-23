"""The same occupants, two patrol responses, two barracks tactics and two courtyard plans."""

import json
import sys
from pathlib import Path

from . import handoff_aid as aid
from . import handoff_arm as arm
from . import handoff_door as door
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
MODES = (
    "post",
    "chase",
    "hold-post",
    "hold",
    "defend-post",
    "defend-chase",
    "defend-hold-post",
    "defend-hold",
    "unassisted",
)


def plans(mode):
    require(mode in MODES, "unsupported decision")
    yield from arm.plans(mode)


def build(root):
    files = opened(aid.build(root, "chase"))
    rules = json.loads(files["doomvault.json"])["rules"]
    for name, level in (("Evoker", 12), ("Thayan Apprentice", 4)):
        casting = rules[name]["row"]["spellcasting"][0]
        require(
            str(level) + "th-level" in casting["headerEntries"][0]
            and "fire bolt" in str(casting["spells"]["0"]),
            "incorrect NPC spell",
        )
    f = "doomvault_approach.mjs"
    text = files[f].decode()
    lo = text.index("      const id=ctx.actorId,{target}=ctx.attempt,r=hostile.get(id)")
    hi = text.index("    npcAction('follow-white'", lo)
    change(
        files,
        f,
        [
            ("  Evoker:{ranged:[7,dicePart(1,10", "  Evoker:{ranged:[7,dicePart(3,10"),
            (text[lo:hi], (HERE / "barracks_sequence.js.inc").read_text()),
            (
                "  function guardAttack(id){",
                """  const committed=new Map();
  const rangedProfile=id=>attacks[hostile.get(id).profile]?.ranged;
  // Offer generation is read-only. Never consume the next die by opening
  // another character's view, waiting or enumerating unused targets.
  function choose(id,candidates,strike){
    const serial=1+(committed.get(id)??0);
    const ticket=createHash('sha256').update(JSON.stringify([w.opening,id,serial,strike])).digest().readUInt32LE();
    return candidates[Math.floor(ticket*candidates.length/2**32)];
  }
  function guardAttack(id){""",
            ),
            (
                "closest[(r.order+Math.floor(clock()/6))%closest.length]",
                "choose(id,closest,0)",
            ),
            (
                "    return trail&&clock()>",
                "    return !process.env.VAULT_POLICY.endsWith('post')&&trail&&clock()>",
            ),
            (
                "note('saw-crossing',{observer:'troll35',",
                "note('saw-crossing',{squad:[...hostile].filter(([k,z])=>z.home==='post35'&&k!=='troll35'&&able(k)).length,observer:'troll35',",
            ),
        ],
    )
    files[f] = b"import {createHash} from 'node:crypto';\n" + files[f]
    change(
        files,
        "doomvault.mjs",
        [
            (
                "clock,horizon,dice,lane,prone",
                "opening:['vault/guard/v1',seed,level],clock,horizon,dice,lane,prone",
            )
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "process.env.VAULT_POLICY==='hold'?",
                "process.env.VAULT_POLICY.includes('hold')?",
            ),
            (
                "rounds:10,evade:['evoker','apprentice-cell']",
                "rounds:10,evade:process.env.VAULT_POLICY.startsWith('defend-')?[]:['evoker','apprentice-cell']",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver():
    raw = aid.driver("chase")
    before = "return {q,start,phases,stop,line,earlier,foe,problem,care,"
    require(raw.count(before) == 1, "wrong guard driver")
    return raw.replace(
        before,
        """const salvos=r.history.filter(e=>e.kind==='guard-action')
   .map(e=>[e.at,e.actor,e.ordinal,e.steps]);
 const appearances=r.history.filter(e=>e.kind==='guard-move'&&['evoker','apprentice-cell'].includes(e.actor))
   .map(e=>[e.at,e.actor,e.to]);
 return {q,start,phases,stop,line,earlier,foe,problem,salvos,appearances,care,""",
    )


def run(root, n, limit=None):
    code = build(root)
    door.execute(
        root,
        n,
        code,
        driver(),
        "guards",
        [s for m in MODES for s in list(plans(m))[:limit]],
    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
