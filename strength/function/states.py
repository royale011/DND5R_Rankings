"""Persist fixed characters, same-book access and source-controlled action schemas."""
from __future__ import annotations
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib
from .core import *
from .build import encode


def data(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def expand(db,blob):
    val=unframe(blob)
    def val_of(entry):
        flag,x=entry
        if not flag:return x
        v=db.execute("SELECT value FROM facet WHERE id=?",(x,)).fetchone()
        return unframe(v[0])
    return {k:({q:val_of(y) for q,y in v.items()} if k=="publication" and isinstance(v,dict) else val_of(v)) for k,v in val.items()}


def unframe(blob):
    return json.loads(zlib.decompress(blob))


class Profiles:
    def __init__(self,db):
        self.db=db;self.facets={};self.cards={}
    def atom(self,x):
        text=packed(x)
        if len(text)<70:return [0,x]
        raw=text.encode();key=hashlib.sha256(raw).digest()
        if key not in self.facets:
            i=len(self.facets)+1;self.facets[key]=i
            self.db.execute("INSERT INTO facet VALUES (?,?,?)",(i,key,zlib.compress(raw,3)))
        return [1,self.facets[key]]
    def register(self,r,source):
        raw=packed(r).encode();h=hashlib.sha256(raw).digest()
        if h in self.cards:return self.cards[h]
        sig=len(self.cards)+1;self.cards[h]=sig
        fields={k:({name:self.atom(v) for name,v in value.items()} if k=="publication" and isinstance(value,dict)
                   else self.atom(value)) for k,value in r.items()}
        receipt=r.get("barbsPayment",{})
        self.db.execute("INSERT INTO choice VALUES (?,?,?,?,?,?)",(sig,h.hex(),encode(fields),r["cls"],packed(receipt),source))
        return sig


def runtime_assets(w):
    sys.path.insert(0,str(PUB))
    from barbs_named_engine import build as freeze,BASIC
    from barbs_guard_engine import guarded
    roots={"standard":BASIC,"warlord316":TEMP/"warlord-pack-316-current/engine"}
    for label,root in roots.items():
        named=freeze(root);core=guarded(named)
        manifest=json.loads((core/"engine.json").read_bytes())
        source=w.evidence(core/"strict.json",name="runtime."+label)
        w.meta.execute("INSERT INTO backend VALUES (?,?,?,?)",(label,core.name,source,packed(manifest)))
        for name,expected in manifest.items():
            path=core/name
            if not path.is_file():raise ValueError(("missing frozen executable",path))
            if not name.endswith((".mjs",".json")):continue
            if sha(path)!=expected:raise ValueError(("changed frozen executable",path))
            w.meta.execute("INSERT INTO executable VALUES (?,?,?,?)",(label,name,expected,zlib.compress(path.read_bytes(),5)))
    for co,path in ((0,TEMP/"barbs/inputs-annotated/official"),(1,TEMP/"parity/production"),(2,TEMP/"parity/shelves"),
                    (3,TEMP/"parity/selective"),(4,TEMP/"warlord-pack-316-current")):
        f=path/"world.json.gz"
        if f.is_file():
            sid=w.evidence(f)
            w.meta.execute("INSERT INTO world VALUES (?,?,?,?)",(co,sha(f),f.read_bytes(),sid))


def states(w):
    from .rules import publish_rules
    publish_rules(w);runtime_assets(w)
    stores={t:Profiles(db) for t,db in w.shards.items()}
    from barbs_profiles import normalize_profile
    from barbs_results import _public
    roots=[(0,TEMP/"barbs/inputs-annotated/official"),(1,TEMP/"parity/production"),
           (2,TEMP/"parity/shelves"),(3,TEMP/"parity/selective"),(4,TEMP/"warlord-pack-316-current")]
    for lv in range(1,21):
        t=tier(lv);db=w.shards[t];factory=stores[t]
        for co,root in roots:
            fp=root/f"level-{lv}.json.gz"
            if not fp.is_file():raise FileNotFoundError(fp)
            sid=w.evidence(fp);doc=data(fp);pr=doc["profiles"];cache={}
            def converted(i):
                if i not in cache:cache[i]=factory.register(normalize_profile(pr[i],"on"),sid)
                return cache[i]
            weights=_public("official","standard",lv,False)[0].get("weights",{}) if co==0 else {}
            for name,ws in doc["families"].items():
                if co==4 and not("Warlord/" in name and "/KT-CLL" in name):continue
                if co==4:target=1
                else:target=co
                aid=w.actor(name)
                if co==4:db.execute("DELETE FROM selection WHERE cohort=? AND actor=? AND lv=?",(target,aid,lv))
                for wi,stocks in enumerate(ws):
                    for st,draw in enumerate(stocks):
                        parts=[(1.,draw)]
                        if name in weights and name+"@paid-drops" in doc["families"]:
                            p=weights[name];parts=[(1-p,draw),(p,doc["families"][name+"@paid-drops"][wi][st])]
                        options=defaultdict(float)
                        for part,block in parts:
                            for ids,rate in block:
                                if rate and part:options[tuple(converted(i) for i in ids)]+=rate*part
                        if abs(sum(options.values())-1)>1e-8:raise ValueError(("prepared mixture",name,lv,wi,st))
                        db.executemany("INSERT INTO selection VALUES (?,?,?,?,?,?,?, ?,?)",[(target,aid,lv,wi,st,j,encode(ids),mass,sid)
                                          for j,(ids,mass) in enumerate(options.items())])
                        if co==0 and name=="Bard":
                            fixed=defaultdict(float)
                            for ids,mass in draw:fixed[tuple(converted(i) for i in ids)]+=mass
                            db.executemany("INSERT OR REPLACE INTO selection VALUES (?,?,?,?,?,?,?,?,?)",[(0,w.actor(FIXED),lv,wi,st,j,encode(ids),mass,sid)
                                                for j,(ids,mass) in enumerate(fixed.items())])
        w.flush()
    f=PUB/"matched-books.csv"
    for r in rows(f):
        child=r.get("受评身份与真实书架") or r.get("子职") or r.get("身份") or r.get("受评身份")
        if child:w.meta.execute("INSERT OR REPLACE INTO inheritance VALUES (?,?,?)",(child,r["使用同书目的本职对照"],"same_book"))
    w.meta.execute("INSERT INTO source_state VALUES (?,?)",("default_resolver","same previously funded parent, standard environment, independent official class anchor"))
