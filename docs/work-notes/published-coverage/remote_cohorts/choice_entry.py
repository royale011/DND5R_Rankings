"""Exercise the normal Windows worker and its publication hook on a completed single-card fixture."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import zlib

from broker import Prices,canon,digest,readonly
from capsule import sheet_parts
from commit import policy_rows
from dpr.resource_matrix import engine
from dpr.resource_matrix.subclasses.party_model import PartyChoices
from official_damage_barbs_alias import SameDice
import official_damage_barbs_full as full
from official_damage_barbs_kernel_fast import worker
from official_damage_barbs_run import Store
import official_dpr_party_policies as party
from stable_choices import qualified


def test(folder):
    card=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    ref=json.loads((folder/"receipt.json").read_bytes())
    cls,lv,h,lane=card["cls"],card["lv"],card["hash"],card["lane"]
    with closing(readonly(folder/"staged.sqlite3")) as gold:
        expected=json.loads(zlib.decompress(gold.execute("SELECT payload FROM leases WHERE h=?",(h,)).fetchone()[0]))
    _,_,ports,scope,_=sheet_parts(card["who"],lv,card["option"])
    prices=Prices(card)
    store=Store.__new__(Store)
    store.db=sqlite3.connect(":memory:")
    store.db.execute("CREATE TABLE dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
    checked=folder/"verified-dice.sqlite3"
    store.priors=[store.db,*([readonly(checked)] if checked.exists() else []),*prices.ordinary]
    store.values,store.pre_guard,store.alias_stream={},prices.guarded,None
    def missing(jobs,n,seed):raise ValueError(("real production fixture has a missing physical value",n,len(jobs)))
    store.stream=missing
    if prices.aliases_allowed:store.alias_stream=store.stream=SameDice(store,missing)
    order=[]
    elapsed=time.perf_counter()
    original=(PartyChoices.best,PartyChoices.__init__,full.Stream,full.write)
    with tempfile.TemporaryDirectory() as temp:
        local=Path(temp)
        prior_root,prior_insert=party.SCRATCH,party.insert
        def capture(db,key,lost,before,after):
            if key==h:order.extend(lost)
            return prior_insert(db,key,lost,before,after)
        try:
            party.SCRATCH=local
            party.insert=capture
            with worker(full,full.program,cls):
                changed=PartyChoices.best is not original[0]
                if changed!=((cls,lv) in qualified()):raise ValueError("real Windows cohort selected the wrong backend")
                with full.patched(cls,lv,card["own"],card["fee"],True):
                    value=engine.solve_class_level(cls,lv,*card["sample"],portfolios=ports,lanes=[lane],
                                                   deployments=scope,simulation=store,party=True)[2][lane]
                full.write(local/"fixture.json.gz",{"who":card["who"],"cls":cls,"level":lv,
                         "values":{h:value},"records":[[card["option"],card["own"],1.,1.,lane,h]],
                         "test":"one isolated existing original physical key"})
            if (PartyChoices.best,PartyChoices.__init__,full.Stream,full.write)!=original:
                raise ValueError("worker did not restore normal hooks")
            with closing(readonly(party.path_for("official",cls,lv))) as db:
                vote=db.execute("SELECT lost,evidence,after FROM decisions WHERE h=?",(h,)).fetchone()
                witness=db.execute("SELECT witness FROM retained WHERE h=?",(h,)).fetchone()
            if (vote,witness)!=policy_rows(h,expected):raise ValueError("original publication decisions differ")
            disk=json.loads(gzip.decompress((local/"fixture.json.gz").read_bytes()))
            amended=json.loads(zlib.decompress(vote[2])) if vote[2] else None
            result={"value":disk["values"][h],"retained":order,"amended":amended}
            actual=digest(canon(result))
            if actual!=ref["remote"]["answer"] or canon(result)!=canon(expected):raise ValueError("production entry differs")
        finally:
            party.SCRATCH,party.insert=prior_root,prior_insert
            store.close()
    return {"cls":cls,"lv":lv,"paid":card["own"],"fee":card["fee"],"lane":lane,"h":h,
            "backend_entered":changed,"recorded":actual,"expected":ref["remote"]["answer"],
            "ordered_displaced":len(order),"ordered_witness_sha":digest(canon(order)),
            "amended":amended is not None,"all_hooks_restored":True,"wall":time.perf_counter()-elapsed}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("cases",nargs="+",type=Path)
    a=p.parse_args()
    rows=[test(c) for c in a.cases]
    a.out.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    print([(r["cls"],r["lv"],r["backend_entered"],r["amended"]) for r in rows])
