"""Atomic causal menus. A rider remains inside the hit or save resolving its trigger."""
from __future__ import annotations
import json
import math
from dataclasses import asdict,astuple
from pathlib import Path
from .store import connection,digest,packed,unpack

def create_catalog(output):
    Path(output).mkdir(parents=True,exist_ok=True)
    db=connection(Path(output)/"damage-actions.sqlite3",write=True)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS effect(id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload BLOB NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS action_sequence(id TEXT PRIMARY KEY,turns BLOB NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS sequence_event(sequence TEXT REFERENCES action_sequence,turn_number INTEGER NOT NULL,
        event_number INTEGER NOT NULL,event_id TEXT NOT NULL REFERENCES effect,actor TEXT NOT NULL,when_in_turn TEXT NOT NULL,
        parent_window TEXT NOT NULL,PRIMARY KEY(sequence,turn_number,event_number)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS candidate(id TEXT PRIMARY KEY,name TEXT NOT NULL,sequence TEXT NOT NULL REFERENCES action_sequence,
        budget TEXT NOT NULL,loadout TEXT NOT NULL,range_ft INTEGER NOT NULL,requires_concentration INTEGER NOT NULL,
        deployment TEXT NOT NULL,conditions TEXT NOT NULL,action_cost REAL NOT NULL,unit_opportunity REAL,portable_area INTEGER NOT NULL,
        boon INTEGER NOT NULL,ledger TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS menu(key TEXT PRIMARY KEY,actor TEXT NOT NULL,level INTEGER NOT NULL,lane TEXT NOT NULL,
        target BLOB NOT NULL,policy TEXT NOT NULL,coverage TEXT NOT NULL,source_version TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS menu_candidate(menu TEXT NOT NULL REFERENCES menu,ordinal INTEGER NOT NULL,candidate TEXT NOT NULL REFERENCES candidate,
        role TEXT NOT NULL,PRIMARY KEY(menu,ordinal,role)) WITHOUT ROWID;
    CREATE INDEX IF NOT EXISTS reverse_menu_candidate ON menu_candidate(candidate,menu);
    CREATE TABLE IF NOT EXISTS dependency(candidate TEXT NOT NULL REFERENCES candidate,selector TEXT NOT NULL,kind TEXT NOT NULL,resource_id TEXT,
        PRIMARY KEY(candidate,selector,kind)) WITHOUT ROWID;
    CREATE INDEX IF NOT EXISTS resource_candidate ON dependency(resource_id,candidate);
    CREATE INDEX IF NOT EXISTS selector_candidate ON dependency(selector,candidate);
    CREATE TABLE IF NOT EXISTS derived(event TEXT NOT NULL REFERENCES effect,key TEXT NOT NULL,value TEXT NOT NULL,unit TEXT NOT NULL,
        PRIMARY KEY(event,key)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS actor_card(key TEXT PRIMARY KEY,identity TEXT NOT NULL,level INTEGER NOT NULL,shelf TEXT NOT NULL,profile TEXT NOT NULL,
        choice BLOB NOT NULL,derived BLOB NOT NULL,resources BLOB NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS menu_use(card TEXT NOT NULL REFERENCES actor_card,lane TEXT NOT NULL,variant TEXT NOT NULL,menu TEXT NOT NULL REFERENCES menu,
        weight TEXT NOT NULL,source_hash TEXT NOT NULL,PRIMARY KEY(card,lane,variant)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS evaluation(menu TEXT NOT NULL REFERENCES menu,rules TEXT NOT NULL,physics TEXT NOT NULL,
        measurement_key TEXT NOT NULL,body BLOB NOT NULL,PRIMARY KEY(menu,rules,physics)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS conditional_receipt(menu TEXT NOT NULL REFERENCES menu,scope TEXT NOT NULL,kind TEXT NOT NULL,payload BLOB NOT NULL,
        PRIMARY KEY(menu,scope,kind)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS geometry_use(identity TEXT,shelf TEXT,level INTEGER,lane TEXT,profile TEXT,menu TEXT,
        realization TEXT,actual_policy TEXT,PRIMARY KEY(identity,shelf,level,lane,profile,menu,realization)) WITHOUT ROWID;
    """)
    return db


def source_events(root):
    """Return every conditional rider without promoting it to a separate choice or resource payment."""
    if isinstance(root,dict):
        yield root
        for value in root.values():
            if isinstance(value,(list,dict)):yield from source_events(value)
    elif isinstance(root,list):
        for value in root:
            if isinstance(value,(list,dict)):yield from source_events(value)


ALIASES={"银光锐语":"Silvery Barbs","幽影之刃":"Shadow Blade","流星爆":"Meteor Swarm","指挥旗":"Banner of Command",
         "生命旗":"Banner of Life","无畏旌旗":"Dauntless Standard","恒久旗":"Everlasting Banner",
         "八环微元素插件":"Enspelled Weapon","血怒刺青":"Blood Fury Tattoo","觉醒龙怒武器":"Awakened Dragon's Wrath Weapon",
         "升华龙怒武器":"Ascendant Dragon's Wrath Weapon","猎人印记":"Hunter's Mark","灵体武器":"Spiritual Weapon"}


def dependencies(route):
    found=set()
    for text,spelling in ALIASES.items():
        if text in route.name:found.add((spelling,"named source"))
    for turn in route.turns:
        for parent in turn:
            for event in source_events(parent):
                for field in ("castSpell","spell","castFeature","weaponType","key"):
                    raw=event.get(field)
                    if isinstance(raw,str) and raw:
                        found.add((raw.casefold() if field=="weaponType" else raw,field))
                if event.get("scc") or event.get("sccBurn"):found.add(("Silvery Barbs","conditional reaction"))
                if event.get("simulacrumActor"):found.add(("Simulacrum","deployment"))
    for tag in (route.deploy+"+"+route.conditions).split("+"):
        if tag:found.add((tag,"state"))
    return sorted(found)


def owner(event):
    if event.get("sourceGrantedActor"):return "granted_ally"
    if event.get("simulacrumActor"):return "simulacrum"
    if event.get("pet") or event.get("deployedActor") or event.get("classCompanion"):return "deployment"
    return "self"


def moment(event):
    if event.get("targetEnd"):return "opponent_turn_end"
    if event.get("newOwnerTurn"):return "new_owner_turn"
    if event.get("ownerTurnReaction"):return "reaction_on_owner_turn"
    if event.get("offTurn"):return "other_turn"
    return event.get("actionEconomy","scheduled_event")


def save_route(db,route):
    turns=[[digest(e) for e in line] for line in route.turns]
    seq=digest(turns);budget=astuple(route.access)
    entry=(route.name,seq,budget,route.loadout,route.reach,route.conc,route.deploy,route.conditions,route.occupied,
           route.unit_opportunity,route.portable_area,route.boon,route.ledger)
    key=digest(entry)
    if db.execute("SELECT 1 FROM candidate WHERE id=?",(key,)).fetchone():return key
    if db.execute("SELECT 1 FROM action_sequence WHERE id=?",(seq,)).fetchone() is None:
        db.execute("INSERT OR IGNORE INTO action_sequence VALUES(?,?)",(seq,packed(turns)))
        for i,turn in enumerate(route.turns,1):
            for j,event in enumerate(turn):
                event_key=turns[i-1][j]
                db.execute("INSERT OR IGNORE INTO effect VALUES(?,?,?)",(event_key,event["kind"],packed(event)))
                # Riders, first-hit constraints, secondary saves and recursive damage remain children
                # of this single paid event. Their shared RNG and action are retained in payload.
                db.execute("INSERT OR IGNORE INTO sequence_event VALUES(?,?,?,?,?,?,?)",
                           (seq,i,j,event_key,owner(event),moment(event),f"{i}/{j}"))
                for name,unit in (("bonus","attack modifier"),("dc","save DC"),("flat","damage HP"),("count","attacks"),
                                  ("targets","eligible targets"),("crit","critical threshold")):
                    if name in event:
                        db.execute("INSERT OR IGNORE INTO derived VALUES(?,?,?,?)",(event_key,name,str(event[name]),unit))
    db.execute("INSERT OR IGNORE INTO candidate VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (key,route.name,seq,json.dumps(budget),*entry[3:]))
    db.executemany("INSERT OR IGNORE INTO dependency VALUES(?,?,?,NULL)",
                   ((key,selector,kind) for selector,kind in dependencies(route)))
    return key


def read_candidate(db,key):
    from dpr.resource_matrix.model import Access,Route
    r=db.execute("SELECT * FROM candidate WHERE id=?",(key,)).fetchone()
    if r is None:raise KeyError(key)
    seq=db.execute("SELECT turns FROM action_sequence WHERE id=?",(r["sequence"],)).fetchone()[0]
    turns=[[unpack(db.execute("SELECT payload FROM effect WHERE id=?",(e,)).fetchone()[0]) for e in tr] for tr in unpack(seq)]
    return Route(name=r["name"],turns=turns,access=Access(*json.loads(r["budget"])),reach=r["range_ft"],ledger=r["ledger"],
                 loadout=r["loadout"],boon=bool(r["boon"]),conc=bool(r["requires_concentration"]),occupied=r["action_cost"],
                 portable_area=bool(r["portable_area"]),deploy=r["deployment"],unit_opportunity=r["unit_opportunity"],conditions=r["conditions"])


def save_menu(db,cls,lv,lane,base,comparator,target,scopes,ed):
    from .graph_write_batch import keys,store_routes,write
    outer=db.in_transaction
    prepared=None
    if outer:
        main=[save_route(db,r) for r in base];alternative=[save_route(db,r) for r in comparator]
    else:
        prepared=keys([*base,*comparator]);ordered=[p[0] for p in prepared]
        main=ordered[:len(base)];alternative=ordered[len(base):]
    shape={v:[(sorted(s),p) for s,p in sorted(w.items(),key=lambda i:tuple(sorted(i[0])))] for v,w in scopes.items()}
    key=digest((cls,lv,lane,main,alternative,target,shape,ed))
    if db.execute("SELECT 1 FROM menu WHERE key=?",(key,)).fetchone():return key
    if prepared is not None:
        for start in range(0,len(prepared),256):store_routes(db,prepared[start:start+256])
    frozen_target=packed(target);shape_sha=digest(shape);frozen_shape=packed(shape)
    def record_menu():
        db.execute("INSERT OR IGNORE INTO menu VALUES(?,?,?,?,?,?,?,?)",(key,cls,lv,lane,frozen_target,shape_sha,"registered native menu",ed))
        db.executemany("INSERT OR IGNORE INTO menu_candidate VALUES(?,?,?,?)",
            ((key,i,k,role) for role,options in (("native",main),("area-price-source",alternative)) for i,k in enumerate(options)))
        db.execute("INSERT OR IGNORE INTO conditional_receipt VALUES(?,?,?,?)",(key,"*","preparation distribution",frozen_shape))
    if outer:record_menu()
    else:write(db,record_menu)
    return key


def resolve_resources(db,output):
    """Link selectors only when the local catalogue supports one unambiguous record or edition series."""
    from strength.resources import Catalog
    count=0
    with Catalog(output) as cat:
        for r in db.execute("SELECT DISTINCT selector,kind FROM dependency WHERE resource_id IS NULL"):
            kind={"castSpell":"spell","spell":"spell","conditional reaction":"spell","deployment":"spell",
                  "weaponType":"baseitem"}.get(r["kind"])
            rows=cat.find(r["selector"],kind=kind)
            if len(rows)==1:
                found=rows[0];rid=found["id"] if isinstance(found,dict) or hasattr(found,"keys") else found.id
                count+=db.execute("UPDATE dependency SET resource_id=? WHERE selector=? AND kind=?",(rid,r["selector"],r["kind"])).rowcount
    db.commit()
    return count
