"""Hold the 2E contact fixed while changing one decision or one class feature."""

import sys
from pathlib import Path

from . import rejoin, roving, sentinel_channel, sentinel_survivors, sentinel_watchers
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "f801006afedaa2983265ef510b099cd4690cadfac055921dad000c4f1ef09f5f"
HANDOFF = "f9a3b7c127cff3ee671416691ef349643da6f0e65776a56b4673d3566a8bd7f4"
SEATS = {
    "plain": None,
    "evoker": ("wizard", 140, "Potent Cantrip", "Evoker"),
    "diviner": ("wizard", 134, "Portent", "Diviner"),
    "fiend": ("warlock", 87, "Dark One's Own Luck", "Fiend"),
}
POLICIES = ("spare", "risk", "edge")


def sources():
    case = {}
    for k, bind in SEATS.items():
        if not bind:
            continue
        cls, i, ability, sub = bind
        row = read(f"class/class-{cls}.json", f"/subclassFeature/{i}")
        require(
            row["name"] == ability
            and row["source"] == "XPHB"
            and row["level"] <= 9
            and row["subclassShortName"] == sub
            and row["className"] == cls.title(),
            "wrong intervention",
        )
        case[k] = row
    case.update(
        var=read("bestiary/bestiary-tftyp.json", "/monster/113"),
        warrior=read("bestiary/bestiary-tftyp.json", "/monster/13"),
        wight=read("bestiary/bestiary-mm.json", "/monster/421"),
        tactics=read(
            roving.BOOK, roving.ZONE + "/7/entries/6/entries/3/entries/2/entries/3"
        ),
        relay=read(roving.BOOK, roving.ZONE + "/5/entries/6/entries/4"),
        location=read(roving.BOOK, roving.ZONE + "/9/entries/5/entries/2"),
        spells=[
            read("spells/spells-xphb.json", "/spell/" + str(i))
            for i in (79, 140, 143, 295)
        ],
    )
    require(
        case["wight"]["name"] == "Wight"
        and case["wight"]["int"] == 10
        and case["wight"]["hp"]["average"] == 45
        and case["warrior"]["name"] == "Dread Warrior"
        and case["var"]["name"] == "Tarul Var"
        and case["var"]["int"] == 19,
        "wrong monsters",
    )
    return case


def get(root, code, mod):
    folder = root / "vault" / code
    if not folder.exists():
        folder = mod.build(root)
    require(folder.name == code, "stale parent")
    return opened(folder)


def merge(root):
    f = get(root, HANDOFF, sentinel_survivors)
    w = get(root, PARENT, sentinel_watchers)
    world = "doomvault.mjs"
    code = "doomvault_approach_policy.mjs"
    old = f[world].decode()
    f[world] = w[world]
    change(
        f,
        world,
        [
            (
                "for(const id of ['shortbow','quiver','arrows'])",
                "for(const id of ['shortbow','quiver','arrows','shortsword'])",
            ),
            (
                "    unmoved:id=>",
                old[old.index("    sheath:id=>") : old.index("    unmoved:id=>")]
                + "    unmoved:id=>",
            ),
            (
                "pcIds.every(i=>able(i)||guarded(i));",
                "pcIds.every(i=>able(i)||guarded(i)||body(i).dead&&examined.get(id)?.get(i)==='dead');",
            ),
        ],
    )
    origin = w[code].decode()
    donor = f[code].decode()
    left = "      if(id==='rogue'&&v.visible.drawSword){"
    right = "      if(a.some(is('fire-shortbow'))"
    require(left in donor and origin.count(right) == 1, "incompatible combat policy")
    origin = origin.replace(
        right, donor[donor.index(left) : donor.index(right)] + right
    )
    mark = "export function returnToOutpost("
    f[code] = (origin[: origin.index(mark)] + donor[donor.index(mark) :]).encode()
    return f


