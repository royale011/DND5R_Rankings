"""Separate a subclass's physical change on a matched career from a change in the picked careers."""
from __future__ import annotations
from contextlib import closing
from functools import lru_cache
from math import fsum
from pathlib import Path
from .store import connection,digest,physical_shard,unpack

@lru_cache(maxsize=12000)
def old_view(folder,key):
    with closing(physical_shard(folder,key)) as db:
        r=db.execute("SELECT body FROM payload WHERE key=?",(key,)).fetchone()
    if r is None:return None
    a=unpack(r[0]);return a["N"]["attributed"],a["own"]["attributed"]

def choices(db,person,lv,overlay=None):
    folder=Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
    options={}
    if overlay and overlay.edition:
        jobs=[(db,overlay.source_edition)] if overlay.delta else []
        jobs.append((overlay.delta or db,overlay.edition))
        for con,edition in jobs:
            if not edition:continue
            for row in con.execute("""SELECT f.lane,f.profile,f.weight,f.measurement,v.body FROM current_fixed f
                    JOIN current_value v ON v.measurement=f.measurement WHERE f.who=? AND f.level=? AND f.edition=?""",
                    (person,lv,edition)):
                r=unpack(row["body"]);options[row["lane"],row["profile"]]=(float(row["weight"]),r["N"]["attributed"],r["own"]["attributed"],row["measurement"])
    for row in db.execute("""SELECT c.lane,f.profile,f.preparation,f.weight,f.physics_key FROM cell c
                 JOIN fixed f ON f.cell=c.id WHERE c.who=? AND c.level=?""",(person,lv)):
        label=row["profile"]+("|scc=paid" if row["preparation"]=="True" else "|scc=unpaid")
        if (row["lane"],label) in options:continue
        numbers=old_view(folder,row["physics_key"])
        if numbers is not None:options[row["lane"],label]=(float(row["weight"]),*numbers,row["physics_key"])
    return options

def reprice(db,child,parent,lv,overlay):
    first=choices(db,child,lv,overlay);second=choices(db,parent,lv,overlay);result={}
    for lane in {k for k,_ in first}:
        source={name:v for (l,name),v in first.items() if l==lane}
        if abs(fsum(v[0] for v in source.values())-1)>1e-11:continue
        if not all((lane,k) in second for k in source):continue
        pairs=[(k,p[0],second[lane,k]) for k,p in source.items()]
        terms=[{"profile":k,"child_weight":w,"parent_weight":q[0],"n":q[1],"own":q[2],"parent_proof":q[3]} for k,w,q in pairs]
        result[lane]={"n":fsum(w*q[1] for k,w,q in pairs),"own":fsum(w*q[2] for k,w,q in pairs),
                      "proof":digest(terms),"terms":terms}
    return result
