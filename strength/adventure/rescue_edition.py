"""A sealed opt-in F2 extension. Rebuild the old checks without changing their inputs."""

import json
from itertools import product

from . import frontier_follow as earlier
from . import grid_policy as grid
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT
from .validation import digest, encode

SCRIPTS = ("rescue_choice.mjs", "rescue_camp.mjs", "rescue_engine.mjs")


def sources():
    manifest = json.loads((HERE / "rescue_sources.json").read_bytes())
    for prefix, refs in manifest["spells"].items():
        db = json.loads(
            (ROOT / f"5etools-{prefix}/data/spells/spells-xphb.json").read_bytes()
        )["spell"]
        require(all(digest(db[int(k)]) == v for k, v in refs.items()), "changed spell")
    section = json.loads(
        (ROOT / "5etools-src/data/adventure/adventure-icc.json").read_bytes()
    )["adventureData"][0]["data"][4]["entries"][4]["entries"][2]["entries"]
    require(
        [digest(section[i]) for i in (1, 2, 4)] == manifest["icc"], "changed encounter"
    )
    db = json.loads(
        (ROOT / "5etools-src/data/bestiary/bestiary-xmm.json").read_bytes()
    )["monster"]
    lich = next(x for x in db if x["name"] == "Lich")
    require(
        digest(lich) == manifest["lich"]
        and "Power Word Kill" in str(lich["spellcasting"][0]["daily"]["1e"]),
        "wrong enemy",
    )
    return manifest


