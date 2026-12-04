"""Replay only the three-wounded-crew duty on actual, positive starting HP."""
from pathlib import Path
import gzip,json,os,subprocess,time
from official_func_run import CACHE,snapshot
KEY="Cleric/Grave Domain/RHW"

def read(path):return json.loads(gzip.decompress(path.read_bytes()))
def apply(doc,folder,lv):
    marker=CACHE/"grave.json"
    if not marker.exists():return doc
    meta=json.loads(marker.read_text("utf8"))
    path=folder/meta["folder"]/f"level-{lv}.json.gz"
    new={tuple(row[:5]):row for row in read(path)["data"]}
    for i,row in enumerate(doc["data"]):
        k=tuple(row[:5])
        if k not in new:continue
        if row[0]!=KEY:assert row==new[k],(lv,k,row,new[k])
        doc["data"][i]=new[k]
    return doc

def run():
    primary=(CACHE/"revision.txt").read_text().strip();rev,snap=snapshot()
    meta=dict(primary=primary,revision=rev,folder="wounded-"+rev,field=11,subject=KEY)
    (CACHE/"grave.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    for s in (CACHE,CACHE/"nova-ablation"/primary):
        # Full confirmation needs the same prepared profiles (including the
        # spell refund in the ablation) but no other field or encounter reroll.
        for l in range(1,21):
            if (s/meta["folder"]/f"level-{l}.json.gz").exists():continue
            while not (s/f"level-{l}.json.gz").exists():time.sleep(10)
            subprocess.run(["node",str(snap/"tier-adventure-days/field-trial/roll.mjs"),f"levels={l}",
                "n=2048","screen=128","folder="+meta["folder"],"keys=Ref|Bard|"+KEY,"fields=11"],
                check=True,env={**os.environ,"DND5R_TRIAL_CACHE":str(s)})
    meta["complete"]=True
    (CACHE/"grave.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
if __name__=="__main__":run()
