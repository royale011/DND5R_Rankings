"""Immutable resource, action, state, payment and delivered-outcome layers for numeric consumers."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import os
from .core import *
from .actions import walk
from .rules import BANNERS,SCC
from .states import expand
from .store import FunctionStore


SCHEMA="""
CREATE TABLE source(id INTEGER PRIMARY KEY,locator TEXT,sha256 TEXT);
CREATE TABLE action(id TEXT PRIMARY KEY,resource TEXT,actor_role TEXT,target_role TEXT,activation TEXT,requirement TEXT,nominal_cost TEXT,unit TEXT) WITHOUT ROWID;
CREATE TABLE profile(id INTEGER PRIMARY KEY,sig BLOB UNIQUE,loadout_hash TEXT,derived_hash TEXT,state_hash TEXT);
CREATE TABLE loadout(hash TEXT PRIMARY KEY,choices TEXT,access TEXT,gear TEXT) WITHOUT ROWID;
CREATE TABLE derived(hash TEXT PRIMARY KEY,modifiers TEXT,hp REAL,ac REAL,dc REAL,proficiency REAL,speed REAL,attacks REAL) WITHOUT ROWID;
CREATE TABLE initial_state(hash TEXT PRIMARY KEY,max_spell_slots TEXT,actions TEXT,resources TEXT,conditions TEXT) WITHOUT ROWID;
CREATE TABLE trial(id TEXT PRIMARY KEY,source INTEGER,premise TEXT,parameters TEXT,unit TEXT) WITHOUT ROWID;
CREATE TABLE state(id TEXT PRIMARY KEY,actor TEXT,physical TEXT) WITHOUT ROWID;
CREATE TABLE step(trial TEXT,seq INTEGER,time REAL,turn TEXT,actor TEXT,target TEXT,action TEXT,layer TEXT,before_id TEXT,after_id TEXT,
 PRIMARY KEY(trial,seq)) WITHOUT ROWID;
CREATE TABLE cost(trial TEXT,seq INTEGER,actor TEXT,resource TEXT,amount REAL,unit TEXT,raw TEXT,PRIMARY KEY(trial,seq,resource)) WITHOUT ROWID;
CREATE TABLE result(trial TEXT,seq INTEGER,recipient TEXT,measure TEXT,amount REAL,unit TEXT,raw TEXT,
 PRIMARY KEY(trial,seq,measure)) WITHOUT ROWID;
