"""Recover printed movement and attack reach for the opponents actually selected."""
import json, re
from library import ROOT,HERE,write

PARTNER_MASKS=("Free League; The Lord of the Rings Roleplaying.json", "*Grim Hollow*2024.json",
              "*Lairs of Etharis.json","*Tales from the Tall Grass.json","*Tales from Yatamon.json",
              "*Humblewood*json","*Book of Ebon Tides.json","*Heliana's Guide To Monster Hunting.json",
              "*Bound by Blood.json","*Dungeons of Drakkenheim.json","*Monsters of Drakkenheim.json")

def text(v):
    if isinstance(v,str):return v
    if isinstance(v,list):return " ".join(map(text,v))
    if isinstance(v,dict):return text(v.get("entries",v.get("items","")))
    return ""

def select(files):
    table={}
    for f in files:
        data=json.loads(f.read_text("utf-8-sig"))
        for m in data.get("monster",[]):
            table[m["source"],m["name"]]=(m,f)
    return table

def mobility(panels):
    want={(m["source"],m.get("printed",m["name"].split("/")[-1]),m["attack"]):m for deck in panels.values() for v in deck for m in (v["local"],v["generic"])}
    files=[ROOT/f"5etools-src/data/bestiary/bestiary-{s.lower()}.json" for s,_,_ in want]
    files=[f for f in set(files) if f.exists()]
    for mask in PARTNER_MASKS:files.extend((ROOT/"5etools-homebrew/collection").glob(mask))
    index=select(sorted(set(files)))
    diagnostics=[];enrich={}
    for (s,n,a),m in sorted(want.items()):
        r,file=index[s,n];origin=r
        if "_copy" in r and not r.get("action"):
            p=r["_copy"];r={**index[p["source"],p["name"]][0],**r}
        acts=r.get("action",[])
        attack=next((a for a in acts if a["name"].casefold()==m["attack"].casefold()),None)
        if not attack:
            raise ValueError(("publication attack missing",s,n,m["attack"],[a["name"] for a in acts]))
        sentence=text(attack["entries"])
        ranges=re.findall(r"(?:\brange|\breach) (\d+)(?:/(\d+))?\s*(?:ft\.|feet|ft\b)",sentence,re.I)
        if not ranges and re.search(r"\{@atk(?:r)? (?:m|mw|ms)[,}]",sentence):
            ranges=[("5","")]
        if not ranges and "your reach" in sentence.lower():ranges=[("5","")]
        if not ranges:raise ValueError(("missing range",s,n,m["attack"],sentence[:220]))
        # Take normal range only. At these short engagement distances, a creature
        # can walk into its normal range, attack in melee or forgo the swing.
        reach=max(int(a) for a,b in ranges)
        movement=r["speed"]
        def speed(mode):
            v=movement.get(mode,0) if isinstance(movement,dict) else movement if mode=="walk" else 0
            return v.get("number",0) if isinstance(v,dict) else v
        flight=movement.get("fly") if isinstance(movement,dict) else None
        takes_flight=not isinstance(flight,dict) or str(flight.get("condition","")).lower().strip() in ("","(hover)")
        ground=max(speed("walk"),speed("fly") if takes_flight else 0)
        if not ground:ground=speed("swim") or speed("climb") or speed("burrow") or 0
        # The last clause in this printed attack is contingent upon a fall;
        # none of the paired windows includes a falling Acorn Crab.
        dice=m["dice"][:1] if n=="Acorn Crab" else m["dice"]
        vuln=[z for z in r.get("vulnerable",[]) if isinstance(z,str)]
        details={"windowSpeed":ground,"windowReach":reach,"windowVulnerable":vuln,"dice":dice}
        enrich[s,n,a]=details
        diagnostics.append([s,n,m["attack"],ground,reach,"/".join(vuln),str(dice),str(file.relative_to(ROOT)),origin.get("page","")])
    for deck in panels.values():
        for v in deck:
            for side in ("local","generic"):
                m=v[side];m.update(enrich[m["source"],m.get("printed",m["name"].split("/")[-1]),m["attack"]])
    write("setting-damage-opponents.csv",["出处","生物","本窗口采用的动作","可用每轮移动尺","普通触及或射程尺","伤害易伤","攻击骰式","印本原文文件","页码"],diagnostics)
