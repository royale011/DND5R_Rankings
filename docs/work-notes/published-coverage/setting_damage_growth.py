"""Re-run the signed regional damage windows only where a corrected career card is used."""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
from collections import defaultdict

from library import HERE,TMP,read,write,write_bytes
from setting_damage import CORE,WORK,RUNNER,SEEDS,compact_cards,dump,obj
from setting_damage_results import stamp,export,check

AUDIT=TMP/"setting-damage-growth"
OLD=AUDIT/"before"
CHANGED=TMP/"spell-growth"
MOCK=AUDIT/"replica"
COPIED_RUNNER=MOCK/"docs/work-notes/published-coverage"/RUNNER.name
TEMP_ROOT=MOCK/"tmp/published-coverage"
LOCAL=TEMP_ROOT/"setting-damage"
SOURCES=("book-amendments","shelves","production","spell-growth")
OUTPUTS=("setting-damage-inputs.csv","setting-damage-raw.csv.gz","setting-damage-seat-bridge.csv.gz","setting-damage-tier-diagnostic.csv","setting-damage-weighted-deltas.csv","setting-damage-execution-signatures.csv","setting-damage-opportunity-priors.csv.gz")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive():
    """Run once before taking the first growth correction. Originals are witnesses."""
    if (OLD/"sealed.json").exists():
        for name,expected in obj(OLD/"sealed.json").items():
            assert digest(OLD/name)==expected,name
        return
    if (HERE/"setting-damage-growth-inputs.csv").exists():raise ValueError("A pre-correction witness is needed for this comparison")
    OLD.mkdir(parents=True,exist_ok=True)
    for n in OUTPUTS:shutil.copyfile(HERE/n,OLD/n)
    for name in ("roster.json","panels.json"):shutil.copyfile(WORK/name,OLD/name)
    for lv in range(1,21):
        for label,source in ((f"cards-{lv}.json.gz",WORK/f"cards-{lv}.json.gz"),
                             (f"sample-{lv}.json.gz",WORK/"samples"/f"level-{lv}.json.gz")):
            shutil.copyfile(source,OLD/label)
    sigs={p.name:digest(p) for p in OLD.iterdir() if p.is_file()}
    dump(OLD/"sealed.json",sigs)


def full_card_signature(table,key):
    """Compare actual profile objects and probabilities, not private integer indices."""
    f=table["families"][key]
    return [[[[[table["profiles"][i] for i in ids],w] for ids,w in draw] for draw in stocks] for stocks in f]


def intersection():
    selected=obj(CHANGED/"selection.json")
    original={(int(r["等级"]),r["身份"]):r for r in read(OLD/"setting-damage-inputs.csv")}
    return {lv:sorted(k for k in selected[str(lv)] if (lv,k) in original) for lv in range(1,21)},original


def prepare():
    archive()
    chosen,witness=intersection()
    tables=obj(OLD/"roster.json")
    assert all(not set(keys)&{"Ref",*CORE} for keys in chosen.values())
    local_roster={};inputs=[];plans={};source_sha=digest(CHANGED/"selection.json")
    COPIED_RUNNER.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(RUNNER,COPIED_RUNNER)
    assert digest(COPIED_RUNNER)==digest(RUNNER)
    LOCAL.mkdir(exist_ok=True,parents=True);(LOCAL/"samples").mkdir(exist_ok=True)
    shutil.copytree(WORK/"runtime",LOCAL/"runtime",dirs_exist_ok=True)
    shutil.copyfile(OLD/"panels.json",LOCAL/"panels.json")
    worlds=[TMP/group/"world.json.gz" for group in SOURCES if group!="spell-growth" or any(chosen.values())]
    for source in worlds:
        assert digest(source)==digest(TMP/"production/world.json.gz")
        target=TEMP_ROOT/source.parent.name/source.name;target.parent.mkdir(exist_ok=True);shutil.copyfile(source,target)
    for lv,keys in chosen.items():
        if not keys:continue
        path=CHANGED/f"level-{lv}.json.gz";after=compact_cards(path,keys)
        old=obj(OLD/f"cards-{lv}.json.gz");updated=set();affected=set()
        for k in keys:
            group=witness[lv,k]["人物卡签出目录"]
            prior=full_card_signature(old[group],k);lawful=full_card_signature(after,k)
            if prior!=lawful:updated.add(k)
            # The signed experiment uses the zero-external-equipment column, with
            # briefing windows 0, 1 and 3. Check each of these specific draw tables.
            if any(prior[w][0]!=lawful[w][0] for w in (0,1,3)):affected.add(k)
            oldset=set().union(*(set(p["known"]) for p in (r for ids,_ in prior[0][0] for r in ids)))
            newset=set().union(*(set(p["known"]) for p in (r for ids,_ in lawful[0][0] for r in ids)))
            areas=[environ.split("/")[1] for environ,chars in tables.items() if environ.startswith(str(lv)+"/") and k in chars]
            inputs.append((lv,k,group,witness[lv,k]["原始等级文件SHA256"],digest(path)," | ".join(sorted(areas)),int(k in updated),int(k in affected)," | ".join(sorted(oldset-newset))," | ".join(sorted(newset-oldset)),source_sha))
        # All selected identities get their verified dated source, including a
        # rule change outside the acquisition columns used by this experiment.
        group_keys=defaultdict(set)
        for (l,k),r in witness.items():
            if l==lv:group_keys["spell-growth" if k in keys else r["人物卡签出目录"]].add(k)
        final={store:compact_cards(TMP/store/f"level-{lv}.json.gz",group_keys[store]) for store in SOURCES if group_keys[store]}
        dump(AUDIT/f"merged-cards-{lv}.json.gz",final)
        if affected:
            # Ref and Bard are not extra evaluated careers. They are independent
            # witnesses for both full party shells on exactly the original seeds.
            for region,chars in tables.items():
                if region.startswith(str(lv)+"/") and (members:=set(chars)&affected):
                    local_roster[region]={k:v for k,v in chars.items() if k in members or k in ("Ref","Bard")}
            dump(LOCAL/f"cards-{lv}.json.gz",{group:table for group,table in final.items()})
        plans[str(lv)]={"selected":keys,"inRole":sorted(affected),"fullChanged":sorted(updated)}
    dump(LOCAL/"roster.json",local_roster);dump(AUDIT/"plan.json",plans)
    dump(AUDIT/"source.json",{"selection":source_sha,"world":digest(TMP/"production/world.json.gz")})
    write(AUDIT/"accepted.csv",["等级","身份","先前人物卡来源","先前等级文件SHA256","修订等级文件SHA256","区域","完整人物卡改变","本次抽取档实际改变","退出原已知","进入新已知","修订名单SHA256"],inputs)
    print(sum(map(len,chosen.values())),"selected measured identity/levels;",len(local_roster),"regional replays",flush=True)


