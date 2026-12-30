"""Small changes to final priority only in ten existing, content-checked scenes."""

import importlib
from pathlib import Path

from strength.storage import ROOT

from .chain_catalog import require
from .continuity_edition import install, opened, seal

HERE = Path(__file__).parent
CONFIG = {
    "1A": ("ambush", "adventure/ambush_turns"),
    "1C": ("museum_watch", "museum_watch"),
    "1D": ("raid_retreat", "raid_retreat"),
    "1E": ("mountain_return", "adventure/mountain_turns"),
    "2A": ("giants", "adventure/giants_turns"),
    "2B": ("machines", "machines_charm"),
    "2E": ("doomvault_approach", "doomvault_approach"),
    "3A": ("steading", "adventure/steading_turns"),
    "3B": ("plague_cavern", "adventure/plague_cavern"),
    "4E19": ("reseal", "adventure/reseal_encounter"),
}
PINS = {
    "ambush": "31cdfd322969f5991190117486c4bfdb18f3488d4c0fe104e8778a48ab52ef71",
    "museum_watch": "1cdfdc0502ddfce3151cc73e189cbe432e034344941a5442f39d6e2e6b4b6999",
    "raid_retreat": "61504329f91d6ab468a7b924ab14b796a25ec07088f953bddfdef187dfb3b325",
    "mountain_return": "a57541f6a8f69f1f070b725126c25a16cff96b30a99662687e7fcfc9efba6773",
    "giants": "4c93b70fc9a380392e7d8e4c642f033d7318b123ffa71d81cf50f3170271731e",
    "machines": "5c89743df99fed07b9e9a29ab6ad35b695fc002c4e214acb7568ecbc5f1e15f0",
    "doomvault_approach": "d9885052b30ebbe383c7df5c8566c62f2982a035ee53e357e7d0acb476dc665c",
    "steading": "a3f8f76d644ff4ec18fd0e0de06ecdadd2c5a03876d3abd8416321458daefec3",
    "plague_cavern": "d703c1f873e21f6d4d6e6fff32982e38b187e7b1c506588cb61336d3bb3b289d",
    "reseal": "be1007fb13c6eb1af1f6853822539cd916da8ab526cc08bdb4318ecf640456fb",
}


