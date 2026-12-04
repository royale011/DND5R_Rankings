"""Replay the plain spellcasting ability check in the field and the T4 workshop."""
from concurrent.futures import ThreadPoolExecutor
import json,os,subprocess,time
from official_paid_run import CACHE,SUFFIX,ROSTER
from official_func_run import snapshot
from official_func_nova_ablation import read
def run():
    bought=json.loads((CACHE/"paid-official.json").read_text("utf8"))["revision"];root=CACHE/"paid-official"/bought
    rev,snap=snapshot();engine=snap/"tier-adventure-days"
    meta=dict(revision=rev,field_dir="plain-check-"+rev,day_prefix="plain-"+rev,day=18,field=8,complete=False)
    (root/"dispel.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    while not (root/"modes.json").is_file():time.sleep(10)
    modes=json.loads((root/"modes.json").read_text("utf8"))
    def one(l):
        data=read(root/"original"/f"level-{l}.json.gz")
        legally={i for i,p in enumerate(data["profiles"]) if p.get("paidFeat")=="Tactical Combatant" and
                 any("Dispel Magic" in p[z] or "Wish" in p[z] for z in ("known","shortBook","longBook","free","arcanum","flex"))}
        names=[k for k in ROSTER if any(i in legally for f in data["families"][k+SUFFIX]
                    for rows in f for ids,w in rows for i in ids)]
        if not names:return []
        keys=["Ref","Bard",*(k+SUFFIX for k in names)];fd=meta["field_dir"];base=root/"original"
        if not (base/fd/f"level-{l}.json.gz").exists():
            subprocess.run(["node",str(engine/"field-trial/roll.mjs"),f"levels={l}","n=2048","screen=128",
                "fields=8","keys="+"|".join(keys),"folder="+fd],env={**os.environ,"DND5R_TRIAL_CACHE":str(base)},check=True)
        if l>=17:
            for mode in ("original","off","reserve"):
                local=[k+SUFFIX for k in names if modes[k+"|L"+str(l)]==mode]
                if not local:continue
                cwd=root/mode;ks="keys="+"|".join(["Ref","Bard",*local])
                for name,seed in (("measured",870251),("repeat",1208749)):
                    folder=meta["day_prefix"]+"-"+name
                    if (cwd/folder/f"level-{l}.json.gz").exists():continue
                    args=["node",str(engine/"trial/roll.mjs"),f"levels={l}","days=18","n=2048","screen=160","train=290117",f"seed={seed}",ks,"run="+folder]
                    if name=="repeat":args.append("policies="+meta["day_prefix"]+"-measured")
                    subprocess.run(args,env={**os.environ,"DND5R_TRIAL_CACHE":str(cwd)},check=True)
        return names
    with ThreadPoolExecutor(3) as pool:eligible={str(i):v for i,v in enumerate(pool.map(one,range(1,21)),1)}
    meta.update(complete=True,eligible=eligible)
    (root/"dispel.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
if __name__=="__main__":run()
