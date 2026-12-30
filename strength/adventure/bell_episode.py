"""Recover a matched R3 opening. Preserve the signed encounters and actual item ownership."""

from pathlib import Path

from . import ritual_sides as parent
from .chain_catalog import require
from .continuity_edition import install, opened, seal

HERE = Path(__file__).parent


def edition(work, base):
    files = opened(base)
    scene, npc = parent.SCENE, parent.NPC
    files["adventure/bell_policy.mjs"] = (HERE / "bell_policy.mjs").read_bytes()
    install(
        files,
        "adventure/ritual_attention.mjs",
        [
            (
                "function decide(round,part,figures,travel,last){",
                "function decide(round,part,figures,travel,last,shift){",
            ),
            ("const danger=({ritual:0,", "const danger=shift&&rod?-1:({ritual:0,"),
        ],
    )
    src = files[npc].decode()
    cut = src[src.index("  function npcTurn(){") : src.index("  function forceSave(")]
    require(cut.startswith("  function npcTurn(){") and "const old=attention===" in cut, "changed enemy")
    install(
        files,
        npc,
        [
            (
                "export function createVecna({held,",
                """import {strategies,consider,approach,handling} from './bell_policy.mjs';
export function createVecna({loose,strategy,held,""",
            ),
            (
                "  let asleep=false;",
                """  const observed=new Set();
  let hand=strategies[strategy].ready?'empty':'dagger',promised=false;
  let asleep=false;""",
            ),
            (
                "    if(amount>0)observer.witness",
                """    if(amount>0&&name==='Rod of Seven Parts')observed.add(id);
    if(amount>0)observer.witness""",
            ),
            (
                "  return {depth:at,walk:",
                """  return {depth:id=>id==='Vecna'?x:at(id),claiming:()=>promised,
    settled:claim=>{if(hand!=='chime'||claim!==promised)throw Error('inconsistent hand');
      promised=false;if(!claim)hand='empty';},walk:""",
            ),
            (cut, (HERE / "bell_turn.js.inc").read_text()),
        ],
    )
    install(
        files,
        scene,
        [
            ("['attention','decline'", "['strategy','rescue','attention','decline'"),
            ("const {attention='observe'", "const {strategy='wait',rescue='late',attention='observe'"),
            (
                "  const entry={seed,",
                """  need(['late','near'].includes(rescue),'unknown rescue');
  const entry={seed,""",
            ),
            ("createVecna({held,attention,", "createVecna({loose:bellOnFloor,strategy,held,attention,"),
            (
                "  function loseHeldObjects(){",
                (HERE / "bell_custody.js.inc").read_text() + "  function loseHeldObjects(){",
            ),
            (
                "if(!id||zone(id)!==cave||pc(id).hp!==0)continue;",
                "if(!id||id==='Vecna'||zone(id)!==cave||pc(id).hp!==0)continue;",
            ),
            (
                "    }\n  }\n  function collect(id,item){",
                "    }\n    settleBell();\n  }\n  function collect(id,item){",
            ),
            (
                "if(!own && !(item==='chime'&&vecna.read().asleep))return false;",
                """const awake=!vecna.read().asleep;
    if(!own && !(item==='chime'&&(!awake||rescue==='near'&&!held(id,'rod'))))return false;""",
            ),
            ("owner:place.owner,room,ground:", "owner:place.owner,room,awake,ground:"),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            (
                "    b.custody=",
                """    b.defense=seen.filter(e=>['defender-start','appraise','aim','access-window','object-budget','draw-dagger',
      'enemy-took','enemy-dropped','picked-item','dropped-item','vecna-move','afterthought','rotten-fate',
      'knocked-out','witness','dropped-to-zero','A2-ruby-used','injury','death-save','rebuke-resolution'].includes(e.kind));
    b.custody=""",
            ),
        ],
    )
    return seal(work, files)
