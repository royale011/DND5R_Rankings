"""Two source-qualified Wildemount schools on the identical official encounter seeds."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,subprocess,sys
from pathlib import Path
from official_func_controls import HERE,ROOT,source,export,ward
from official_func_run import CACHE,snapshot
from dunamancy import schools,choices

KEYS=("Wizard/Chronurgy Magic/EGW","Wizard/Graviturgy Magic/EGW")
def run():
    primary=(CACHE/"revision.txt").read_text().strip()
    rev,snap=snapshot();engine=snap/"tier-adventure-days"
    dest=CACHE/"schools"/rev;dest.mkdir(exist_ok=True,parents=True)
    meta={"primary":primary,"revision":rev,"keys":KEYS,"schools":{k:sorted(v) for k,v in schools().items()}}
    assert set(KEYS)<=source.SUBS.keys()
    source.CACHE=dest
    source.SUBJECTS={k:source.SUBJECTS[k] for k in ["Bard","Wizard",*KEYS]}
    source.world()
    (CACHE/"dunamancy.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    env={**os.environ,"DND5R_TRIAL_CACHE":str(dest)}
    def one(lv):
        file=dest/f"level-{lv}.json.gz"
        if not file.exists():source.level_inputs(lv)
        for group,folder,args in (("trial","measured",["run=measured","seed=870251","train=290117","screen=160"]),
                                 ("trial","repeat",["run=repeat","seed=1208749","train=290117","screen=160","policies=measured"]),
                                 ("field-trial","field",["folder=field","screen=128"])):
            if (dest/folder/f"level-{lv}.json.gz").exists():continue
            subprocess.run(["node",str(engine/group/"roll.mjs"),f"levels={lv}","n=2048",*args],env=env,check=True)
    # Input construction uses process-global read-only memoization and resets
    # per-level caches. Generate the small roster once before parallel rolls.
    for lv in range(1,21):
        if not (dest/f"level-{lv}.json.gz").exists():source.level_inputs(lv)
    sys.path.insert(0,str(HERE.parent/"official-subclass-trial"))
    import assess,revisions
    controls=dest/"probes";assess.PARTS=controls;revisions.PARTS=controls
    for k in KEYS:print("共同题",assess.evaluated(k),flush=True)
    ward.SUBJECTS={k:"Wizard" for k in KEYS}
    ward.write=lambda filename,headers,data:export(dest/filename,headers,data)
    ward.publish_alarms(ward.inputs())
    book=[]
    from recon_cards import wizard_book
    for short in ("Chronurgy","Graviturgy"):
        for sheet in ("混合卡","侦察卡"):
            for lv in range(1,21):
                gained,lost=choices(short,sheet,lv)
                sample=next(source.variants_of(k,lv) for k in KEYS if short in k)
                from dataclasses import replace
                c=replace(next(sample)[1],variant="标准" if sheet=="混合卡" else "标准·侦察")
                book.append([short,sheet,lv," / ".join(n for n,_ in gained)," / ".join(sorted(lost)),
                             " / ".join(n for n,_ in gained if n in c.known),len(c.known),len(wizard_book(lv,sheet))])
    export("official-dunamancy-book.csv","学派 固定卡 等级 学入本书专属法术 已延后或放弃的原书条目 本级已准备专属法术 准备名额 标准书中总条数".split(),book)
    with ThreadPoolExecutor(2) as pool:
        for lv,_ in zip(range(1,21),pool.map(one,range(1,21))):print("源书复核 L"+str(lv),flush=True)
    meta["complete"]=True
    (dest/"run.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
if __name__=="__main__":run()
