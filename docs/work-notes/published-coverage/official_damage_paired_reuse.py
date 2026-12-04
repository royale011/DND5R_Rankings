"""Make the current two-school and Sorrow Knight replays available to the standard class queue."""
import json
import sqlite3
from pathlib import Path

from official_damage import CACHE,setup
from official_damage_sorrow import ID,directory as sorrow
from official_damage_egw import IDS,directory as egw
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def run():
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if setup()[:2]!=(meta["rules"],meta["dice"]):raise ValueError("现行规则与正式源不符")
    specs={s.key:s for s in catalog()}
    for cls,source,admitted in (("Fighter",sorrow(),{ID}),("Wizard",egw("tags"),IDS)):
        folder=CACHE/meta["folders"][cls];added=0;checked=0
        for lv in reversed(range(1,21)):
            if (folder/f"{cls}-{lv}-all.json").exists():continue
            file=source/f"{cls}-{lv}-filtered.json";name=f"{cls}-{lv}-lanes.sqlite3"
            if not file.exists() or not (source/name).is_file():continue
            donor=sqlite3.connect((source/name).as_uri()+"?mode=ro",uri=True,timeout=60)
            local=sqlite3.connect(folder/name,timeout=120)
            try:
                local.execute("CREATE TABLE IF NOT EXISTS result(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
                cohort=json.loads(file.read_text("utf8"));native={l:engine.native(cls,lv,l) for l in LANES}
                for who,cards in cohort.items():
                    if who!=cls and who not in admitted:continue
                    spec=specs.get(who)
                    for option in probabilities(cls,lv,spec):
                        if option not in cards:continue
                        ps=measure.make_portfolios(cls,lv,spec,option,native);sc=preparation(cls,lv,spec,option)
                        with local:
                            for lane,k0 in measure.lane_keys(ps,sc).items():
                                key=repr(k0);previous=donor.execute("SELECT value FROM result WHERE key=?",(key,)).fetchone()
                                if not previous or json.loads(previous[0])!=cards[option][lane]:continue
                                present=local.execute("SELECT value FROM result WHERE key=?",(key,)).fetchone()
                                if present:
                                    if json.loads(present[0])!=cards[option][lane]:raise ValueError((who,lv,option,lane,"同版同签名结果不等"))
                                else:local.execute("INSERT INTO result VALUES (?,?)",(key,previous[0]));added+=1
                                checked+=1
            finally:local.close();donor.close()
        print("独立来源六栏接入",cls,checked,added,flush=True)

if __name__=="__main__":run()