def trial():
    plans=obj(AUDIT/"plan.json")
    for l,plan in plans.items():
        if plan["inRole"]:
            subprocess.run(["node",str(COPIED_RUNNER),l,"128",*map(str,SEEDS)],check=True)
    print("paired local and generic runs finished",flush=True)


def apply():
    certified=obj(AUDIT/"source.json")
    assert digest(CHANGED/"selection.json")==certified["selection"],"the published input selection changed"
    plans=obj(AUDIT/"plan.json");roster=obj(LOCAL/"roster.json");checked=[];touch=set()
    old_inputs=list(read(OLD/"setting-damage-inputs.csv"))
    accepted=list(read(AUDIT/"accepted.csv"))
    assert all(digest(CHANGED/f"level-{x['等级']}.json.gz")==x["修订等级文件SHA256"] for x in accepted)
    for lv_s,plan in plans.items():
        lv=int(lv_s);old=obj(OLD/f"sample-{lv}.json.gz")
        assert old["seeds"]==list(SEEDS) and old["n"]==128 and old["runner"]==digest(RUNNER)
        if plan["inRole"]:
            replay=obj(LOCAL/"samples"/f"level-{lv}.json.gz")
            assert replay["seeds"]==old["seeds"] and replay["n"]==old["n"] and replay["runner"]==old["runner"]
            for env,records in replay["regions"].items():
                expected=roster[f"{lv}/{env}"];assert set(records)==set(expected)
                for k,rows in records.items():
                    prior=old["regions"][env][k];assert len(rows)==len(prior)==8
                    if k in ("Ref","Bard"):
                        assert rows==prior,("fixed four-seat control drift",lv,env,k)
                    else:
                        assert k in plan["inRole"]
                        for w,(a,b) in enumerate(zip(prior,rows,strict=True)):
                            touch.add((k,lv,env,w))
                            changed=sum(x!=y for xx,yy in zip(a,b) for xm,ym in zip(xx,yy) for x,y in zip(xm,ym))
                            checked.append((k,lv,env,w,changed,8))
                        old["regions"][env][k]=rows
        final=AUDIT/f"merged-cards-{lv}.json.gz"
        checked_cards=digest(final)
        write_bytes(WORK/f"cards-{lv}.json.gz",final.read_bytes())
        old["stamp"]=stamp(lv)
        assert old["stamp"][2]==checked_cards
        dump(WORK/"samples"/f"level-{lv}.json.gz",old)
    lookup={(q["等级"],q["身份"]):q for q in accepted}
    for r in old_inputs:
        if change:=lookup.get((r["等级"],r["身份"])):
            r["人物卡签出目录"]="spell-growth";r["原始等级文件SHA256"]=change["修订等级文件SHA256"]
    old_inputs.sort(key=lambda r:(int(r["等级"]),SOURCES.index(r["人物卡签出目录"]),r["身份"]))
    header=list(old_inputs[0]);write("setting-damage-inputs.csv",header,([r[h] for h in header] for r in old_inputs))
    write_bytes(HERE/"setting-damage-growth-inputs.csv",(AUDIT/"accepted.csv").read_bytes())
    write("setting-damage-growth-replay.csv",["身份","等级","环境","窗口","变化的四人队确认格","确认格总数"],checked)
    args=argparse.Namespace(levels=list(range(1,21)));export(args);check(args)
    summary=[]
    for name in ("setting-damage-raw.csv.gz","setting-damage-seat-bridge.csv.gz"):
        kept=rerun=differences=0
        for left,right in zip(read(OLD/name),read(HERE/name),strict=True):
            key=lambda v:(v["身份"],int(v["等级"]),v["环境"],int(v["窗口"]))
            assert key(left)==key(right)
            if key(left) in touch:
                rerun+=1;differences+=int(left!=right)
            else:
                assert left==right,("unrelated row changed",name,key(left));kept+=1
        summary.append((name,kept+rerun,rerun,kept,differences,digest(OLD/name),digest(HERE/name)))
    assert digest(OLD/"setting-damage-opportunity-priors.csv.gz")==digest(HERE/"setting-damage-opportunity-priors.csv.gz")
    write("setting-damage-growth-verification.csv",["输出","总行数","复测行数","与旧值逐列相同的未触及行","实际改变的行数","原SHA256","新SHA256"],summary)
    print(summary,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=("prepare","trial","apply"))
    a=p.parse_args();{"prepare":prepare,"trial":trial,"apply":apply}[a.step]()
