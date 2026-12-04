"""Locate raw-output screens; a successful named combat task is required for an EX grade."""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from .store import VIEWS,connection,digest,packed,unpack
from dpr.resource_matrix.rank_bands import RAW_EX_SCREEN_PERCENT

def sample(value):
    target=value["target"];denom=target["hp"]*target["count"]
    rows=[]
    for scope,data in (("all registered preparations",value),*(value.get("deployments",{}) or {}).items()):
        for order,view in enumerate(VIEWS):
            if view not in data:continue
            q=data[view];raw=100*q["raw"]/denom
            rows.append((raw,scope,view,q["route"],q["raw"],q.get("unitRaw",0.),order))
    return rows

def compact(value,lane):
    """Many fixed people can point to one physical result; keep the exact count and the two actual extremes."""
    threshold=RAW_EX_SCREEN_PERCENT[lane.rsplit("_",1)[1]]
    count=0;largest=None;cheapest=None
    target=value["target"];denom=target["hp"]*target["count"]
    for scope,data in (("all registered preparations",value),*(value.get("deployments",{}) or {}).items()):
        for order,view in enumerate(VIEWS):
            if view not in data:continue
            r=data[view];pct=100*r["raw"]/denom
            if pct<threshold:continue
            count+=1
            if largest is not None and pct<=largest[0] and (order,-pct)>=(cheapest[-1],-cheapest[0]):continue
            item=(pct,scope,view,r["route"],r["raw"],r.get("unitRaw",0.),order)
            if largest is None or pct>largest[0]:largest=item
            if cheapest is None or (order,-pct)<(cheapest[-1],-cheapest[0]):cheapest=item
    return count,largest,cheapest

def apply_compact(groups,identity,shelf,lv,lane,profile,summary):
    count,peak,cheap=summary;tier=1+(lv>=5)+(lv>=11)+(lv>=17)
    record=groups.setdefault((identity,shelf,tier,lane),{"screen_pct":RAW_EX_SCREEN_PERCENT[lane.rsplit("_",1)[1]],"count":0,
                  "levels":set(),"max":None,"cheapest":None})
    if not count:return
    record["count"]+=count;record["levels"].add(lv)
    def descriptor(x):return {"actual_level":lv,"profile":profile,"scope":x[1],"view":x[2],"route":x[3],
                  "raw_group_hp":x[4],"deployed_raw_group_hp":x[5],"raw_group_hp_pct":x[0],"resource_order":x[6]}
    if record["max"] is None or peak[0]>record["max"]["raw_group_hp_pct"]:record["max"]=descriptor(peak)
    prev=record["cheapest"]
    if prev is None or (cheap[6],-cheap[0])<(prev["resource_order"],-prev["raw_group_hp_pct"]):record["cheapest"]=descriptor(cheap)

def add(groups,identity,shelf,lv,lane,profile,items):
    if not items:return
    tier=1+(lv>=5)+(lv>=11)+(lv>=17)
    record=groups.setdefault((identity,shelf,tier,lane),{"screen_pct":RAW_EX_SCREEN_PERCENT[lane.rsplit("_",1)[1]],"count":0,
                  "levels":set(),"max":None,"cheapest":None})
    for pct,scope,view,route,raw,unit,order in items:
        if pct<record["screen_pct"]:continue
        option={"actual_level":lv,"profile":profile,"scope":scope,"view":view,"route":route,"raw_group_hp":raw,
                "deployed_raw_group_hp":unit,"raw_group_hp_pct":pct,"resource_order":order}
        record["count"]+=1;record["levels"].add(lv)
        if record["max"] is None or pct>record["max"]["raw_group_hp_pct"]:record["max"]=option
        cheaper=record["cheapest"]
        if cheaper is None or (order,-pct)<(cheaper["resource_order"],-cheaper["raw_group_hp_pct"]):record["cheapest"]=option

def results(groups):
    return {k:{**v,"levels":sorted(v["levels"])} for k,v in groups.items()}

def save(root,groups,edition):
    with closing(connection(Path(root)/"damage-ex-screens.sqlite3",write=True)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS screen(identity TEXT,shelf TEXT,tier INTEGER,lane TEXT,edition TEXT,
           count INTEGER,source TEXT,data BLOB,PRIMARY KEY(identity,shelf,tier,lane,edition)) WITHOUT ROWID""")
        with db:
            for key,value in results(groups).items():
                db.execute("INSERT OR REPLACE INTO screen VALUES(?,?,?,?,?,?,?,?)",(*key,edition,value["count"],digest(value),packed(value)))

def lookup(folder,identity,shelf,tier,lane,edition):
    file=Path(folder)/"damage-ex-screens.sqlite3"
    if not file.is_file() or not edition:return None
    with closing(connection(file)) as db:
        r=db.execute("SELECT data FROM screen WHERE identity=? AND shelf=? AND tier=? AND lane=? AND edition=?",(identity,shelf,tier,lane,edition)).fetchone()
    return unpack(r[0]) if r else None
