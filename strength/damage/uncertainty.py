"""Report sampling sensitivity separately from choice, availability and target assumptions."""
from contextlib import closing
from math import fsum,sqrt
from pathlib import Path
from .store import connection

def bound(value):
    basic=value["se_bound"]
    equipment=value.get("bannerOpportunity",{}).get("equipment",())
    # Added terms are differences of two empirical [0,100] mean HP-percent
    # outcomes. Taking both worst-case SEs and summing coefficient magnitudes
    # does not assume independent targets, draws, preparations or effects.
    delta=fsum(2*(50/sqrt(8192))*r["acquisition_weight_conditional"]*r["gear_state_weight"]["base"] for r in equipment)
    return basic+delta

def save(folder,edition,rows):
    with closing(connection(Path(folder)/"damage-uncertainty.sqlite3",write=True)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS measurement(cell INTEGER,edition TEXT,bound_pp REAL,source TEXT,
                         PRIMARY KEY(cell,edition)) WITHOUT ROWID""")
        with db:db.executemany("INSERT OR REPLACE INTO measurement VALUES(?,?,?,?)",((cell,edition,v,proof) for cell,v,proof in rows))

def load(folder,edition,cells):
    file=Path(folder)/"damage-uncertainty.sqlite3"
    if not file.is_file() or not edition:return None
    with closing(connection(file)) as db:
        rows=[db.execute("SELECT bound_pp,source FROM measurement WHERE cell=? AND edition=?",(cell,edition)).fetchone() for cell,proof in cells]
    if any(v is None or v["source"]!=p for v,(c,p) in zip(rows,cells,strict=True)):return None
    return fsum(r[0] for r in rows)/len(rows)

def summary(lane,tier,center,amount):
    from dpr.resource_matrix.rank_bands import grade
    if amount is None:return None
    lo=max(0.,center-2*amount);hi=min(100.,center+2*amount)
    return {"se_upper_pp":amount,"low_two_se_pp":lo,"high_two_se_pp":hi,"grade_low":grade(lane,lo,tier),"grade_high":grade(lane,hi,tier),
            "scope":"固定已选择的路线和机会时的抽样误差；不含构筑采用率、资源分布或敌人行为变化。"}
