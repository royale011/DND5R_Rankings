"""Independent integrity, ownership, fixed-choice and seat-window checks."""
from collections import defaultdict
from contextlib import closing
from math import fsum,isclose,isfinite
from pathlib import Path
import gzip
import hashlib
import json
import sqlite3
from .store import LANES,PREVIEW,connection,digest,file_sha,read_rows,unpack
from .score import Reader


def verify(output_dir,*,deep=True,publication=False):
    out=Path(output_dir)
    if publication or (out/"damage-manifest.json").is_file() or (out/"damage-class-ready.json").is_file():
        from .seal import check
        return check(out,deep=deep)
    with closing(connection(out/"damage.sqlite3")) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("damage index integrity")
        foreign=db.execute("PRAGMA foreign_key_check").fetchall()
        if foreign:raise ValueError(("damage foreign key violation",foreign[:3]))
        counts={s:db.execute("SELECT COUNT(*) FROM "+s).fetchone()[0] for s in ("identity","cell","personal","full","fixed","physical","local_window")}
        if counts["personal"]!=counts["cell"]:raise ValueError("missing personal annotations")
        if db.execute("SELECT COUNT(*) FROM (SELECT who,level FROM cell GROUP BY who,level HAVING COUNT(*)<>6)").fetchone()[0]:
            raise ValueError("incomplete eligible level")
        if db.execute("SELECT COUNT(*) FROM cell c JOIN identity i ON i.id=c.who WHERE (i.identity LIKE '%/TLotRR' AND c.level>10) OR (i.identity LIKE '%UARanger%' AND i.identity LIKE '%Ambuscade%' AND c.level>5)").fetchone()[0]:
            raise ValueError("source level cap violated")
        dropped=("Wizard/Bladesinging/TCE","Fighter/Purple Dragon Knight (Banneret)/SCAG","Warlock/The Celestial/XGE")
        if any(db.execute("SELECT 1 FROM identity WHERE identity=?",(k,)).fetchone() for k in dropped):raise ValueError("superseded identity")
        if db.execute("SELECT 1 FROM fixed f LEFT JOIN physical p ON p.key=f.physics_key WHERE p.key IS NULL LIMIT 1").fetchone():
            raise ValueError("missing full physical opportunity")
        portions=db.execute("SELECT cell,sum(cast(weight AS REAL)) w FROM fixed GROUP BY cell HAVING abs(w-1)>1e-10").fetchall()
        if portions:raise ValueError(("fixed weights did not sum to one",portions[:3]))
        if not set(LANES)=={r[0] for r in db.execute("SELECT DISTINCT lane FROM cell")}:raise ValueError("six lanes")
        status={k:n for k,n in db.execute("SELECT method,count(*) FROM personal GROUP BY method")}
        status["full_party_checked"]=db.execute("SELECT count(*) FROM full WHERE party_verified=1").fetchone()[0]
        status["missing_full_physical"]=counts["cell"]-counts["full"]
        source={r["id"]:dict(r) for r in db.execute("SELECT * FROM source")}
        physical={r["key"]:(r["shard"],r["physics"]) for r in db.execute("SELECT * FROM physical")}
        if deep:
            sums={r["cell"]:[[],[],[],[],[],[]] for r in db.execute("SELECT cell FROM full")}
            cases=defaultdict(list)
            for row in db.execute("SELECT cell,weight,physics_key FROM fixed"):
                if row["cell"] in sums:cases[row["physics_key"]].append((row["cell"],float(row["weight"])))
            shards=defaultdict(list)
            for k,(partition,hash_) in physical.items():shards[partition].append(k)
            for name,keys in shards.items():
                with closing(connection(out/name)) as shard:
                    if shard.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError(name)
                    for record in shard.execute("SELECT * FROM payload"):
                        k=record["key"]
                        if k not in physical:continue  # previous interrupted attempt can leave an unreferenced inert payload
                        body=record["body"]
                        if digest(body)!=record["content_sha"]:raise ValueError(("physical contents",k))
                        if k not in cases:continue
                        v=unpack(body)
                        for c,w in cases[k]:
                            for terms,value in zip(sums[c],(v["base"],v["unit"],v["scarce"],v["rich"],v["N"]["attributed"],v["own"]["attributed"]),strict=True):
                                terms.append(w*value)
                        for view in ("N","own","A","Xt"):
                            x=v[view]
                            if not 0<=x["unitDamage"]<=x["damage"]+1e-8 or not 0<=x["unitAttributed"]<=x["attributed"]+1e-8:
                                raise ValueError(("attribution exceeds total",k,view))
            largest=0.
            for r in db.execute("""SELECT f.cell,f.base,f.unit,f.scarce,f.rich,p.n,p.own FROM full f JOIN personal p ON p.cell=f.cell"""):
                want=[float(r[x]) for x in ("base","unit","scarce","rich","n","own")]
                diff=[abs(fsum(m)-v) for m,v in zip(sums[r["cell"]],want)]
                if max(diff)>2e-8:raise ValueError(("unrounded subtotal mismatch",r["cell"],diff))
                largest=max(largest,*diff)
            status["max_reweight_error_pp"]=largest
    with Reader(out) as reader:
        for team in ("mixed","bard"):
            zero=reader.score_terms("Fighter",1,"standard",team)
            zero2=reader.score_terms("Fighter",1,"setting",team)
            if [r["raw_seat_pp"] for r in zero]!=[r["raw_seat_pp"] for r in zero2]:raise ValueError("zero setting share")
            if len(zero)!=20 or not isclose(fsum(r["default_weight"] for r in zero),.1,abs_tol=1e-14):raise ValueError("seat term weights")
            k="Cleric/City Domain (UA)/UAModernMagic"
            s=reader.score_terms(k,3,"standard",team);blend=reader.score_terms(k,3,"setting",team);local=reader.score_terms(k,3,"modern",team)
            for a,b,c in zip(s,blend,local,strict=True):
                if not isclose(b["raw_seat_pp"],a["raw_seat_pp"]+.35*(c["raw_seat_pp"]-a["raw_seat_pp"]),abs_tol=2e-10):
                    raise ValueError(("individual weighted environment",k,a))
    current=None
    if (out/"resource-index.sqlite3").is_file() and (out/"public-scope.csv").is_file():
        from .seal import scope_cells,actual_gaps
        from .assignment import policy
        with closing(connection(out/"damage.sqlite3")) as db:
            grid,people=scope_cells(out,db)
            available=db.execute("SELECT 1 FROM sqlite_master WHERE name='current_cell'").fetchone()
            gaps=actual_gaps(out,db,policy()["edition"],grid) if available else [v[1:5] for v in grid.values()]
        current={"edition":policy()["edition"],"graded_identities":len(people),"scope_cells":len(grid),
                 "numerical_cells_signed":len(grid)-len(gaps),"missing":len(gaps),"first_missing":gaps[:12]}
    return {"counts":counts,"status":status,"deep":deep,"valid":True,"complete":False,
            "validation_scope":"migrated predecessor and paid causal inputs","current_edition":current}
