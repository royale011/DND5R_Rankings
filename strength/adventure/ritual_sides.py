"""One missing class per party. Preserve seat, item authority and native role restrictions."""

import json
from functools import lru_cache
from pathlib import Path

from . import aftermath_edition as seats
from . import veor_trials as previous
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .field_profiles import packet_rows
from .validation import encode

HERE = Path(__file__).parent
ROSTER = ("Wizard", "Bard", "Paladin", "Rogue")
SIDES = ("full", *ROSTER)
SCENE = previous.base.SCENE
NPC = previous.base.NPC
PLAY = previous.base.POLICY
SOURCE = "af50ce0c96e79dc3cc1521b2c2b77a8060c0984e2ab5c1c6a8273ecd1af02309"
PROFILE = "ad3811339a1d0e067081c5dee6dc68c576637d5487dacf4f68cecd7806e539e7"


@lru_cache(maxsize=1)
def ordinary():
    (row,) = packet_rows("Ref", 20, None)
    p = row["profile"]
    require(
        row["source"] == SOURCE
        and row["digest"] == PROFILE
        and p["level"] == 20
        and p["hp"] == 122
        and p["ac"] == 16
        and p["stat"] == [1, 2, 2, 2, 2, 2]
        and p["save"] == p["stat"]
        and p["atts"] == 1
        and not any(p[k] for k in ("known", "trained", "gear", "slots")),
        "different level 20 reference",
    )
    # The same printed rest rules and ability source apply at both levels.
    rules, pins = seats.reference(19)
    return {
        "identity": "Ref",
        "level": 20,
        "profile": p,
        "sourceId": "adventure-source-input-v1:" + SOURCE + "#/profiles/0/alternatives/0",
        "access": rules["access"],
        "martial": rules["martial"],
    }, pins


def bind(files, slot):
    ctrl, pins = ordinary()
    packet = json.loads(files["packet.json"])
    packet["control"] = ctrl
    packet["sources"] += pins
    files["packet.json"] = encode(packet)
    path = "adventure/ordinary_seat.mjs"
    files[path] = (seats.HERE / "ordinary_seat.mjs").read_bytes()
    install(
        files,
        path,
        [
            ("member.id === 'warlock'", f"member.id === '{slot}'"),
            ("sel.level === 10", "sel.level === 20"),
            (
                "  const { snapshot, enumerate, commit, plan } = io;",
                """  const { plan } = io;
  const {snapshot,enumerate,commit}=authority.extendPayment({id,actor,io});""",
            ),
        ],
    )
    install(
        files,
        "adventure/party_source.mjs",
        [
            (
                "import {loadEdition}",
                "import {referenceRow, bindReference} from './ordinary_seat.mjs';\nimport {loadEdition}",
            ),
            (
                "for(const member of members){",
                """for(const member of members){
    if(member.pick==='Ref:20:0:0:0:0'){
      rows.set(member.id,referenceRow(member,packet.control));continue;
    }""",
            ),
            (
                "for(const [id,r] of rows){",
                """for(const [id,r] of rows){
    if(r.reference){
      actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn,extendPayment}));
      continue;
    }""",
            ),
        ],
    )
    install(
        files,
        SCENE,
        [
            ("id,pick:picks[i],", f"id,pick:id==='{slot}'?'Ref:20:0:0:0:0':picks[i],"),
            ("const armor=id=>id===", "const armor=id=>pc(id).p.cls==='Ref'?pc(id).p.ac:id==="),
            ("a.strikes===2&&id==='Paladin'", "a.strikes===2&&pc(id).p.cls==='Paladin'"),
        ],
    )
    install(
        files,
        NPC,
        [
            ("const aura=pal.hp>0", "const aura=pal.p.cls==='Paladin'&&pal.hp>0"),
            ("-Number(id==='Paladin')", "-Number(pc(id).p.cls==='Paladin')"),
            ("if(id==='Paladin')parts.push", "if(a.p.cls==='Paladin')parts.push"),
        ],
    )
    if slot == "Paladin":
        install(files, PLAY, [("s,id,'rod-attack',{strikes:2}", "s,id,'rod-attack',{strikes:1}")])
    if slot == "Bard":
        install(files, PLAY, [("run(s,'Bard','address-crowd');", "run(s,'Rogue','address-crowd');")])