CREATE TABLE link(trial TEXT,seq INTEGER,relation TEXT,origin TEXT,PRIMARY KEY(trial,seq,relation,origin)) WITHOUT ROWID;
CREATE TABLE registered_pool(resource TEXT,cls TEXT,kind TEXT,track TEXT,PRIMARY KEY(resource,cls,kind)) WITHOUT ROWID;
CREATE TABLE source_revision(id TEXT PRIMARY KEY,source_sha TEXT,outcome TEXT,observed_dependencies TEXT,adjudication TEXT) WITHOUT ROWID;
"""


def token(value):return hashlib.sha256(packed(value).encode()).hexdigest()


def add_trace(db,label,initial,events,*,seed=119,excluded=(),ref=None,premise):
    outcome=walk(initial,events,seed=seed,rules={"excluded":set(excluded)})
    db.execute("INSERT INTO trial VALUES (?,?,?,?,?)",(label,ref,premise,packed({"initial":initial,"events":events,"seed":seed,"excluded":list(excluded)}),"actor state and delivered HP or successful D20"))
    for idx,v in enumerate(outcome["transitions"]):
        def state(role,raw):
            if raw is None:return None
            k=token([role,raw]);db.execute("INSERT OR IGNORE INTO state VALUES (?,?,?)",(k,role,packed(raw)));return k
        actor=v.get("actor");target=v.get("target")
        before=state(actor,v.get("before"));after=state(actor,v.get("after"))
        db.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?,?,?,?)",(label,idx,v.get("time",0),str(v.get("turn")),actor,target,v["action"],v["kind"],before,after))
        for name,raw in v.get("cost",{}).items():
            measure=raw if type(raw) in (int,float) else None
            db.execute("INSERT INTO cost VALUES (?,?,?,?,?,?,?)",(label,idx,actor,name,measure,"resource beyond availability" if measure is None else "count",packed(raw)))
        for name,raw in v.get("outcome",{}).items():
            if name=="unit":continue
            val=float(raw) if type(raw) in (int,float,bool) else None
            unit="HP" if name=="hp_restored" else "feet" if name=="range_ft" else "dice" if name=="gained" else "boolean" if type(raw) is bool else "value"
            db.execute("INSERT INTO result VALUES (?,?,?,?,?,?,?)",(label,idx,target or actor,name,val,unit,packed(raw)))
        if before:db.execute("INSERT INTO link VALUES (?,?,?,?)",(label,idx,"requires_state",before))
        if after:db.execute("INSERT INTO link VALUES (?,?,?,?)",(label,idx,"produces_state",after))
        if v.get("before_target") is not None:
            a=state(target,v["before_target"]);b=state(target,v["after_target"])
            db.execute("INSERT OR IGNORE INTO link VALUES (?,?,?,?)",(label,idx,"target_before",a))
            db.execute("INSERT OR IGNORE INTO link VALUES (?,?,?,?)",(label,idx,"target_after",b))
    return outcome


def fixtures(db):
    common={"class":"Warlord","level":17,"side":"party","lead_max":17,"leadership":0,"lead_limit":4,"lead_faces":12,"hp":80,"max_hp":100,
            "position":[0,0],"bonus":True,"main":True,"reaction":True,"life_charges":4,"conditions":[],"held_banners":["life","everlasting"]}
    patient={"class":"Guard","side":"party","position":[60,0],"hp":0,"max_hp":56,"conditions":["unconscious"],"kind":"construct"}
    initial={"time":0,"actors":{"bearer":common,"patient":patient}}
    script=[{"action":"start_turn","actor":"bearer","turn":"round1/bearer","dice":[2]},
            {"action":"Banner of Life","actor":"bearer","target":"patient","leadership":2,"dice":[2,8]},
            {"action":"advance","actor":"bearer","seconds":6},{"action":"start_turn","actor":"bearer","turn":"round2/bearer","dice":[3]},
            {"action":"Banner of Life","actor":"bearer","target":"patient","leadership":3,"dice":[5,4,3]},
            {"action":"short_rest","actor":"bearer"},{"action":"dawn","actor":"bearer","dawn":"next dawn","dice":[1]}]
    for off in (False,True):
        result=add_trace(db,"two-standards-"+("off" if off else "on"),initial,script,excluded=("life","everlasting") if off else (),
                         premise="actual two-handed holder, zero dice at two genuine turn starts, construct recipient at 0 HP, one short rest then dawn")
        assert result["final"]["actors"]["patient"]["hp"]==(0 if off else 42)
        if not off:assert result["final"]["actors"]["bearer"]["life_charges"]==3
    actors={"captain":dict(common,held_banners=["command","dauntless"],leadership=4),
            "rival":{"side":"enemy","hp":60,"position":[90,0],"conditions":[]},
            "ally":{"side":"party","hp":20,"position":[30,0],"conditions":[]}}
    events=[{"action":"start_turn","actor":"captain","turn":"1/captain"},
            {"action":"Rallying Mark","actor":"captain","target":"rival","leadership":1},
            {"action":"save","actor":"ally","target":"rival","dc":14,"modifier":0,"condition":"frightened","dice":[4,16]}]
    for off in (False,True):
        result=add_trace(db,"formation-"+("off" if off else "on"),{"time":0,"actors":actors},events,
                         excluded=("command","dauntless") if off else (),premise="90-foot hostile creature and 30-foot ally; ordinary and extended formation")
        assert bool(result["final"]["actors"]["rival"].get("rally"))!=off
        assert ("frightened" in result["final"]["actors"]["ally"]["conditions"])==off
    spell={"time":0,"actors":{"bard":{"class":"Bard","side":"party","hp":20,"position":[0,0],"prepared":["Silvery Barbs"],"slots":[2],"reaction":True},
        "target":{"side":"enemy","hp":30,"position":[40,0]},"ally":{"side":"party","hp":15,"position":[20,0]}}}
    turns=[{"action":"start_turn","actor":"target","turn":"1/target"},{"action":"attack","actor":"target","target":"ally","dc":18,"modifier":3,"dice":[20,4],
           "reaction":{"actor":"bard","grant_to":"ally"}},{"action":"start_turn","actor":"ally","turn":"1/ally"},
           {"action":"check","actor":"ally","dc":15,"modifier":1,"dice":[3,18]}]
    for off in (False,True):
        ops=add_trace(db,"scc-success-and-grant-"+("off" if off else "on"),spell,turns,excluded=("scc",) if off else (),
                      premise="visible hostile successful attack, real one-slot reaction, distinct ally's next check")
        assert ops["final"]["actors"]["bard"]["slots"]==([2] if off else [1])


def build(directory):
    directory=Path(directory)
    with tempfile.NamedTemporaryFile(dir=directory,delete=False) as f:tmp=Path(f.name)
    db=sqlite3.connect(tmp)
    try:
        db.executescript(SCHEMA)
        with FunctionStore(directory) as store:
            for i,path in enumerate((PUB/"warlord-banners.json",Path(__file__).with_name("actions.py"),Path(__file__).with_name("banner_runtime.mjs")),1):
                db.execute("INSERT INTO source VALUES (?,?,?)",(i,path.relative_to(ROOT).as_posix(),sha(path)))
            world=json.loads(gzip.decompress(store.meta.execute("SELECT data FROM world WHERE cohort=1").fetchone()[0]))
            from urllib.parse import quote
            for name,sp in world["spells"].items():
                rid="r1/spell/"+quote(str(sp.get("source") or "XPHB"),safe="")+"/"+quote(name,safe="")
                timing=sp.get("time",{})
                unit=timing.get("unit","unknown") if isinstance(timing,dict) else str(timing)
                db.execute("INSERT INTO action VALUES (?,?,?,?,?,?,?,?)",(rid,rid,"actual caster","source-permitted target",unit,
                    packed({"spell_rank":sp.get("level"),"concentration":sp.get("conc"),"ritual":sp.get("ritual"),"material":sp.get("material")}),
                    packed({"slot_or_paid_grant":sp.get("level"),"casting_time":timing}),"declared spell, outcome measured separately"))
            for role,rid in BANNERS.items():
                db.execute("INSERT INTO action VALUES (?,?,?,?,?,?,?,?)",(rid,rid,"attuned holder",{"life":"one creature","command":"eligible feature target",
                    "dauntless":"nearby ally or holder","everlasting":"self"}[role],{"life":"bonus","command":"class feature","dauntless":"passive","everlasting":"turn_start"}[role],
                    packed({"held":True,"class":"Warlord"}),packed({"charges":1,"leadership":">=1, within actual turn maximum"} if role=="life" else {}),"HP, range, D20 or leadership dice"))
            for t,shard in store.shards.items():
                for row in shard.execute("SELECT id,sig,profile,actor_class FROM choice GROUP BY id"):
                    # The profile key is ordered source data. The public facts are
                    # outcomes of the funded selection, never additive score terms.
                    r=expand(shard,row["profile"]);pub=r.get("publication") or {};ch=pub.get("chassis") or {}
                    prep=[r.get(k,[]) for k in ("known","free","mastery","arcanum")]
                    access=[r.get(k,[]) for k in ("flex","releasable","shortBook","longBook")]
                    gear=r.get("gear",[]);load=token([prep,access,gear])
                    derived=[r.get("stat"),r["hp"],r["ac"],r["dc"],r["pb"],r["speed"],r["atts"]];dhash=token(derived)
                    pools={k:ch[k] for k in sorted(ch) if isinstance(ch[k],(int,float,bool))}
                    full=[r.get("slots",[]),{"main":1,"bonus":1,"reaction":1},pools,[]];shash=token(full)
                    db.execute("INSERT OR IGNORE INTO loadout VALUES (?,?,?,?)",(load,packed(prep),packed(access),packed(gear)))
                    db.execute("INSERT OR IGNORE INTO derived VALUES (?,?,?,?,?,?,?,?)",(dhash,packed(derived[0]),*derived[1:]))
                    db.execute("INSERT OR IGNORE INTO initial_state VALUES (?,?,?,?,?)",(shash,*(packed(x) for x in full)))
                    db.execute("INSERT OR IGNORE INTO profile(sig,loadout_hash,derived_hash,state_hash) VALUES (?,?,?,?)",(bytes.fromhex(row["sig"]),load,dhash,shash))
        fixtures(db);db.commit()
        if db.execute("PRAGMA quick_check").fetchone()!=("ok",):raise ValueError("causal database integrity")
    finally:db.close()
    os.replace(tmp,directory/"function-causal.sqlite3")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);build(p.parse_args().root)
