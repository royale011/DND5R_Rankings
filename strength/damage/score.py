"""Read the twenty mutually budgeted personal-seat observations used by the overall model."""
from functools import cache
from math import fsum
from contextlib import closing
from pathlib import Path
from .store import CN,LANES,connection,identity_id,legacy_imports

from .reference import load as _model,physical_edition


def score_terms(output_dir,identity,level,environment="standard",team="mixed",shelf="same",calibrated=True,estimand="published",*,edition=None,variant_dir=None):
    with Reader(output_dir,edition=edition,variant_dir=variant_dir) as reader:
        return reader.score_terms(identity,level,environment,team,shelf,calibrated,estimand)


def _terms(db,identity,level,environment,team,shelf="same",calibrated=True,estimand="published",overlay=None):
    if team not in ("mixed","bard"):raise ValueError(team)
    column=int(team=="bard")
    who=identity_id(db,identity,shelf);bard=identity_id(db,"Bard")
    spend,windows,pair,reference=_model(db)
    q="""SELECT c.lane,p.* FROM cell c JOIN personal p ON p.cell=c.id WHERE who=? AND level=?"""
    first={r["lane"]:r for r in db.execute(q,(who,level))};other={r["lane"]:r for r in db.execute(q,(bard,level))}
    if overlay is not None:
        first=overlay.person(who,level);other=overlay.person(bard,level)
    if any(l not in first or l not in other for l in LANES):raise KeyError((identity,level,"incomplete personal comparisons"))
    tier=1+(level>=5)+(level>=11)+(level>=17)
    label={v:k for k,v in CN.items()}
    rows=[];values={}
    for lane in LANES:
        for view in ("N","own"):
            n=view.lower();r=first[lane];b=other[lane]
            observed=float(r[n])/100;mid=float(b[n])/100
            value=pair(observed,reference(level,lane),mid)[column]
            values[lane,view]=value
            part=spend[label[lane][-2:]] if view=="own" else 1-spend[label[lane][-2:]]
            rows.append(dict(term_id=f"damage.common.{lane}.{view}",group="damage",lane=lane,view=view,environment=environment,
                             team=team,raw_seat_pp=value,default_weight=.05/6*part,
                             evidence={"cell":r["cell"],"subject":r["proof"],"bard":b["proof"],"source":r["evidence"],
                                       "subject_hp_pct":r[n],"bard_hp_pct":b[n],"replacement_hp_pct":reference(level,lane)*100},
                             status=r["method"]))
    region=environment;fraction=1.;real_identity,variant=parse_name(identity)
    if environment=="setting":
        record=db.execute("SELECT region,weight FROM campaign_share WHERE identity=? AND level=?",(real_identity,level)).fetchone()
        region,fraction=(record[0],record[1]) if record is not None else ("",0.)
    if environment=="standard":fraction=0.
    bridges={r["ordinal"]:r for r in db.execute("SELECT * FROM local_window WHERE who=? AND level=? AND environment=?",(who,level,region))} if fraction else {}
    if fraction and set(bridges)!=set(range(8)):raise KeyError((identity,level,region,"eight paired scene receipts required"))
    for i,(cn,paid,site) in enumerate(windows[tier-1]):
        lane=CN[cn];view="own" if paid else "N";base=values[lane,view];r=first[lane]
        src={"cell":r["cell"],"subject":r["proof"],"site":site,"window":i,"generic_base_pp":base}
        src.update(scene=region,scene_fraction=fraction)
        if fraction:
            local=bridges[i];delta=float(local["local_"+team])-float(local["generic_"+team]);base+=fraction*delta
            src.update(paired_source=local["evidence"],local_pp=local["local_"+team],generic_pp=local["generic_"+team],
                       paired_delta_pp=delta,confirmations=[local["a_"+team],local["b_"+team]])
        rows.append(dict(term_id=f"damage.tier.{tier}.{i}",group="damage",lane=lane,view=view,environment=environment,
                         team=team,raw_seat_pp=base,default_weight=.05/8,evidence=src,status=r["method"]))
    if abs(fsum(r["default_weight"] for r in rows)-.10)>1e-15:raise AssertionError("personal window weights")
    if calibrated and estimand!="unadjusted":
        from .comparators import adjust
        rows=adjust(db,rows,who,level,team,reference,pair,identity,fraction,region,estimand,overlay)
    return rows
from functools import lru_cache
from contextlib import closing
from .store import parse_name,read_rows,HERE,PREVIEW,file_sha


@cache
def _shares():
    return {(r["人物"],int(r["等级"])):(r["环境"],float(r["场景内采用率"]))
            for r in read_rows(HERE/"setting-shares.csv.gz")}


class Reader:
    """Hold one read-only view for a report or batch of changed weights."""
    def __init__(self,output_dir,edition=None,variant_dir=None):
        from .variant import Overlay
        from .store import get_meta
        self.db=connection(Path(output_dir)/"damage.sqlite3")
        active=edition if edition is not None else physical_edition(self.db)
        self.overlay=Overlay(self.db,active,variant_dir) if active else None
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):
        if self.overlay:self.overlay.close()
        self.db.close()
    def score_terms(self,identity,level,environment="standard",team="mixed",shelf="same",calibrated=True,estimand="published"):
        return _terms(self.db,identity,level,environment,team,shelf,calibrated,estimand,self.overlay)
    def score_dependencies(self,identity,level=None,environment="standard",*,shelf="same",estimand="published"):
        from .comparison_keys import dependencies
        if estimand=="unadjusted":
            own=identity_id(self.db,identity,shelf);k=self.db.execute("SELECT calculation_key FROM identity WHERE id=?",(own,)).fetchone()[0]
            return [{"role":"subject","identity":k,"level":level,"environment":environment},{"role":"fixed_bard","identity":"Bard","level":level,"environment":environment}]
        return dependencies(self.db,identity_id(self.db,identity,shelf),level,estimand,environment)
    def build_score_terms(self,identity,variant,level,environment="standard",team="mixed",*,build_dir=None):
        from .named_engine import score_coordinates
        return score_coordinates(self,identity,variant,level,environment,team,build_dir=build_dir)
    def score_batch(self,requests):
        for request in requests:
            yield request,self.score_terms(*request)


def score_dependencies(output_dir,identity,level=None,environment="standard",*,shelf="same",estimand="published"):
    with Reader(output_dir) as reader:
        return reader.score_dependencies(identity,level,environment,shelf=shelf,estimand=estimand)