def edition(root, parent, slot, counter=None):
    require(slot in SIDES, "unknown character")
    files = opened(parent)
    for src in ("target_draw.mjs", "ritual_attention.mjs"):
        files["adventure/" + src] = (HERE / src).read_bytes()
    if slot != "full":
        bind(files, slot)
    install(
        files,
        SCENE,
        [
            ("['decline','defense','seed'", "['attention','decline','defense','seed'"),
            ("const {decline=false,", "const {attention='observe',decline=false,"),
            ("createVecna({row:row('vecna'),", "createVecna({held,attention,row:row('vecna'),"),
            (
                "!encounter && id==='Bard' && !foresightEnd",
                "!encounter && ['Bard','Wizard'].includes(id) && !foresightEnd",
            ),
            ("pc('Bard').slotTurn=false;foresightEnd", "pc(ctx.actorId).slotTurn=false;foresightEnd"),
            ("note('foresight-paid',{until:", "note('foresight-paid',{caster:ctx.actorId,until:"),
            (
                "{parent,entry,at,won,",
                """{parent,entry,at,won,
      roster:ids.map(id=>{const a=pc(id);return [id,a.p.cls,a.p.hp,armor(id),a.p.save,a.p.atts];}),""",
            ),
        ],
    )
    install(
        files,
        PLAY,
        [
            (
                "const did=s.view('Bard').knownSpells",
                "['Bard','Wizard'].some(caster=>s.view(caster).knownSpells",
            ),
            (
                "tryAction(s,'Bard','forecast',{grant:x.grant}));",
                "tryAction(s,caster,'forecast',{grant:x.grant})));",
            ),
            (
                "if(!did)return 'preparation-unavailable';",
                "// Continue without the buff if neither ally can pay.",
            ),
        ],
    )
    npc = files[NPC].decode()
    cut = npc[npc.index("  function npcTurn(){") : npc.index("  function forceSave(")]
    install(
        files,
        NPC,
        [
            (
                "export function createVecna({row,",
                "import {visibleThreats} from './ritual_attention.mjs';\nexport function createVecna({held,attention,row,",
            ),
            (
                "  let asleep=false;",
                "  const observer=visibleThreats(seed,attention,note);\n  let asleep=false;",
            ),
            (
                "    if(!see(id)||!available())return false;",
                """    if(see(id))observer.witness(id,'cast');
    if(!see(id)||!available())return false;""",
            ),
            ("      note('rod-attack'", "      observer.witness(id,'swing');\n      note('rod-attack'"),
            (
                "    const knock=before",
                """    if(amount>0)observer.witness(id,name==='Rod of Seven Parts'?'impact':'harm');
    const knock=before""",
            ),
            (cut, (HERE / "ritual_attack.js.inc").read_text()),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            (
                "  b.ops=",
                """  b.roster=r.report.roster;
  b.front=r.report.notes.filter(e=>['crowd-persuasion','neverember-pattern-save','foresight-paid','touched','unreality-ejected'].includes(e.kind));
  b.ops=""",
            ),
            (
                "    b.risk={",
                """    b.attention=seen.filter(e=>['witness','aim','A2-ruby-used','injury','rod-attack','damage-to-Vecna',
      'dread-counterspell','death-save','rotten-fate','afterthought','vecna-move'].includes(e.kind));
    b.risk={""",
            ),
        ],
    )
    if counter:
        # The older controller stops at four witnessed hits and never
        # chooses a nonlethal finish. Reuse its unchanged spell support.
        files[PLAY] = opened(counter)[PLAY]
        install(
            files,
            NPC,
            [
                (
                    "const knock=before>0 && amount>=before && name==='Rod of Seven Parts' && range(id)<=5;",
                    "const knock=false;",
                )
            ],
        )
        if slot == "Bard":
            install(files, PLAY, [("run(s,'Bard','address-crowd');", "run(s,'Rogue','address-crowd');")])
        if slot == "Paladin":
            install(files, PLAY, [("strikes:id==='Paladin'?strikes:1", "strikes:1")])
    return seal(root, files)
