"""A paired counterfactual with Holy Nova removed and its preparation refunded."""
from concurrent.futures import ThreadPoolExecutor
import gzip,json,os,subprocess,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
CACHE=ROOT/"tmp/published-coverage/official"
KEYS=("Ref","Bard","Cleric","Cleric/Discipline Domain/WoW","Cleric/Life Domain/XPHB","Cleric/Grave Domain/RHW")
def read(path):return json.loads(gzip.decompress(path.read_bytes()))
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode("utf-8"),mtime=0))

def characters(inputs,keys=KEYS):
    inputs["families"]={k:inputs["families"][k] for k in keys}
    used=sorted({j for windows in inputs["families"].values() for stocks in windows for choices in stocks for ids,_ in choices for j in ids})
    renumber={j:i for i,j in enumerate(used)}
    inputs["profiles"]=[inputs["profiles"][j] for j in used]
    for w in inputs["families"].values():
        for stocks in w:
            for choices in stocks:
                for entry in choices:entry[0]=[renumber[i] for i in entry[0]]
    for c in inputs["profiles"]:
        refund=c["cls"]=="Cleric" and "Holy Nova" in c["releasable"]
        for prop in ("known","releasable","flex","longBook","shortBook","free","arcanum","mastery"):
            if "Holy Nova" in c[prop]:c[prop].remove("Holy Nova")
        if refund:
            for prop in ("known","releasable"):
                assert "Banishment" not in c[prop]
                c[prop].append("Banishment")
    return inputs

def run():
    revision=(CACHE/"revision.txt").read_text().strip()
    engine=CACHE/"revisions"/revision/"tier-adventure-days"
    dest=CACHE/"nova-ablation"/revision
    world=read(CACHE/"world.json.gz");world["spells"].pop("Holy Nova")
    world["clericList"].remove("Holy Nova");save(dest/"world.json.gz",world)
    env={**os.environ,"DND5R_TRIAL_CACHE":str(dest)}
    def one(lv):
        inputs=read(CACHE/f"level-{lv}.json.gz")
        inputs=characters(inputs)
        save(dest/f"level-{lv}.json.gz",inputs)
        jobs=[("trial","measured",["run=measured","train=290117","seed=870251","screen=160"]),
              ("trial","repeat",["run=repeat","train=290117","seed=1208749","screen=160","policies=measured"]),
              ("field-trial","field",["folder=field","screen=128"])]
        for group,name,args in jobs:
            if (dest/name/f"level-{lv}.json.gz").exists():continue
            subprocess.run(["node",str(engine/group/"roll.mjs"),f"levels={lv}","n=2048",*args],check=True,env=env)
        return lv
    with ThreadPoolExecutor(max_workers=2) as pool:
        for l in pool.map(one,range(1,21)):print("新星反事实",l,flush=True)
    (dest/"complete.json").write_text(json.dumps(dict(revision=revision,keys=KEYS,samples=2048,scope="days and fields",
        only_difference="remove spell, refund occupied ordinary preparation"),indent=2)+"\n","utf8")
if __name__=="__main__":run()