def bind(base):
    sources()
    files = earlier.native.files(base)
    for n in SCRIPTS:
        earlier.native.add(files, n)

    def inject(name, additions, header=""):
        target = "adventure/" + name + ".mjs"
        if header:
            files[target] = (header + "\n").encode() + files[target]
        install(files, target, additions)

    inject(
        "icecrown_finish",
        [
            (
                "openFrostwing({seed=1,rounds=8,",
                "openFrostwing({request,seed=1,rounds=8,",
            ),
            ("openIcecrown({seed,rounds,", "openIcecrown({request,seed,rounds,"),
        ],
    )
    inject(
        "icecrown",
        [
            (
                "openIcecrown({seed=1,continuation=null,...f2}={}){",
                """openIcecrown({request,seed=1,continuation=null,...f2}={}){
  const start=camp(request);""",
            ),
            (
                "f2:{...f2,continuation},scene:{zones:",
                "f2:{...f2,continuation,arrangement:{options:request,history:start.state}},scene:{adapters:[start.adapter],zones:",
            ),
            (
                "continuation?.bind(h,stock);",
                "continuation?.bind(h,stock);start.prepare(h);",
            ),
            ("  return h;", "  return {...h,camp:start.state};"),
        ],
        "import {camp} from './rescue_camp.mjs';",
    )
    # Do not let one extra reaction or spell relocate another action's dice.
    inject(
        "aftermath_crown",
        [
            (
                "day.rd[a.sccIndex].die(20)",
                "scoped(day,day.rd[a.sccIndex],'medicine',id,target).die(20)",
            )
        ],
        "import {scoped} from './draw_scopes.mjs';",
    )
    runtime = "runtime/standard/tier-adventure-days/trial/"
    install(
        files,
        runtime + "barbs.mjs",
        [
            (
                "const bonus=target.m.save[stat],d=day.r;",
                "const bonus=target.m.save[stat],d=options.rescueRoll??day.r;",
            )
        ],
    )
    install(
        files,
        runtime + "actors.mjs",
        [
            (
                "    if(amount-taken>=this.hp+this.p.hp)this.dead=true;",
                """    const ward=this.special?.f2Ward;
    if(ward&&ward.used===null&&this.hp>0&&amount-taken>=this.hp){
      ward.used={hp:this.hp,loss:amount-taken};this.hp=1;return;
    }
    if(amount-taken>=this.hp+this.p.hp)this.dead=true;""",
            )
        ],
    )
    binding = "adventure/icecrown-binding.json"
    data = json.loads(files[binding])
    data["monsterComponents"]["Power Word Kill"] = json.loads(
        (ROOT / "5etools-src/data/spells/spells-xphb.json").read_bytes()
    )["spell"][267]["components"]
    files[binding] = encode(data)
    inject(
        "icecrown_npcs",
        [
            (
                "continuation?.install({day,space,monsters,",
                "continuation?.install({arrangement:f2.arrangement,initiative:()=>order.map(x=>x.id),chronicle:()=>journal,day,space,monsters,",
            ),
            (
                "if(extra?.resting(id))return null;",
                "if(extra?.resting(id)||id==='Wizard'&&f2.arrangement.history.stress?.lost&&(spell==='Wish'||route==='wish'))return null;",
            ),
            (
                "let saved=pcs?barbsTest(target,day.r,dc,target.p.save[2]):simpleEnemySave(day,target,dc,2,-1,false,{urgent:true,",
                """const saveRoll=scoped(day,day.r,'save',id,'interrupt',caster);
      let saved=pcs?barbsTest(target,saveRoll,dc,target.p.save[2]):simpleEnemySave(day,target,dc,2,-1,false,{rescueRoll:saveRoll,urgent:true,""",
            ),
            (
                "rolled=n?(max?n*s:day.rd[a.sccIndex].sum(n,s)):0",
                "rolled=n?(max?n*s:scoped(day,day.rd[a.sccIndex],'touch',id,spell,D).sum(n,s)):0",
            ),
            (
                "day.rd[a.sccIndex].sum(n,4)+a.p.prime",
                "scoped(day,day.rd[a.sccIndex],'word',id,target).sum(n,4)+a.p.prime",
            ),
            (
                "a.hp=Math.max(0,a.hp-amount+tmp);log('dragon-damage'",
                "a.hp=Math.max(0,a.hp-amount+tmp);if(amount>tmp)extra.attacked();log('dragon-damage'",
            ),
        ],
    )
    inject(
        "icecrown_finish_policy",
        [
            (
                "const wish=backup(",
                "const rescue=watch(api,D,L,ids);const wish=backup(",
            ),
            (
                "return {observed:wish.observed,resting:",
                "return {attacked:rescue.attacked,observed:rescue.message,resting:",
            ),
            ("!wish.keepNinth()", "!rescue.hold()"),
            (
                "if(wish.tryCast(id,ctx))return;",
                """if(rescue.decision(id,ctx)){
            if(!wish.tryCast(id,ctx))throw Error('rescue not executed');return;
        }""",
            ),
            ("if(chain(e))return;", "if(chain(e)||rescue.order(e))return;"),
            (
                "a.hit(raw,scoped(day,day.r,",
                """const ward=a.special.f2Ward,available=ward&&ward.used===null;
       if(available&&api.chronicle().at(-1).at>=ward.expires)throw Error('unverified protection duration');
       raw=rescue.resist(id,type,raw);
       a.hit(raw,scoped(day,day.r,""",
            ),
            (
                "log('pc-hit',{id,by,action,type,raw,critical,from,hp:a.hp,dead:a.dead});",
                """if(available&&ward.used)log('ward-spent',{id,...ward.used,left:a.hp});
    log('pc-hit',{id,by,action,type,raw,critical,from,hp:a.hp,dead:a.dead});""",
            ),
            (
                "roll(id).sum(10+3*(r-6),6)",
                "scoped(day,roll(id),'action',id,target,'Disintegrate').sum(10+3*(r-6),6)",
            ),
            (
                "const darts=Array.from({length:r+2},()=>roll(id).die(4)+1);",
                """const dice=scoped(day,roll(id),'action',id,target,'Magic Missile');
         const darts=Array.from({length:r+2},()=>dice.die(4)+1);""",
            ),
            (
                "const raw=day.r.sum(9,6);",
                "const raw=scoped(day,day.r,'action',id,'Disrupt Life').sum(9,6);",
            ),
        ],
        "import {watch} from './rescue_engine.mjs';",
    )
    return earlier.native.seal(base.parent, files)


def build(root):
    versions = {}
    for mode, control in product(grid.MODES, (False, True)):
        parent = earlier.crown.build(root, mode, control, "both", "regular")
        executable = earlier.bind(parent, "restore")
        versions[mode, control] = bind(executable)
    return versions
