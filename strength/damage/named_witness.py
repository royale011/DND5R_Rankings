"""Named, executable EX controls. A permission or a high generic percentage does not create a witness."""
from contextlib import closing
from functools import lru_cache
from math import fsum
from pathlib import Path
import sqlite3
from .store import connection,digest,packed,unpack

TARGETS={17:("Archmage","Erinyes"),18:("Death Tyrant",),19:("Mummy Lord",),20:("Githyanki Dracomancer",)}

def data(output):
    db=connection(Path(output)/"damage-current-witness.sqlite3",write=True)
    db.executescript("""CREATE TABLE IF NOT EXISTS trial(id TEXT PRIMARY KEY,identity TEXT NOT NULL,variant TEXT NOT NULL,level INTEGER NOT NULL,
        lane TEXT NOT NULL,task TEXT NOT NULL,success REAL NOT NULL,conditional INTEGER NOT NULL,source TEXT NOT NULL,detail BLOB NOT NULL) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS trial_subject ON trial(identity,variant,level,lane);""")
    return db

@lru_cache(None)
def meteor(enemy,dc):
    from dpr.resource_matrix.subclasses.deployment_ex import meteor_clear
    p,raw,cap=meteor_clear(enemy,3,casts=2,dc=dc)
    one,_,_=meteor_clear(enemy,3,casts=1,dc=dc)
    return p,raw,cap,one

def actual_meteor_rows(sheet,source):
    rows=[]
    if sheet.lv not in TARGETS:return rows
    for r in sheet.ports.get("ranged_aoe",()):
        if not r.turns or r.reach<300 or r.access.allies:continue
        one=[];copy=[]
        for e in r.turns[0]:
            if e.get("kind")!="save" or e.get("castSpell")!="Meteor Swarm" or e.get("targets",1)<3:continue
            (copy if e.get("simulacrumActor") else one).append(e)
        if len(one)!=1 or len(copy)!=1:continue
        if one[0]["dc"]!=copy[0]["dc"]:continue  # the two actors' different DCs need a distinct joint distribution
        if "simulacrum" not in r.deploy and "sim_" not in r.deploy:continue
        dc=one[0]["dc"]
        prep={v:fsum(w for state,w in choices.items() if r.deploy in state) for v,choices in sheet.scopes.items()}
        for enemy in TARGETS[sheet.lv]:
            p,raw,capped,solo=meteor(enemy,dc)
            rows.append({"task":"same-turn double Meteor Swarm, three live XMM targets","level":sheet.lv,"target":"3 × "+enemy,"dc":dc,
                         "owner_slot":9,"simulacrum_slot":9,"preparation":r.deploy,"range_ft":300,"round":"one actual turn",
                         "conditions":r.ledger,"required_gear_budget":r.access.gear,"required_setup_budget":r.access.special,
                         "physics_route":r.name,"source":source,"success":p,"owner_alone":solo,
                         "fixed_career_weight":sheet.weight,"preparation_share_before_other_costs":prep,
                         "contribution_upper_bound_for_this_task":sheet.weight*prep.get("base",0.)*p,
                         "raw_hp":raw,"effective_hp":capped,"threshold":.5,"conditional":p>=.5,
                         "method":"exact, shared spell damage rolls and independent creature saves, resistance/immunity/legendary resistance included"})
    return rows

def joint_witness(output,identity,variant,card):
    candidates=actual_meteor_rows(card,digest((card.label,card.choices)))
    if not candidates:return []
    with closing(data(output)) as db:
        unique={}
        for r in candidates:
            k=digest((identity,variant,card.lv,r));unique[k]=r
        with db:
            db.executemany("INSERT OR IGNORE INTO trial VALUES(?,?,?,?,?,?,?,?,?,?)",
                   ((k,identity,variant,card.lv,"ranged_aoe",r["task"],r["success"],int(r["conditional"]),r["source"],packed(r)) for k,r in unique.items()))
    return list(unique.values())