def build(root):
    f = merge(root)
    f["court-options.json"] = encode(sources())
    module = "doomvault_approach.mjs"
    source = f[module].decode()
    begin = source.index("  function spellProposal(id){")
    end = source.index("  function offerCounter(o)", begin)
    f[module] = (
        source[:begin]
        + (HERE / "friendly_aim.js.inc").read_text()
        + "\n"
        + source[end:]
    ).encode()
    change(
        f,
        module,
        [
            (
                "const face=lane('west-counter',host,responding.ordinal).die(20);",
                """const replace=opt.feature==='diviner'&&!spentGift&&able('wizard')&&visible('wizard',host);
        // Previously recorded low roll, chosen before rolling this save.
        if(replace){
          spentGift=true;
          note('option-portent',{host,token,hero,actor:'wizard',face:8,visible:true,beforeSave:true});
        }
        const face=replace?8:lane('west-counter',host,responding.ordinal).die(20);""",
            ),
            (
                "const passed=!auto&&(adv&&!dis?Math.max(...faces):Math.min(...faces))+modifier>=17;",
                """const first=auto?null:(adv&&!dis?Math.max(...faces):Math.min(...faces))+modifier;
          // One use left. See the total, never the hidden DC or damage roll.
          const gamble=opt.feature==='fiend'&&!spentGift&&g==='warlock'&&!auto&&able(g)&&first<=15;
          const extra=gamble?lane('west-luck',host,ordinal).die(10):0;
          if(gamble){
            spentGift=true;
            note('option-luck',{actor:g,token,host,first,extra,remaining:0});
          }
          const passed=!auto&&first+extra>=17;""",
            ),
            (
                "g,faces,modifier,auto,adv,dis,evade,passed,amount",
                "g,faces,modifier,auto,adv,dis,evade,passed,amount,extra",
            ),
            (
                "            if(q.hit){\n              const raw=dice.sum",
                """            if(!q.hit&&varAt!==null&&opt.feature==='evoker'&&id==='wizard'&&name==='Fire Bolt'){
              const raw=lane('west-potent',id,target).sum(2,10);
              const half=Math.floor(raw/2);
              hits.push(hit(target,half,'fire',name,{by:id,critical:false,beam:i+1,half:true}));
              note('option-potent',{actor:id,target,raw,half,attack:q});
            }
            if(q.hit){
              const raw=dice.sum""",
            ),
            (
                "const old=reserve.slice(),level=w.book();",
                """const old=reserve.slice(),level=w.book();
    note('option-aim',{host,token,decision:aimFor(host),point,name,rank});""",
            ),
            (
                "area(g)===area(host)&&meter(g,point)<=20",
                "area(g)===area(host)&&fireFeet(g,point)<=20",
            ),
            (
                "position:coords(g)});\n          if(amount)hits.push",
                "position:firePosition(g,point)});\n          if(amount)hits.push",
            ),
        ],
    )
    change(
        f,
        module,
        [
            ("meter(g,at(target))<=20", "fireFeet(g,point??at(target))<=20", 2),
            (
                "note('proxy-declare',{host,token,ordinal,name,rank,target,point,level,old,cluster,near,from:coords(host),to:coords(target),feet:dist(host,target)});",
                """const to=point?place(point).xyz:coords(target);
    note('proxy-declare',{host,token,ordinal,name,rank,target,point,level,old,cluster,near,from:coords(host),to,
      feet:point?meter(host,point):dist(host,target)});""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    text = sentinel_survivors.driver()
    original = sentinel_watchers.driver()
    normal = original[
        original.index(" if(!stop){\n   if(!gateWork") : original.index(
            " // If recovery"
        )
    ]
    text = text.replace(
        "if(stop==='requested'){\n   stop=survivor",
        """if(stop==='requested' && p.view('rogue').visible.held.includes(key)&&
    ['wizard','warlock'].every(name=>p.view('rogue').visible.assessed.some(([i,state])=>i===name&&state==='dead'))&&
    !p.view('rogue').visible.assessed.some(([i,state])=>i==='cleric'&&state==='dead')){
   stop=survivor""",
    )
    text = text.replace(
        " // If recovery", " else " + normal.lstrip() + " // If recovery"
    )
    text = text.replace(
        "function gateWork(p,name,kind,record,W){",
        "function gateWork(p,name,kind,record,W='wizard'){",
    )
    text = text.replace(
        "proposal:{close:q.close",
        "proposal:{feature:q.feature,rule:q.rule,close:q.close",
    )
    text = text.replace(
        " return {q,left,approachMoves,",
        """ const changes=r.history.filter(e=>e.kind.startsWith('option-'));
 const patients=r.history.filter(e=>['lost-stability','new-recovery'].includes(e.kind));
 return {q,patients,changes,left,approachMoves,""",
    )
    require(
        "changes,left,approachMoves" in text
        and "stop==='requested' &&" in text
        and "if(!gateWork(p,'g31',q.kind,phases))" in text,
        "unmatched route",
    )
    return text


def cases(inputs):
    for q in sentinel_channel.cases(inputs):
        if q["proxy"] != "guard":
            continue
        for rule in POLICIES:
            for feature in SEATS:
                yield q | {
                    "feature": feature,
                    "rule": rule,
                    "close": False,
                    "higher": True,
                    "proxy": "expend" if rule == "risk" else "guard",
                }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    p = build(path)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        path, int(sys.argv[2]), p, driver(), "trade", list(cases(rejoin.frozen()))
    )
