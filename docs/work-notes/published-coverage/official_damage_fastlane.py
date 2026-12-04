"""Prioritise non-Paladin actual levels using the exact same active job definitions."""
import argparse,json,os,subprocess,sys
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from official_damage import CACHE,DEFAULT_ARCHIVE,run_one,setup
ORDER=("ValorTurret","Monk","Druid","Rogue","EldritchKnight","Barbarian","Artificer","Sorcerer","Cleric","Wizard","Ranger","Fighter","Warlock","Bard")
def personal_first():
    script=str(Path(__file__).with_name("official_damage_personal.py"))
    levels=[str(n) for n in (*range(17,21),*range(5,11),*range(11,17))]
    classes=[c for c in ORDER if c not in ("ValorTurret","EldritchKnight")]+["Paladin"]
    subprocess.run([sys.executable,"-B","-X","utf8",script,"--classes",*classes,"--levels",*levels],check=True)
    subprocess.run([sys.executable,"-B","-X","utf8",script,"--all-subclasses","--classes",*ORDER,"Paladin","--levels",*levels],check=True)
def main():
    cli=argparse.ArgumentParser();cli.add_argument("--workers",type=int,default=2)
    cli.add_argument("--personal-first",action="store_true")
    args=cli.parse_args();common,dice,dc,_=setup()
    m=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if m["rules"]!=common or m["dice"]!=dice:raise RuntimeError("高阶工位的输入与主批不符")
    (CACHE/"fastlane-run.json").write_text(json.dumps(dict(pid=os.getpid(),workers=args.workers,rules=common,dice=dice)),encoding="utf8")
    tasks=[]
    # Maintain a four-tier reporting horizon. Let the main rolling queue keep
    # the low levels; close one whole high tier per short chassis early.
    for lo,hi in ((17,20),(11,16)):
        for c in ORDER:
            for lv in range(lo,hi+1):
                folder=CACHE/m["folders"][c]
                if (folder/f"{c}-{lv}-all.json").exists():continue
                tasks.append((c,lv,DEFAULT_ARCHIVE,True,dice,dc,folder))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        individual=pool.submit(personal_first) if args.personal_first else None
        jobs={pool.submit(run_one,t):t[:2] for t in tasks}
        for i,f in enumerate(as_completed(jobs),1):
            actual=f.result();print("其他职业高阶" if actual else "已由并行工位承接",i,len(tasks),*jobs[f],flush=True)
        if individual:individual.result()
if __name__=="__main__":main()

