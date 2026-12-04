"""Inspect current signed identity/levels. A completed class-level file must cover every booked lane."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
import argparse
import hashlib,os,sys
import json
import time
from extension_damage import WORK,code_stamp,revision,subjects,ident
from extension_damage_publish import accepted_folders,publish
from extension_damage_sources import book_cases
from official_damage_atomic import replace
from dpr.resource_matrix.model import TIER_LEVELS

def snapshot():
    from official_apothecary_dpr import relevant,file_for,edition
    src=[({p.name for p in path.glob("*-subject.json.gz")},test,method) for path,test,method in accepted_folders(revision())]
    classes=defaultdict(Counter);tiers=Counter();proofs=Counter();count=Counter();ss=subjects()
    for key,s in ss.items():
        levels=set()
        for lv in range(1,s.limit+1):
            name=ident(key)[:16]+f"-{lv}-subject.json.gz";book=book_cases(s);cells=len(book)*6
            count["required"]+=cells;classes[s.cls]["required"]+=cells
            for files,allowed,method in src:
                if name in files and (not allowed or allowed(s.cls,key,lv)):
                    if relevant(s.cls,lv) and not file_for(key,lv,'baseline').is_file():continue
                    levels.add(lv);count["reached"]+=cells;count["identityLevels"]+=1
                    classes[s.cls]["reached"]+=cells;proofs[method]+=1
                    for b in book:count[("original","related","selective")[b]]+=6
                    break
        for i,(a,b) in enumerate(TIER_LEVELS,1):
            if s.limit>=a and all(l in levels for l in range(a,min(s.limit,b)+1)):tiers[str(i)]+=len(book_cases(s))*6
    return dict(time=datetime.now(timezone.utc).isoformat(),rules=code_stamp(),optionalFormulaRules=edition(),counts=dict(count),stages=dict(tiers),scopedProofs=dict(proofs),
                classes={k:dict(v) for k,v in sorted(classes.items())})
def main():
    p=argparse.ArgumentParser();p.add_argument("--watch",action="store_true");p.add_argument("--publish-ready",action="store_true")
    o=p.parse_args();previous=None;last_export=0;existed=(WORK/"signed-progress.json")
    src=Path(__file__).parent
    version=lambda:hashlib.sha256(b'\0'.join((src/n).read_bytes() for n in ('extension_damage_audit_progress.py','extension_damage_publish.py','official_apothecary_dpr.py'))).digest()
    initial=version()
    while True:
        if o.watch and initial!=version():os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        result=snapshot();counts=result["counts"];now=counts.get("reached",0)
        if previous is not None and previous[0]!=result["rules"]:raise SystemExit("输入已变，请重新启动该口径的签收核对")
        if previous!=(result["rules"],now):
            with NamedTemporaryFile(dir=WORK,delete=False,mode="w",encoding="utf8") as f:
                f.write(json.dumps(result,ensure_ascii=False,indent=2)+"\n");temp=Path(f.name)
            replace(temp,existed)
            print(result["time"],now,"/",counts["required"],"阶段",result["stages"],flush=True)
            if o.publish_ready and now and (not last_export or now-last_export>=900 or now==counts["required"]):
                publish(partial=True);last_export=now
            previous=result["rules"],now
        if now==counts["required"] or not o.watch:return
        for _ in range(4):time.sleep(45)
if __name__=="__main__":main()
