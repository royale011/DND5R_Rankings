"""A nine-entry source 316 shelf. The full author compendium remains a separately priced source."""
from functools import cache
from library import HERE,load

BOOK="KibblesWarlordPlayerPack"
SHARES=(("",.75),("Helping Hand",.125),("Tactical Combatant",.09375),("Synchronized Combatant",.03125))
MENTAL={"Commander":"wis","Packleader":"wis","Tactician":"int"}

def investments(book,level):
    return SHARES if book==BOOK and level>=4 else (("",1.),)

def ability(presence):
    short=presence.removesuffix("'s Presence").removesuffix("’s Presence")
    return MENTAL.get(short,"cha")

def weapon_setups(presence,level):
    short=presence.removesuffix("'s Presence").removesuffix("’s Presence")
    if level>=3 and short in ("Chieftain","Commander","Paragon"):
        return (("shield",.5),("ranged",.5))
    return (("ranged",1.),)

@cache
def score_array(presence,level,feat=""):
    from physiology import ATTR,SHEETS,features
    if feat not in dict(SHARES) or feat and level<4:raise ValueError(("illegal general feat",level,feat))
    mental=ability(presence)
    idx=ATTR.index(mental)
    scores=list(SHEETS["Warlord"][0])
    # Same 27-point array and two background boosts. The intended Presence
    # changes which mental attribute receives the points at character creation.
    scores[idx],scores[5]=scores[5],scores[idx]
    order=tuple(dict.fromkeys(("dex",mental,"con","wis")))
    for gate in sorted({l for l,n in features("Warlord") if n in ("Ability Score Improvement","Epic Boon") and l<=level}):
        if gate==4 and feat:
            stat=mental if feat=="Helping Hand" else "dex"
            i=ATTR.index(stat);scores[i]=min(20,scores[i]+1);continue
        for _ in range(2):
            i=next((ATTR.index(stat) for stat in order if scores[ATTR.index(stat)]<20),None)
            if i is not None:scores[i]+=1
    return tuple(scores)

@cache
def contents():
    return load(HERE/"warlord-pack-assets.json")

@cache
def assets(kind):
    from casting_book import base_subject
    doc=load(base_subject("Warlord").path)
    manifest=contents()
    if kind=="feat":
        names={r["name"] for r in manifest["feats"]}
        use={r["name"]:r for r in doc["feat"] if r.get("source")=="KT-CLL" and r["name"] in names}
        if set(use)!=names:raise ValueError("unmatched Warlord feat")
        return {n:{**r,"source":BOOK,"printedSource":"KT-CLL","ddbSource":316} for n,r in use.items()}
    if kind=="spell":
        earth=next(r for r in doc["spell"] if r["name"]=="Manipulate Earth" and r["source"]=="KT-CLL")
        # DDB lists Illusion where the author's v1.5 PDF lists Necromancy.
        frighten={"name":"Frighten","source":BOOK,"school":"I","level":1,
          "time":[{"number":1,"unit":"action"}],"range":{"type":"point","distance":{"type":"feet","amount":60}},
          "components":{"v":True,"s":True},"duration":[{"type":"timed","duration":{"type":"minute","amount":1},"concentration":True}],
          "savingThrow":["wisdom"],"conditionInflict":["frightened"],"entries":[],
          "classes":{"fromClassList":[{"name":n,"source":"PHB"} for n in ("Warlock","Wizard")]}}
        return {"Manipulate Earth":{**earth,"source":BOOK,"printedSource":"KT-CLL"},"Frighten":frighten}
    if kind=="item":
        return {r["name"]:{"name":r["name"],"source":BOOK,"rarity":r["rarity"],"type":"RD",
                 "reqAttune":"by a Warlord","ddbId":r["id"],"publicOnly":True}
                for r in manifest["items"]}
    return {}
