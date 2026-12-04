"""Re-evaluate controlled ward and alarm with the active official roster."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,gzip,hashlib,io,json,os,sys,tempfile,time

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
NOTES=HERE.parent;CONTROL=NOTES/"overall-score-trial"
CACHE=ROOT/"tmp/published-coverage/controls"
sys.path.insert(0,str(NOTES/"tier-adventure-days/trial"))
import inputs as source
import field_trials as ward
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED

def export(filename,headers,rows):
    out=io.StringIO(newline="");w=csv.writer(out,lineterminator="\n");w.writerow(headers);w.writerows(rows)
    data=out.getvalue().encode("utf-8-sig")
    path=HERE/filename
    if path.suffix==".gz":data=gzip.compress(data,mtime=0)
    publish_bytes(path,data)

def publish_bytes(path,data):
    if path.is_file() and path.read_bytes()==data:return
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix="."+path.name+"-",delete=False) as f:
        f.write(data);tmp=Path(f.name)
    try:
        for i in range(8):
            try:
                os.replace(tmp,path);break
            except PermissionError:
                if i==7:raise
                time.sleep(.03*2**i)
    finally:tmp.unlink(missing_ok=True)

def finish(filename,headers,rows):
    export({"ward-levels.csv.gz":"official-ward.csv.gz","ward-repeat.csv.gz":"official-ward-repeat.csv.gz",
            "alarm-levels.csv.gz":"official-alarms.csv.gz"}[filename],headers,rows)

def calculate(lv,args):
    ward.CACHE=CACHE
    return ward.physics((args[0],lv,*args[1:]))

def controls():
    CACHE.mkdir(parents=True,exist_ok=True)
    paths=[CONTROL/name for name in ("field_trials.py","interventions.py","day_damage.py","alarm.py") if (CONTROL/name).exists()]
    paths.extend(source.HERE/n for n in ("inputs.py",))
    paths+=[NOTES/"base-class-trial/cards.py",NOTES/"official-subclass-trial/actor.py",ROOT/"dpr/published_sources.py"]
    key=hashlib.sha256(b"".join(p.read_bytes() for p in paths)).hexdigest()[:16]
    path=CACHE/f"inputs-{key}.json"
    source.cache_properties_once()
    ward.SUBJECTS={k:v for k,v in ward.SUBJECTS.items() if k not in SUPERSEDED}
    if not path.exists():
        doc=ward.inputs()
        path.write_text(json.dumps(doc,separators=(",",":"),ensure_ascii=False),"utf-8")
    else:doc=json.loads(path.read_bytes())
    print("人物/控制配置",len(doc["families"]),len(doc["profiles"]),flush=True)
    ward.write=finish
    for repeat in (False,True):
        args=(path,ward.SEED+(9173 if repeat else 0),256 if repeat else 128,4096 if repeat else 2048)
        table={}
        with ProcessPoolExecutor(max_workers=2) as pool:
            for result in pool.map(calculate,range(4),[args]*4):table.update(result)
        ward.publish(doc,table,repeat)
    receipt=dict(inputs=hashlib.sha256(path.read_bytes()).hexdigest(),physics=hashlib.sha256((CONTROL/"ward_rolls.mjs").read_bytes()).hexdigest(),
                 people=len(doc["families"]),profiles=len(doc["profiles"]),options=len(doc["moves"]),checks=[[831127,128,2048],[840300,256,4096]])
    (CACHE/"run.json").write_text(json.dumps(receipt,indent=2)+"\n","utf-8")
if __name__=="__main__":controls()
