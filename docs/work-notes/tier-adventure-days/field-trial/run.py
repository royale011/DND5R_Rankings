"""复用同日试验已锁定的逐级人物，单列两套功能场景骰流。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,subprocess
from pathlib import Path
from reference import HERE,CACHE,TRIAL

def sha(path):
    with path.open("rb") as s:return hashlib.file_digest(s,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument("--workers",type=int,default=8)
    p.add_argument("--n",type=int,default=1024);p.add_argument("--screen",type=int,default=64)
    p.add_argument("--folder",default="field-final");p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)))
    p.add_argument("--keys");a=p.parse_args();dest=CACHE/a.folder;dest.mkdir(parents=True,exist_ok=True)
    inputs=[HERE/n for n in ("reference.py","field-settings.json","jobs.mjs","roll.mjs","run.py")]
    inputs += [TRIAL/n for n in ("inputs.py","actors.mjs","actions.mjs","healing.mjs")]
    proof={"inputs":{str(path.relative_to(HERE.parents[3])).replace("\\","/"):sha(path) for path in inputs},
           "profiles":{str(l):sha(CACHE/f"level-{l}.json.gz") for l in a.levels},"world":sha(CACHE/"world.json.gz"),
           "n":a.n,"screen":a.screen,"seeds":[1512201,8804107],"train":492713,"keys":a.keys}
    flag=dest/"in-progress.json";end=dest/"run.json"
    done=end.exists() and not flag.exists() and json.loads(end.read_text("utf8"))==proof
    flag.write_text(json.dumps(proof),encoding="utf8")
    def one(lv):
        if done and (dest/f"level-{lv}.json.gz").is_file():return
        cmd=["node",str(HERE/"roll.mjs"),f"levels={lv}",f"n={a.n}",f"screen={a.screen}",f"folder={a.folder}"]
        if a.keys:cmd.append("keys="+a.keys)
        subprocess.run(cmd,check=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:list(pool.map(one,a.levels))
    for path in inputs:assert proof["inputs"][str(path.relative_to(HERE.parents[3])).replace("\\","/")]==sha(path)
    flag.write_text(json.dumps(proof,indent=2)+"\n",encoding="utf8");flag.replace(end)
if __name__=="__main__":main()
