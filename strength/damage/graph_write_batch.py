"""Prepare immutable action rows outside SQLite's one writer; retry the same paid transaction on contention."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import astuple
from functools import lru_cache
from pathlib import Path
import json,os,sqlite3,time
from .store import digest,packed

def busy(error):
    code=getattr(error,'sqlite_errorcode',None)
    return (code is not None and code&255 in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)) or str(error) in ('database is locked','database table is locked')

@contextmanager
def turn(db):
    if os.name!='posix':
        yield;return
    import fcntl
    database=db.execute('PRAGMA database_list').fetchone()[2]
    if not database:
        yield;return
    file=Path(database);folder=file.parent/'damage-work/graph-writers';folder.mkdir(exist_ok=True,parents=True)
    with (folder/(file.name+'.lock')).open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(lock,fcntl.LOCK_UN)

def write(db,operation):
    if db.in_transaction:raise ValueError('an action graph transaction must start at its own committed boundary')
    deadline=time.monotonic()+300
    with turn(db):
        while True:
            try:
                db.execute('BEGIN IMMEDIATE')
                value=operation()
                db.commit();return value
            except sqlite3.OperationalError as exc:
                db.rollback()
                if not busy(exc) or time.monotonic()>=deadline:raise
                time.sleep(.07)
            except BaseException:
                db.rollback();raise

@lru_cache(maxsize=128)
def budget(access):return astuple(access)

def keys(routes):
    # All routes and their event objects remain alive throughout this single,
    # read-only pass. A mutation in any subsequent call receives a fresh hash.
    events={};result=[]
    for route in routes:
        turns=[]
        for row in route.turns:
            current=[]
            for event in row:
                key=events.get(id(event))
                if key is None:key=events[id(event)]=digest(event)
                current.append(key)
            turns.append(current)
        seq=digest(turns);access=budget(route.access)
        fields=(route.name,seq,access,route.loadout,route.reach,route.conc,route.deploy,route.conditions,
                route.occupied,route.unit_opportunity,route.portable_area,route.boon,route.ledger)
        result.append((digest(fields),fields,turns,route))
    return result

def existing(db,table,ids):
    ids=list(dict.fromkeys(ids));known=set()
    for start in range(0,len(ids),400):
        group=ids[start:start+400]
        known.update(r[0] for r in db.execute('SELECT id FROM '+table+' WHERE id IN ('+','.join('?' for _ in group)+')',group))
    return known

def store_routes(db,prepared):
    from .actions import owner,moment,dependencies
    candidates={}
    for r in prepared:candidates.setdefault(r[0],r)
    for found in existing(db,'candidate',candidates):del candidates[found]
    if not candidates:return
    sequences={};ents=[];deps=[]
    for key,fields,turns,route in candidates.values():
        sequences.setdefault(fields[1],(turns,route.turns))
        ents.append((key,fields[0],fields[1],json.dumps(fields[2]),*fields[3:]))
        deps.extend((key,k,v) for k,v in dependencies(route))
    for found in existing(db,'action_sequence',sequences):del sequences[found]
    seqrows=[];effects={};positions=[];derived={}
    for seq,(turns,original) in sequences.items():
        seqrows.append((seq,packed(turns)))
        for i,turn in enumerate(original,1):
            for j,event in enumerate(turn):
                k=turns[i-1][j]
                if k not in effects:effects[k]=(k,event['kind'],packed(event))
                positions.append((seq,i,j,k,owner(event),moment(event),f'{i}/{j}'))
                for field,unit in (('bonus','attack modifier'),('dc','save DC'),('flat','damage HP'),('count','attacks'),('targets','eligible targets'),('crit','critical threshold')):
                    if field in event:derived.setdefault((k,field),(k,field,str(event[field]),unit))
    def persist():
        for table,rows,count in (('action_sequence',seqrows,2),('effect',effects.values(),3),('sequence_event',positions,7),
                                 ('derived',derived.values(),4),('candidate',ents,14)):
            if rows:db.executemany('INSERT OR IGNORE INTO '+table+' VALUES('+','.join('?' for _ in range(count))+')',rows)
        if deps:db.executemany('INSERT OR IGNORE INTO dependency VALUES(?,?,?,NULL)',deps)
    write(db,persist)

def chunked_routes(db,routes):
    ordered=[]
    for i in range(0,len(routes),256):
        parts=keys(routes[i:i+256]);store_routes(db,parts);ordered.extend(r[0] for r in parts)
    return ordered
