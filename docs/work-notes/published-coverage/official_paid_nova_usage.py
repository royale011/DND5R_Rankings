"""Record the paid Bard's actual spell use; the independent support Bard stays fixed."""
from concurrent.futures import ThreadPoolExecutor
import json,os,subprocess,time
from official_func_run import CACHE
from official_paid_run import SUFFIX
def run():
    rev=json.loads((CACHE/"paid-official.json").read_text("utf8"))["revision"]
    root=CACHE/"paid-official"/rev;snap=CACHE/"revisions"/rev/"tier-adventure-days"
    while not (root/"modes.json").exists():time.sleep(10)
    modes=json.loads((root/"modes.json").read_text("utf8"))
    def one(l):
        mode=modes["Bard|L"+str(l)]
        for cname,cwd,folder,opts in (("trial",root/mode,"bard-count-a",["run=bard-count-a","screen=160","seed=870251","train=290117"]),
               ("trial",root/mode,"bard-count-b",["run=bard-count-b","screen=160","seed=1208749","train=290117","policies=bard-count-a"]),
               ("field-trial",root/"original","bard-count-field",["folder=bard-count-field","screen=128"])):
            if (cwd/folder/f"level-{l}.json.gz").exists():continue
            subprocess.run(["node",str(snap/cname/"roll.mjs"),f"levels={l}","n=2048","usage=nova","keys=Ref|Bard|Bard"+SUFFIX,*opts],
                           env={**os.environ,"DND5R_TRIAL_CACHE":str(cwd)},check=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(one,range(1,21)))
    (root/"bard-count.json").write_text(json.dumps(dict(revision=rev,complete=True))+"\n","utf8")
if __name__=="__main__":run()
