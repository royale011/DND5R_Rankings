"""Use the regional A/G bridge consumed by the signed December 2 score preview."""
from __future__ import annotations
from math import isclose
from .store import HERE,STAGE,PREVIEW,add_source,digest,file_sha,parse_name,read_rows
from .store import connection
from pathlib import Path

NAME="setting-damage-seat-bridge.csv.gz"
SHA="6c04a0f55e6f02b3253e6620ff17b9610606cabc703f1fc4acf7b3da3895fc8e"
def source():
    for path in (STAGE/NAME,PREVIEW/"inputs"/NAME,HERE/NAME):
        if path.is_file() and file_sha(path)==SHA:return path
    raise FileNotFoundError(("regional comparison matching the December 2 score release",NAME,SHA))


def refresh(output_dir):
    """Replace both regional evidence tables in one transaction; leave all other receipts intact."""
    from contextlib import closing
    path=source();affected=set()
    with closing(connection(Path(output_dir)/"damage.sqlite3",write=True)) as db:
        ev=add_source(db,path,"regional A/G paired comparison used in the December 2 release")
        people={r["calculation_key"]:r["id"] for r in db.execute("SELECT * FROM identity")}
        controls={r[0] for r in db.execute("SELECT DISTINCT control FROM comparator")}
        main=[];comparison=[]
        old={(r["who"],r["level"],r["environment"],r["ordinal"]):tuple(float(r[v]) for v in
              ("generic_mixed","generic_bard","local_mixed","local_bard","a_mixed","a_bard","b_mixed","b_bard")) for r in db.execute("SELECT * FROM local_window")}
        with db:
            for r in read_rows(path):
                key=r["身份"];lv=int(r["等级"]);i=int(r["窗口"]);region=r["环境"]
                raw=tuple(r[side+col+"净增pp"] for side in ("通用","设定") for col in ("混合","诗人"))
                replicates=tuple(r[side+col+"差pp"] for side in ("甲","乙") for col in ("混合","诗人"))
                nums=tuple(map(float,(*raw,*replicates)))
                if any(not isclose(nums[2+j]-nums[j],(nums[4+j]+nums[6+j])/2,abs_tol=1e-7) for j in (0,1)):
                    raise ValueError(("regional centered seed check",key,lv,region,i))
                if key in people:
                    coordinates=(people[key],lv,region,i)
                    if old.get(coordinates)!=nums:affected.add((key,lv,region))
                    main.append((*coordinates,*raw,*replicates,ev))
                if key in controls:
                    comparison.append((key,lv,region,i,nums[2]-nums[0],nums[3]-nums[1],ev))
            if len(main)!=len(old) and old:raise ValueError(("unexpected change to regional scope",len(main),len(old)))
            db.execute("DELETE FROM local_window")
            db.executemany("INSERT INTO local_window VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",main)
            db.execute("DELETE FROM control_local")
            db.executemany("INSERT INTO control_local VALUES(?,?,?,?,?,?,?)",comparison)
            for role in ("paired-local-seat-windows","book-parent-regional-windows"):
                db.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?)",(role,ev))
    return {"source":str(path),"sha256":SHA,"windows":len(main),"parent_windows":len(comparison),
            "affected":sorted(affected),"affected_count":len(affected)}
