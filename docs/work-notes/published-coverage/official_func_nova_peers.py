"""Retest every base class that could alter a high-band witness without Holy Nova."""
from concurrent.futures import ThreadPoolExecutor
import json,os,subprocess,time
from official_func_nova_ablation import CACHE,KEYS,read,save,characters
from official_func_nova_trace import fixed_controls
from common import CLASSES

def has_route(p):
    options={n for attr in ("known","shortBook","longBook","flex","free","arcanum","mastery") for n in p[attr]}
    return bool(options&{"Holy Nova","Wish"} or p["readyDI"] or p["greater"])

def run():
    rev=(CACHE/"revision.txt").read_text().strip();engine=CACHE/"revisions"/rev/"tier-adventure-days"
    source=CACHE/"nova-ablation"/rev
    dest=CACHE/"nova-peer-ablation"/rev;dest.mkdir(parents=True,exist_ok=True)
    while not (source/"world.json.gz").exists():time.sleep(5)
    save(dest/"world.json.gz",read(source/"world.json.gz"))
    env={**os.environ,"DND5R_TRIAL_CACHE":str(dest)}
    registry={}
    for l in range(1,21):
        table=read(CACHE/f"level-{l}.json.gz")
        can={i for i,p in enumerate(table["profiles"]) if has_route(p)}
        def eligible(key):return any(i in can for stocks in table["families"][key] for rows in stocks for ids,_ in rows for i in ids)
        # Ref and the fourth-seat Bard are checked as well. A Bard who can
        # copy the spell changes the counterfactual of every reviewed seat.
        field=[k for k in CLASSES if k not in KEYS and eligible(k)]
        day=[k for k in CLASSES if k not in KEYS and (eligible(k) or eligible("Bard"))]
        registry[str(l)]={"field":field,"days":day}
        if day or field:save(dest/f"level-{l}.json.gz",characters(table,list(dict.fromkeys(["Ref","Bard",*field,*day]))))
    (dest/"eligibility.json").write_text(json.dumps(registry,indent=2)+"\n","utf8")
    def one(l):
        groups=registry[str(l)]
        for code,folder,which,opts in (("trial","measured","days",["run=measured","seed=870251","screen=160","train=290117"]),
            ("trial","repeat","days",["run=repeat","seed=1208749","screen=160","train=290117","policies=measured"]),
            ("field-trial","field","field",["folder=field","screen=128"])):
            if not groups[which] or (dest/folder/f"level-{l}.json.gz").exists():continue
            keys=["Ref","Bard",*groups[which]]
            subprocess.run(["node",str(engine/code/"roll.mjs"),"n=2048",f"levels={l}","keys="+"|".join(keys),*opts],env=env,check=True)
    with ThreadPoolExecutor(2) as pool:
        c=pool.submit(fixed_controls,dest,["Ref",*CLASSES],True)
        list(pool.map(one,range(1,21)));c.result()
    (dest/"run.json").write_text(json.dumps(dict(revision=rev,scope="all 13 base competitors"),indent=2)+"\n","utf8")
if __name__=="__main__":run()