def edits(site):
    if site == "1A":
        return [
            (
                "const i=targets[0];",
                "const i=peer(r.id,round,current+'-strike',targets,j=>ids[j],j=>dist(r.xy,pc[j]));",
            )
        ]
    if site == "1C":
        return [
            (
                "const seen=zone=>openRooms.includes(zone)?ids.find(id=>at(id)===zone&&available(id)&&!pursued(id)):null;",
                "const seen=(zone,g)=>openRooms.includes(zone)?peer(g,clock(),'arrive-'+zone,ids.filter(id=>at(id)===zone&&available(id)&&!pursued(id))):null;",
            ),
            (":seen(to);", ":seen(to,g);"),
        ]
    if site == "1D":
        return [
            (
                "const victim=guard&&targets.includes(guard)?guard:(targets.find(id=>ready(actor(id)))??targets[0]);",
                """const victim=guard&&targets.includes(guard)?guard:peer(e.id,clock(),'threat',targets,x=>x,x=>Number(!ready(actor(x))));""",
            ),
            (
                "ids.find(other=>awake(actor(other))&&reach(at(e.id),at(other)))??target",
                "peer(e.id,clock(),'second',ids.filter(other=>awake(actor(other))&&reach(at(e.id),at(other))))??target",
            ),
        ]
    if site == "1E":
        return [
            (
                "const target=pc.map((x,i)=>({i,d:distance(pcPoint(i),r.point)}))",
                "const candidates=pc.map((x,i)=>({i,d:distance(pcPoint(i),r.point)}))",
            ),
            (
                ".sort((a,b)=>a.d-b.d||a.i-b.i)[0];",
                ";const target=peer(r.id,round,'strike',candidates,t=>ids[t.i],t=>t.d);",
            ),
        ]
    if site == "2A":
        return [
            (
                "return candidates.sort((a,b)=>range(r,a)-range(r,b)||Number(a.pc!==undefined)-Number(b.pc!==undefined)||a.id.localeCompare(b.id))[0];",
                """const ordered=candidates.sort((a,b)=>range(r,a)-range(r,b)||Number(a.pc!==undefined)-Number(b.pc!==undefined)||a.id.localeCompare(b.id));
  const close=ordered.filter(t=>Math.abs(range(r,t)-range(r,ordered[0]))<=1e-8&&
     (t.pc===undefined)===(ordered[0].pc===undefined));
  return peer(r.id,clock(),'target',close,t=>t.id);""",
            )
        ]
    if site == "2B":
        return [
            (
                "const target=actors().find(m=>m.actor.hp>0&&distance(at(m.id))<=stat.reach);",
                "const target=peer(sentry,now,'compelled',actors().filter(m=>m.actor.hp>0&&distance(at(m.id))<=stat.reach),m=>m.id,m=>distance(at(m.id)));",
            )
        ]
    if site == "2E":
        return [
            ("closest[(r.order+Math.floor(clock()/6))%closest.length]", "peer(id,clock(),'attack',closest)"),
            (
                "    return edges.filter(e=>e.from===from&&place(e.to).area===area(id)",
                """    const seek=peer(id,clock(),'approach',targets,i=>i,i=>dist(id,i));
    return edges.filter(e=>e.from===from&&place(e.to).area===area(id)""",
            ),
            (
                "coords(targets[0]))-pointDist(place(b.to).xyz,coords(targets[0]))",
                "coords(seek))-pointDist(place(b.to).xyz,coords(seek))",
            ),
        ]
    if site == "3A":
        return [
            (
                "const seen=pcs.filter(p=>able(p.actor)&&visible(r,p)).sort((a,b)=>gap(r,a)-gap(r,b)||a.id.localeCompare(b.id));",
                """const seen=pcs.filter(p=>able(p.actor)&&visible(r,p)).sort((a,b)=>gap(r,a)-gap(r,b)||a.id.localeCompare(b.id));
  const chosen=peer(r.id,clock(),'guard',seen,p=>p.id,p=>gap(r,p));
  if(chosen&&chosen!==seen[0])seen.unshift(...seen.splice(seen.indexOf(chosen),1));""",
            )
        ]
    if site == "3B":
        return [
            (
                "const target=targets[0],b=position(target).point",
                "const target=peer(g,clock(),'cove',targets,i=>i,i=>dist(position(i).point,a)),b=position(target).point",
            )
        ]
    if site == "4E19":
        return [
            (
                "const target=participants().filter(able).sort((a,b)=>distance(a)-distance(b))[0];",
                "const target=peer('Kas',clock(),'glare',participants().filter(able),id=>id,distance);",
            )
        ]
    raise ValueError(site)


def episode(work, site):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external workspace")
    name, stem = CONFIG[site]
    parent = importlib.import_module("." + name + "_edition", __package__).build(work / name)
    require(parent.name == PINS[name], "different " + site + " program")
    files = opened(parent)
    if site == "3B":
        # Both sides pay to stand before attempting another group leg.
        # The old example attempts to crawl an entire segment in one turn.
        install(
            files,
            "adventure/plague_cavern_policy.mjs",
            [
                (
                    "  const a=ids.map(id=>h.start(id,{adapterId:'plague:walk'",
                    """  const fallen=ids.filter(id=>h.publicView(id).prone);
  if(fallen.length){
    const acts=fallen.map(id=>h.start(id,{adapterId:'plague:stand'}));
    h.session.advanceTo(Math.max(...acts.map(e=>e.due)));
    for(const id of fallen){
      need(!h.publicView(id).prone,'stand failed before travel');
      h.settle(id);
    }
  }
  const a=ids.map(id=>h.start(id,{adapterId:'plague:walk'""",
                )
            ],
        )
        parent = seal(parent.parent, files)
    sub = "adventure/" if "/" in stem else ""
    for script in ("target_draw.mjs", "outpost_gate.mjs", "field_picker.mjs"):
        path = sub + script
        source = (HERE / script).read_bytes()
        require(path not in files or files[path] == source, "module already exists")
        files[path] = source
    key = stem + ".mjs"
    install(files, key, edits(site))
    files[key] = b"import {peer} from './field_picker.mjs';\n" + files[key]
    return parent, seal(parent.parent, files)
