"""Durable case ownership for the current two-host vector run."""
from pathlib import Path
import json
import os
from .store import digest,parse_name

SLOTS=(("Fighter",(("Warlord",(19,20)),("Fighter",(20,)))),("Rogue",(("Paladin",(19,20)),)),
       ("Ranger",(("Wizard",(20,)),("Druid",(20,)),("Artificer",(20,)))),
       ("Bard",(("Blood Hunter",(19,20)),("Pugilist",(19,20)),("Illrigger",(19,20)),("Psion",(19,20)),
                ("Gunslinger",(19,20)),("Sorcerer",(20,)))))

def policy():
    payload={"schema":1,"edition":digest(("strength-damage/v1","v2.41.4",{"resources":[],"scenes":[]})),
             "PC":[{"slot":i,"paid_parent":k+" [已付款本职]",
                    "class_levels":{c:list(l) for c,l in eligible}} for i,(k,eligible) in enumerate(SLOTS)],
             "FLOW":"Every other qualified, unsigned class/subclass/holdout level.",
             "named_builds":"NERO-PC handles independent build jobs; original Fighter2 witness requires exact inputs."}
    return {**payload,"sha256":digest(payload)}

def original_slot(name,cls,level):
    for i,(parent,groups) in enumerate(SLOTS):
        if name==parent+" [已付款本职]" or any(cls==cl and level in lv for cl,lv in groups):return i
    return None

def registered_slot(name,cls,level,shelf="same"):
    from .allocations import active,key
    grants=active()
    if grants and (current:=grants.get(key(name,shelf,level))):return current['pc_slot'] if current['receiver']=='NERO-PC' else None
    return original_slot(name,cls,level)

def slot_for(name,cls,level,shelf="same"):
    from .allocations import STAGE,grant
    from .resumed import state,new_grant
    if state(STAGE)[0]:
        g=grant(name,shelf,level)
        return g['pc_slot'] if g and new_grant(STAGE,g) and g['receiver']=='NERO-PC' else None
    from .pause_takeover import current
    if current(name,shelf,level):return None
    return registered_slot(name,cls,level,shelf)

def install(directory):
    p=Path(directory)/"damage-hosts.json";p.parent.mkdir(parents=True,exist_ok=True)
    spec=policy()
    if p.exists() and json.loads(p.read_text("utf8"))!=spec:raise ValueError("another numeric allocation has already been fixed")
    tmp=p.with_suffix(".new");tmp.write_text(json.dumps(spec,ensure_ascii=False,indent=2)+"\n","utf8");os.replace(tmp,p)
    return spec["sha256"]

def owner_ok(directory,who,cls,lv,request,shelf="same",*,fresh=False):
    if os.name=='nt':
        from .store import ROOT
        cfg=ROOT/'tmp/strength-vectors/execution-policy.json'
        if cfg.is_file() and not json.loads(cfg.read_bytes()).get('new_local_cpu_workers'):return False
    from .pause_takeover import current
    if current(who,shelf,lv):return os.name=='posix'
    if request.get("resources") or request.get("scenes"):return True
    p=Path(directory)/"damage-hosts.json"
    if not p.is_file():return True
    spec=json.loads(p.read_text("utf8"))
    if spec!=policy():raise ValueError("unverified host partition")
    from .allocations import active,reserved
    if fresh:
        active(fresh=True)
        if reserved(who,shelf,lv):return False
    slot=slot_for(who,cls,lv,shelf)
    return (slot is not None) if os.name=="nt" else (slot is None)
