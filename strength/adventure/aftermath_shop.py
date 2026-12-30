"""Five-round workshop objective. Further turns only resolve the original PCs."""

import json

from .aftermath_edition import ROOT, add, constants, files, ordinary, seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import sha
from .validation import digest, encode


def apply(body, parent, mode, policy, control):
    require(
        mode == "straight"
        and policy
        in ("leave", "care", "mundane", "restore", "carry", "rescue", "mass"),
        "unknown room policy",
    )
    constants(body, policy, mode, "")
    add(body, "aftermath_shop.mjs", "")
    name = "workshop.json"
    cfg = json.loads(body[name])
    src = parent.parent / cfg["native"]
    native = files(src)
    crew = ["wizard", "cleric", "warlock", "rogue"]
    packet = json.loads(native["packet.json"])
    require(
        all(packet["selections"][k]["profile"]["stat"][0] == -1 for k in cfg["picks"]),
        "unsupported original load",
    )
    stats = ROOT / "docs/work-notes/base-class-trial/cards.py"
    require(
        sha(stats.read_bytes())
        == "421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f",
        "recheck actual Strength",
    )
    cfg["strength"] = dict.fromkeys(crew, 8)
    if control:
        key, _, _ = ordinary(native, 17)
        cfg["native"] = seal(parent.parent, native).name
        base = parent.parent / json.loads(body["exit.json"])["parent"]
        inherited = files(base)
        for filename in (
            "runtime/standard/tier-adventure-days/trial/actors.mjs",
            "runtime/standard/tier-adventure-days/trial/healing.mjs",
        ):
            require(
                native[filename] == (src / filename).read_bytes(),
                "changed actor runtime",
            )
        binder = inherited["own-turn-binding.mjs"]
        require(binder.count(src.name.encode()) >= 2, "missing exact actor binding")
        body["own-turn-binding.mjs"] = binder.replace(
            src.name.encode(), cfg["native"].encode()
        ).replace(
            b'"./turn_authority.mjs"',
            ('"../' + base.name + '/turn_authority.mjs"').encode(),
        )
        cfg["picks"][1] = key
        cfg["strength"]["cleric"] = 12
        cfg["rules"]["Ref-weapons"] = {
            "row": [],
            "ref": "project:ordinary-without-class-proficiencies",
        }
    file = "5etools-src/data/spells/spells-xphb.json"
    source = (ROOT / file).read_bytes()
    for i, spell in [(179, "Heal"), (180, "Healing Word"), (225, "Mass Heal")]:
        rule = json.loads(source)["spell"][i]
        require(
            rule["name"] == spell
            and rule["source"] == "XPHB"
            and rule["range"]["distance"]["amount"] == 60,
            "different healing",
        )
        cfg["rules"][spell] = {
            "ref": file + "#/spell/" + str(i),
            "row": rule,
            "documentSha256": sha(source),
            "sha256": digest(rule),
        }
    body[name] = encode(cfg)
    install(
        body,
        "workshop.mjs",
        [
            (
                "const member=id=>",
                """const {healAmount}=healing;
  const member=id=>""",
            ),
            (
                "const REF='project:4D",
                """const healing=await import(new URL('../'+binding.native+'/runtime/standard/tier-adventure-days/trial/healing.mjs',base));
const REF='project:4D""",
            ),
            (
                "get session(){return session;},get phase()",
                """healAmount,strength:binding.strength,free:(id,channel)=>active===id&&!!session.currentTurn(id)&&turns.actionAllowed(id,{channel,occupancy:0}),
    get session(){return session;},get phase()""",
            ),
        ],
    )
    install(
        body,
        "workshop_exit.mjs",
        [
            (
                "import {openWorkshop,roster}",
                "import {care} from './aftermath_shop.mjs';\nimport {openWorkshop,roster}",
            ),
            (
                "kind:able(id)&&at(id)!==SAFE?'pc-window':'pc-skipped'",
                """kind:able(id)&&(at(id)!==SAFE||c.roster.some(t=>at(t)===SAFE&&!actor(t).hp&&!actor(t).dead))?'pc-window':'pc-skipped'""",
            ),
            ("let round=0,", "let aid=null,atLimit=null;let round=0,"),
            (
                "  function finish(reason){",
                """  function snapshot(){
    const w=world();
    return {at:clock(),disabled:disabledAt!==null&&disabledAt<deadline(),mageFree:mageAble(w),
        rooms:c.roster.map(at),team:c.roster.map(id=>[actor(id).hp,!!actor(id).dead,!!actor(id).stable])};
  }
  function finish(reason){
    if(!atLimit)atLimit=snapshot();""",
            ),
            (
                "if(c.roster.every(id=>at(id)===SAFE&&actor(id).hp>0&&!actor(id).dead))",
                "aid.sync();if(c.roster.every(aid.safe))",
            ),
            (
                "if(++round===5){finish('deadline');return;}",
                """if(++round===5)atLimit=snapshot();
      if(round===10){finish('observation-limit');return;}""",
            ),
            (
                "const movement=id=>speedZero.has(id)?0:Math.max(0,actor(id).p.speed);",
                "const movement=id=>speedZero.has(id)?0:aid.pace(id,Math.max(0,actor(id).p.speed));",
            ),
            ("e.feet<=left&&movement(id)>0", "left>=5&&movement(id)>0"),
            (
                "  function install({baseAdapter,openMain}){",
                """  function install({baseAdapter,openMain}){
    aid=care(c,{free:c.free,prone,logAt,stop:SAFE,healAmount:c.healAmount,strength:c.strength},{baseAdapter,openMain});""",
            ),
            (
                "const id=ctx.actorId,edge=exitEdge(id);left-=edge.feet;",
                "const id=ctx.actorId,edge=exitEdge(id);",
            ),
            (
                "      if(able(id))leg={id,edge};",
                """      if(able(id)){
        const q=aid.step(id,edge.feet,left);
        left-=q.spent;
        if(q.reached)leg={id,edge,target:q.target};
      }""",
            ),
            ("adapters:[retreat,dash", "adapters:[...aid.adapters,retreat,dash"),
            (
                "const {id,edge}=leg;return {ok:true,effects:[transfer(id,edge.from,edge.to,edge)]};",
                """const {id,edge,target}=leg;
      const ids=target?[id,target]:[id];
      need(ids.every(k=>at(k)===edge.from),'separated before crossing');
      return {ok:true,effects:ids.map(k=>transfer(k,edge.from,edge.to,edge))};""",
            ),
            (
                "      left=movement(id);disengaged=false;",
                "      aid.begin(id);left=movement(id);disengaged=false;",
            ),
            (
                "  function afterAction(){",
                """  function afterAction(event){
    if(event.adapterId==='aid-lift')left=Math.min(left,movement(c.active));""",
            ),
            (
                "    sync();\n  }\n  function result(){",
                "    aid.sync();sync();\n  }\n  function result(){",
            ),
            (
                "return {world:w,phase:c.pending?",
                "return {activeLoad:aid.subject(c.active),objective:atLimit,world:w,phase:c.pending?",
            ),
            (
                "all:close?.reason==='withdrawn'",
                "all:!!atLimit&&atLimit.rooms.every(x=>x===SAFE)",
            ),
            (
                "if(before.hp===0&&able(id)&&at(id)!==SAFE){prone.add(id);return next();}",
                """aid.sync();if(before.hp===0&&able(id)&&at(id)!==SAFE){prone.add(id);return next();}""",
            ),
        ],
    )


def plans(pilot):
    group = [
        ("leave", False),
        ("care", False),
        ("restore", False),
        ("mundane", False),
        ("care", True),
        ("carry", False),
        ("carry", True),
        ("rescue", False),
        ("rescue", True),
        ("mass", False),
        ("mass", True),
    ]
    for start in ([1] if pilot else [22146101, 22679201]):
        for i in range(4 if pilot else 32):
            for layout in ("near", "apart"):
                for name, control in group:
                    yield {
                        "day": "4D",
                        "mode": "straight",
                        "seed": start + i,
                        "plan": name,
                        "control": control,
                        "layout": layout,
                    }
