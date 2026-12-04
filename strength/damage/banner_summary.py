"""Current and equal-stock no-flag DPR for the nine actually eligible book-316 careers."""
from collections import defaultdict
from contextlib import closing
from math import fsum
from statistics import fmean
from pathlib import Path
import json
from .assignment import policy
from .graph import locate
from .query import NeedsReplay
from .store import connection,packed,unpack

def at_level(terms):
    parts=[];flags=defaultdict(list)
    for w,v in terms:
        details=v.get("bannerOpportunity")
        difference=[0.,0.,0.,0.]
        if details:
            for r in details["equipment"]:
                fraction=r["acquisition_weight_conditional"];combo="+".join(r["flags"])
                inc=[fraction*(r["after"][v][0]-r["before"][v][0]) for v in ("base","scarce","rich")]
                inc.append(fraction*(r["after"]["base"][1]-r["before"]["base"][1]))
                for i in range(4):difference[i]+=inc[i]
                flags[combo].append(w*inc[0])
        parts.append((w,v,difference))
    if abs(fsum(w for w,_,_ in parts)-1)>1e-10:raise ValueError("incomplete Warlord purchases")
    return {k:fsum(w*v[k] for w,v,d in parts) for k in ("base","scarce","rich","unit")}|{
      "no_flag":{k:fsum(w*(v[k]-d[i]) for w,v,d in parts) for i,k in enumerate(("base","scarce","rich","unit"))},
      "N":fsum(w*v["N"]["attributed"] for w,v,d in parts),"own":fsum(w*v["own"]["attributed"] for w,v,d in parts),
      "flag_delta_pp":{x:fsum(v) for x,v in sorted(flags.items())},"N_delta_pp":0.,"own_delta_pp":0.,
      "funding":"Both personal windows use gear=0. Each item-state delta is taken inside its actual gear/range/party/hand and deployment allocation."}

def summarize(root):
    from dpr.resource_matrix.rank_bands import grade
    root=Path(root);ed=policy()["edition"];total=0;tiers=0;names=set();books=set();changed=[];by=defaultdict(list);missing=[]
    with closing(connection(root/"damage.sqlite3")) as db,closing(connection(root/"damage-banners.sqlite3",write=True)) as out:
        out.executescript("""CREATE TABLE IF NOT EXISTS level_effect(identity TEXT,level INTEGER,lane TEXT,edition TEXT,source_proof TEXT,
            data BLOB,PRIMARY KEY(identity,level,lane,edition)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS tier_effect(identity TEXT,tier INTEGER,lane TEXT,edition TEXT,no_flag REAL,actual REAL,
                grade_no_flag TEXT,grade_actual TEXT,steadystate_n_delta REAL,personal_own_delta REAL,by_flags BLOB,
                PRIMARY KEY(identity,tier,lane,edition)) WITHOUT ROWID;""")
        rows=db.execute("""SELECT c.id,c.level,c.lane,i.id person,i.identity original,i.calculation_key identity,x.proof,x.central FROM cell c JOIN identity i ON i.id=c.who
          LEFT JOIN current_cell x ON x.cell=c.id AND x.edition=? WHERE i.base='Warlord'
          AND (i.identity='base:Warlord/KT-CLL' OR i.identity LIKE 'Warlord/%/KT-CLL') ORDER BY i.identity,i.shelf,c.level,c.lane""",(ed,))
        with out:
            for r in rows:
                names.add(r["original"]);books.add(r["identity"])
                if not r["proof"]:
                    missing.append((r["identity"],r["level"],r["lane"]));continue
                old=out.execute("SELECT data FROM level_effect WHERE identity=? AND level=? AND lane=? AND edition=? AND source_proof=?",
                                (r["identity"],r["level"],r["lane"],ed,r["proof"])).fetchone()
                if old:value=unpack(old[0])
                else:
                    terms=[(float(v["weight"]),unpack(v["body"])) for v in db.execute("""SELECT w.weight,v.body FROM current_fixed w
                          JOIN current_value v ON w.measurement=v.measurement WHERE w.edition=? AND w.who=? AND w.level=? AND w.lane=? ORDER BY w.profile""",
                          (ed,r["person"],r["level"],r["lane"]))]
                    value=at_level(terms)
                    if value["base"]!=r["central"]:raise ValueError(("Warlord non-rounded score",r["identity"],r["level"],r["lane"]))
                    out.execute("INSERT OR REPLACE INTO level_effect VALUES(?,?,?,?,?,?)",(r["identity"],r["level"],r["lane"],ed,r["proof"],packed(value)))
                total+=1;lv=r["level"];tier=1+(lv>=5)+(lv>=11)+(lv>=17)
                by[r["identity"],tier,r["lane"]].append(value)
            for (name,tier,lane),data in by.items():
                if len(data)!=(4,6,6,4)[tier-1]:continue
                base=fmean(x["no_flag"]["base"] for x in data);actual=fmean(x["base"] for x in data)
                keys={k for x in data for k in x["flag_delta_pp"]};diffs={k:fmean(x["flag_delta_pp"].get(k,0.) for x in data) for k in keys}
                if abs(actual-base-fsum(diffs.values()))>5e-12:raise ValueError(("banner state deltas do not close",name,tier,lane))
                a=grade(lane,base,tier);b=grade(lane,actual,tier);tiers+=1
                if a!=b:changed.append((name,tier,lane,base,actual,a,b))
                out.execute("INSERT OR REPLACE INTO tier_effect VALUES(?,?,?,?,?,?,?,?,?,?,?)",(name,tier,lane,ed,base,actual,a,b,0.,0.,packed(diffs)))
    if len(names)!=9:raise ValueError(("unexpected published Warlord package owners",names))
    return {"complete":total==len(books)*20*6,"eligible":len(names),"book_choices":len(books),"signed_levels_times_six":total,"expected":len(books)*20*6,
            "signed_tier_lanes":tiers,"grade_changes":changed,"missing_count":len(missing)}
