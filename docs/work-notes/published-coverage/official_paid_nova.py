"""Keep the four paid base-class cards identical in the Holy Nova removal trial."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json,os,subprocess,time
from official_func_run import CACHE
from official_func_controls import ward,export
from official_paid_run import SUFFIX
from official_paid_choices import SHARES

def run():
    rev=json.loads((CACHE/"paid-official.json").read_text("utf8"))["revision"]
    parent=CACHE/"paid-official"/rev;src=parent/"off";dest=parent/"nova-guard";dest.mkdir(parents=True,exist_ok=True)
    snap=CACHE/"revisions"/rev/"tier-adventure-days"
    keys=["Ref","Bard",*(k+SUFFIX for k in SHARES)]
    def cells(l):
        for code,folder,args in (("trial","nova-measured",["run=nova-measured","seed=870251","screen=160","train=290117"]),
            ("trial","nova-repeat",["run=nova-repeat","seed=1208749","screen=160","train=290117","policies=nova-measured"]),
            ("field-trial","nova-field",["folder=nova-field","screen=128"])):
            if (src/folder/f"level-{l}.json.gz").is_file():continue
            subprocess.run(["node",str(snap/code/"roll.mjs"),f"levels={l}","n=2048","keys="+"|".join(keys),*args],
                           check=True,env={**os.environ,"DND5R_TRIAL_CACHE":str(src)})
    ward.CACHE=dest
    def guard():
        p=parent/"controls/paid-ward-inputs.json"
        while not p.exists():time.sleep(10)
        data=json.loads(p.read_bytes());data["families"]=[f for f in data["families"] if f[0] in keys]
        ids=sorted({q for _,_,rows in data["families"] for subsets,_,_ in rows for q in subsets})
        remap={v:i for i,v in enumerate(ids)};data["profiles"]=[data["profiles"][i] for i in ids]
        for _,_,rows in data["families"]:
            for r in rows:r[0]=[remap[q] for q in r[0]]
        for p in data["profiles"]:p["options"]=[i for i in p["options"] if not data["moves"][i]["name"].startswith("Holy Nova／")]
        file=dest/"paid-wards.json";file.write_text(json.dumps(data,separators=(",",":"),ensure_ascii=False),"utf8")
        total={}
        with ThreadPoolExecutor(2) as pool:
            for v in pool.map(ward.physics,[(file,t,831127,128,2048) for t in range(4)]):total.update(v)
        ward.write=lambda file,headers,records:export(dest/file,headers,records);ward.publish_alarms=lambda *_:None
        ward.publish(data,total,False)
    with ThreadPoolExecutor(3) as pool:
        g=pool.submit(guard);list(pool.map(cells,range(1,21)));g.result()
    (dest/"run.json").write_text(json.dumps(dict(revision=rev,keys=keys),indent=2)+"\n","utf8")
if __name__=="__main__":run()
