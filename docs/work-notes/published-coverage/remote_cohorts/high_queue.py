"""Consume the independent high-level scope without entering any locally owned class/level."""
import argparse
import json
from pathlib import Path
import time

from broker import readonly
from capsule import prepare
from high_scope import load
from lease import idle_official_level
from missing import DrawBudget
from official_damage_barbs_inputs import SCRATCH,key_digest
from production import dump,settle,stamp


def anchor_file(work,cls,paid):
    return work/"controls"/(cls+("-paid" if paid else "-unpaid")+".json")


def record_anchor(work,row,measure):
    remote,baseline=measure["remote"],measure["reference"]
    if not measure["absolute_equal"] or remote["answer"]!=baseline["sha256"]:
        raise ValueError("independent complete card does not agree")
    displaced=baseline["cpu"]-remote["host_cpu"]
    production_wall=remote["elapsed"]-measure["independent_original_node_control_wall"]
    comparable=baseline["wall"]+measure["sample_wall"]
    good=(baseline["cpu"]>=3 and displaced>=2 and
          (production_wall<=1.40*comparable or displaced>=15))
    receipt={"cls":row["cls"],"paid":row["paid"],"h":row["h"],"fee":row["fee"],"scope":measure["key"],
             "same_complete_output":True,"keep":good,"local_cpp_cpu":baseline["cpu"],
             "local_price_cpu":remote["host_cpu"],"remaining_host_cpu_vs_local_reference":displaced,
             "online_wall_less_independent_dice":production_wall,"local_warm_wall_plus_real_sampling":comparable,
             "source_digest":remote["answer"]}
    dump(anchor_file(work,row["cls"],row["paid"]),receipt)
    return receipt


def remaining(work,cls,lv):
    plan=load(work,cls,lv)
    if plan is None:return None
    folder=SCRATCH/("full-"+plan["rules"][:16])
    table=folder/f"{cls}-{lv}.sqlite3"
    if not table.is_file():raise ValueError(("formal measured store missing for planned work",cls,lv))
    def rows():
        with readonly(table) as db:
            for r in plan["rows"]:
                if (folder/(key_digest(r["who"])[:18]+f"-{lv}.json.gz")).is_file():continue
                if db.execute("SELECT 1 FROM measured WHERE k=?",(r["h"],)).fetchone():continue
                cert=anchor_file(work,cls,r["paid"])
                if cert.is_file() and not json.loads(cert.read_bytes())["keep"]:continue
                yield r
    return rows()


def run(work,release,name,units):
    units=[(s.rsplit("-",1)[0],int(s.rsplit("-",1)[1])) for s in units]
    queues={}
    finished=set()
    retry={}
    fails={}
    while len(finished)<len(units):
        progressed=False
        for cls,lv in units:
            if (work/"STOP").exists():return
            unit=cls,lv
            if unit in finished:continue
            with idle_official_level(cls,lv) as own:
                if not own:continue
                if unit not in queues:
                    queue=remaining(work,cls,lv)
                    if queue is None:continue
                    queues[unit]=queue
                row=retry.pop(unit,None)
                if row is None:row=next(queues[unit],None)
                if row is None:
                    finished.add(unit)
                    continue
                card=prepare(row["who"],lv,row["option"],row["lane"],row["paid"])
                if (card["hash"],card["fee"])!=(row["h"],row["fee"]):raise ValueError("frozen official physical key or payment differs")
                anchor=anchor_file(work,cls,card["own"])
                need=not anchor.is_file()
                try:
                    h,receipt=settle(card,release,work,2400,100000,True,force_reference=need)
                except (DrawBudget,EOFError,BrokenPipeError,ConnectionError) as exc:
                    h=card["hash"]
                    fails[h]=fails.get(h,0)+1
                    dump(work/"cards"/h/"retry.json",{"attempt":fails[h],"error":str(exc),"utc":stamp()})
                    if fails[h]>2:raise
                    retry[unit]=row
                    continue
                if need:
                    details=json.loads((work/"cards"/h/"receipt.json").read_bytes())
                    record_anchor(work,row,details)
                print(stamp(),cls,lv,row["who"],row["option"],row["paid"],row["lane"],h,receipt,flush=True)
                progressed=True
        if not progressed and len(finished)<len(units):time.sleep(15)
    dump(work/"complete"/f"{name}.json",{"utc":stamp(),"units":units,"scope":"complete imports or confirmed unprofitable partition"})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("release",type=Path)
    p.add_argument("name")
    p.add_argument("units",nargs="+")
    a=p.parse_args()
    run(a.work,a.release,a.name,a.units)
