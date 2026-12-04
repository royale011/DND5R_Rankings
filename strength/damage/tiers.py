"""Six source-backed tier coordinates. Threshold labels are derived only when presenting the measured values."""
from contextlib import closing
from math import fsum
from pathlib import Path
from statistics import fmean
from .store import CN,LANES,connection,get_meta,identity_id,parse_name
from .query import NeedsReplay
from .witnesses import for_lane
from .reference import physical_edition

def tier_summary(source_dir,identity,tier,shelf="same",*,environment="standard",edition=None,variant_dir=None,
                 variant="default",allow_provisional=False):
    from dpr.resource_matrix.rank_bands import grade,DPR_SCALE_VERSION
    if tier not in (1,2,3,4):raise ValueError(tier)
    lo,hi=((1,4),(5,10),(11,16),(17,20))[tier-1]
    base=Path(source_dir);delta=connection(Path(variant_dir)/"damage.sqlite3") if variant_dir else None
    if identity.startswith("build:"):
        from .named_engine import tier_rows
        return tier_rows(base,identity,tier,variant,environment,edition,variant_dir)
    try:
        with closing(connection(base/"damage.sqlite3")) as db:
            person=identity_id(db,identity,shelf);parent_edition=physical_edition(db)
            effective=edition or parent_edition
            limited=db.execute("SELECT MAX(level) FROM cell WHERE who=?",(person,)).fetchone()[0];hi=min(hi,limited or 0)
            if lo>hi:raise KeyError((identity,tier,"unpublished"))
            controls=get_meta(delta,"variant_change",{}) if delta else None
            lanes={}
            for lane in LANES:
                levels=[];receipts=[]
                for lv in range(lo,hi+1):
                    q=db.execute("""SELECT c.id,p.n,p.own,p.n_raw,p.own_raw,p.proof personal_receipt,f.base,f.unit,f.owner,
                          f.scarce,f.rich,f.party_verified,f.proof full_receipt FROM cell c JOIN personal p ON p.cell=c.id
                          LEFT JOIN full f ON f.cell=c.id WHERE c.who=? AND c.level=? AND c.lane=?""",(person,lv,lane)).fetchone()
                    if not q:raise NeedsReplay((identity,lv,lane))
                    if q["base"] is not None:
                        item=dict(level=lv,n=float(q["n"]),own=float(q["own"]),n_raw=q["n_raw"],own_raw=q["own_raw"],
                            central=float(q["base"]),deployed=float(q["unit"]),actor=float(q["owner"]),scarce=float(q["scarce"]),
                            rich=float(q["rich"]),proof=q["full_receipt"],pending=not bool(q["party_verified"]))
                    else:item=dict(level=lv,n=float(q["n"]),own=float(q["own"]),pending=True)
                    lookup=[]
                    if parent_edition and delta:lookup.append((db,parent_edition,False))
                    if effective:lookup.append((delta or db,effective,True))
                    for c,ed,strict in lookup:
                        r=c.execute("SELECT * FROM current_cell WHERE cell=? AND edition=?",(q["id"],ed)).fetchone()
                        if r:
                            item=dict(level=lv,n=r["n"],own=r["own"],n_raw=r["n_raw"],own_raw=r["own_raw"],central=r["central"],
                                      deployed=r["unit"],actor=r["central"]-r["unit"],scarce=r["scarce"],rich=r["rich"],
                                      proof=r["proof"],pending=False)
                        elif strict and (not delta or delta.execute("SELECT 1 FROM required_cell WHERE cell=?",(q["id"],)).fetchone()):
                            raise NeedsReplay(("new full opportunity unsigned",identity,lv,lane,ed))
                    if item["pending"] and (not allow_provisional or "central" not in item):
                        raise NeedsReplay(("full resource window pending",identity,lv,lane))
                    levels.append(item)
                    receipts.append((q["id"],item["proof"]))
                values={k:fmean(r[k] for r in levels) for k in ("n","own","central","actor","deployed","scarce","rich")}
                impacted=bool(delta and delta.execute("""SELECT 1 FROM required_cell rc JOIN cell c ON rc.cell=c.id
                    WHERE c.who=? AND c.lane=? AND c.level BETWEEN ? AND ? LIMIT 1""",(person,lane,lo,hi)).fetchone())
                actual_change=controls if impacted else None
                x=for_lane(base,identity,tier,lane,edition=effective,intervention=actual_change)
                from .named_witness import installed
                current_witnesses=installed(base,identity,shelf,lo,hi,lane) if not actual_change else []
                from .ex_screen import lookup
                screen=lookup(base,identity,shelf,tier,lane,parent_edition if delta and not impacted else effective) if not actual_change else None
                ordinary=grade(lane,values["central"],tier)
                from .uncertainty import load as error_for,summary as uncertainty
                se=error_for(base,parent_edition if delta and not impacted else effective,receipts) if not actual_change else None
                route_witnesses=[*x["routes"],*(y for y in current_witnesses if y["conditional"])]
                lanes[lane]={**values,"grade":"EX" if x["stage"] else ordinary,"ordinary_grade":ordinary,
                             "conditional_ex":route_witnesses,"named_counterexamples":[y for y in current_witnesses if not y["conditional"]],"stage_ex":x["stage"],
                             "named_witness_status":"certified-conditional" if route_witnesses else "tested-below-threshold" if current_witnesses else x["status"],
                             "new_witness_required":x["pending"],"raw_screen":screen,"sampling_uncertainty":uncertainty(lane,tier,values["central"],se),
                             "levels":levels,"target_environment":"standard-XMM-DPR"}
            regional=[]
            if environment!="standard":
                from .score import Reader
                with Reader(base,edition=effective,variant_dir=variant_dir) as rd:
                    for lv in range(lo,hi+1):
                        for team in ("mixed","bard"):
                            regional.extend(r for r in rd.score_terms(identity,lv,environment,team,shelf) if "window" in r["evidence"])
            return {"identity":identity,"shelf":shelf,"tier":tier,"variant":variant,"environment":environment,
                    "grade_model":DPR_SCALE_VERSION,"lanes":lanes,"paired_regional_seat_windows":regional}
    finally:
        if delta:delta.close()