def installed(output,identity,variant,lo,hi,lane):
    results={}
    for file in sorted(Path(output).glob("damage-current-witness*.sqlite3")):
        with closing(connection(file)) as db:
            for k,level,v in db.execute("SELECT id,level,detail FROM trial WHERE identity=? AND variant=? AND level BETWEEN ? AND ? AND lane=?",
                                  (identity,variant,lo,hi,lane)):
                data=unpack(v);data.setdefault("level",level)
                key=(data["source"],level,data["task"],data["target"],data.get("dc"),data.get("physics_route"))
                if key in results:
                    if results[key]["success"]!=data["success"]:raise ValueError(("different physical named witness",k))
                    if len(results[key])>len(data):continue
                results[key]=data
    return list(results.values())

def weapon_against_carapace(info):
    name=info["id"].split("：",1)[-1];lv=info["level"]
    if name!="咒唤微元素炮台" or lv!=20:return None
    from collections import defaultdict
    from dpr.resource_matrix.subclasses.deployment_ex import _typed_packet,_convolve,monster
    charge=info["action_economy"]["CME"]
    if not charge["native_available"]:return None
    slots=info["spell_slots"];rank=max(r for r,n in enumerate(slots,1) if n)
    if rank<4:return None
    # A legitimate distinct melee answer to a creature unaffected by the ranged spell rays.
    # Two pre-existing allies pay all three buffs: one casts Foresight and Haste
    # on different prior turns, another concentrates on Holy Weapon. The actor
    # pays their own highest CME slot and retains its single concentration.
    f=info["levels"].get("Fighter",0);actor_actions=1+int(f>=2);caster=info["modifiers"]["cha"];pb=info["proficiency"]
    has_true=any("True Strike" in v for group in ("prepared","always_prepared") for v in info["spells"][group].values())
    if not has_true:return None
    strikes=[flag for _ in range(actor_actions) for flag in (True,False)]+[False,False] # Battle Magic bonus and Haste weapon attack
    if not info["action_economy"]["valor_bonus_weapon_after_action_time_spell"]:strikes.pop()
    hp=monster("Tarrasque")["hp"]["average"];dist={0:1.};expected=0.
    for spell_attack in strikes:
        # True Strike is a melee weapon attack; it does not become a ranged
        # spell attack and is not reflected. Ordinary force/ray candidates are never added here.
        modifier=caster if spell_attack else 7
        bonus=pb+modifier+3;single=sum(1 for i in range(1,21) if i==20 or i>1 and i+bonus>=25)/20
        hit=1-(1-single)**2;crit=1-(19/20)**2
        packet=[("cold",((rank-2,8),(3,6)),0),("necrotic",((4,6),),0),("radiant",((2,8),),0)]
        ordinary=("piercing",((3,8),),modifier+3) # a 24-hour giant-size potion triples only the weapon base die
        if spell_attack:packet[-1]=("radiant",((2,8),(3,6),(3,8)),modifier+3)
        else:packet.append(ordinary)
        yes=_typed_packet("Tarrasque",tuple(packet),False)
        critical=tuple((k,d,v+5 if k=="cold" else v) for k,d,v in packet) # dragon wrath's on-natural-20 discharge
        high=_typed_packet("Tarrasque",critical,True)
        step=defaultdict(float);step[0]=1-hit
        for damage,p in yes.items():step[damage]+=p*(hit-crit)
        for damage,p in high.items():step[damage]+=p*crit
        expected+=fsum(k*v for k,v in step.items());dist=_convolve(dist,step,hp)
    probability=dist.get(hp,0.)
    return {"task":"one real melee turn against the actual XMM Tarrasque","target":"Tarrasque (CR 30; AC 25; 697 HP)","success":probability,
            "raw_hp":expected,"effective_hp":fsum(k*v for k,v in dist.items()),"conditional":probability>=.5,
            "source":info["source_sha256"],"variant":info["variant"],"actual_attacks":len(strikes),"CME_slot":rank,
            "conditions":"Reached actual melee; own precast CME. Huge rapier from paid Potion of Giant Size, actual Ascendant cold Dragon's Wrath rapier and Blood Fury Tattoo, maximum ten charges; external Foresight, Haste and Holy Weapon. Each actor pays its action and concentration. Reflective Carapace excludes Eldritch Blast and Scorching Ray. Physical piercing resisted even from a magic weapon.",
            "threshold":.5,"method":"exact separate per-damage-type convolution at the same hit or critical roll"}
