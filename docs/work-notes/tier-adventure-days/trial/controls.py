"""同一批骰、同一已选分工，单独改变出版物规定的关键条件。"""
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from calculate import HERE,CACHE,CLASSES,SUBS,SUBJECTS,SHELLS,csv_out,name
from run import run

def main():
    keys=sorted(CLASSES)+[k for k in SUBJECTS if k in SUBS and
            (SUBS[k].short in ("Twilight","War","Life","Eldritch Knight","Battle Master","Bladesinger","Artillerist","Chronurgy","Banneret"))]
    presets=((19,15,"center"),(19,15,"bookFive"),(20,19,"center"),(20,19,"rodTwo"),
             (20,19,"beforeDawn"),(20,19,"secretLow"),(20,19,"secretHigh"))
    def one(case):
        lv,day,condition=case;tag=f"final/control-{lv}-{condition}"
        args=Namespace(run=tag,levels=[lv],workers=1,n=2048,screen=160,seed=567833,train=290117,
                       condition=condition,policies="final/measured",keys="|".join(keys),days=str(day))
        run(args)
        rec=json.loads(gzip.decompress((CACHE/tag/f"level-{lv}.json.gz").read_bytes()))
        return [(lv,condition,r) for r in rec["rows"]]
    with ThreadPoolExecutor(max_workers=3) as pool:
        groups=list(pool.map(one,presets))
    flat=[(lv,mode,r) for group in groups for lv,mode,r in group]
    standard={(lv,r["key"],r["shell"]):r for lv,m,r in flat if m=="center"}
    out=[]
    for lv,mode,r in flat:
        before=standard[lv,r["key"],r["shell"]]
        if mode=="beforeDawn":assert r["means"][0]==r["means"][12]==0
        if mode=="rodTwo" and r["shell"]==0 and r["key"]=="Ref":assert r["means"][10]<=2
        out.append([lv,r["key"],SHELLS[r["shell"]],mode,2048,r["policy"],100*r["means"][0],100*before["means"][0],
                    100*(r["means"][0]-before["means"][0]),100*r["gain"],r["means"][10],r["means"][11],r["means"][12]])
    csv_out("book-controls.csv",["等级","身份","队伍","条件","同一批试验数","中心分工","整队交付%","该批普通四人中心%","同队差pp","相对同条件替补pp","拆除均数","到门槛率","放逐率"],out)
    print(len(out),"个具名场景对照。")
if __name__=="__main__":main()
