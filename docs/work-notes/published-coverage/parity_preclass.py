"""Resolve published levels that explicitly use the entire parent sheet before the subclass starts."""
import json
from functools import cache
from collections import defaultdict
from library import HERE,TMP,CORE,catalogue,read,write,write_bytes
from prepare import readzip,evidence_identity,paid_baseline
from parity_inputs import WORK,GROUPS
from run_trial import digest


PATH=TMP/"parity-preclass/identities.json"


def build():
    from book_parents import register
    register();subjects=catalogue()[0]
    rates=defaultdict(set)
    for r in read(HERE/"setting-shares.csv.gz"):
        if float(r["场景内采用率"])>0:rates[r["人物"],int(r["等级"])].add(r["环境"])
    parents={r["受评身份与真实书架"]:r["使用同书目的本职对照"] for r in read(HERE/"matched-books.csv")}
    different={(r["座位或共享主体"].removeprefix("primary:"),int(r["等级"])) for r in read(HERE/"barbs-fixed-roster-levels.csv")
               if r["输入来源"]=="production" and r["座位或共享主体"].startswith("primary:") and float(r["同一选卡位置实值差异"])>0}
    aliases=[];cells=[];ledger=[]
    for group in GROUPS:
        for lv in (1,2):
            file=WORK/group/f"level-{lv}.json.gz";families=readzip(file)["families"];fingerprint=digest(file)
            for k,family in sorted(families.items()):
                who=evidence_identity(k);s=subjects.get(who)
                if not s or s.cls not in CORE or k in CORE:continue
                # These are the two explicit pre-subclass inheritance paths of
                # the publisher's normal card builder. Keep its named exceptions.
                proxy=k==paid_baseline(s.cls)
                if not proxy and ((s.base and s.group!="同书本职配对对照") or
                       s.source=="UARanger" and any(g<3 and "feature" not in f["name"].lower() for g,f in s.features)):continue
                choices=(paid_baseline(s.cls),s.cls)
                actual=next((q for q in choices if q in families and family==families[q]),None)
                if actual is None:continue
                environments={"standard",*rates[who,lv]}
                if group=="shelves":
                    for borrower,p in parents.items():
                        if p==k:environments.update(rates[evidence_identity(borrower),lv])
                # The Bard's explicitly funded pre-class family is already
                # distinct from the archived plain Bard used as the fourth seat.
                needs=(s.cls,lv) in different
                aliases.append([group,lv,k,s.cls,actual])
                for env in sorted(environments):
                    ledger.append((group,env,lv,k,s.cls,actual,needs,fingerprint))
                    if needs:cells.append([group,env,lv,k,s.cls])
    PATH.parent.mkdir(parents=True,exist_ok=True)
    write_bytes(PATH,json.dumps({"aliases":aliases,"cells":cells},ensure_ascii=False,sort_keys=True).encode())
    write(WORK/"results/parity-before-subclass.csv.gz",["人物组","环境","等级","身份","实际本职","原编制所用人物","现行本职有实值差异","原备卡SHA256"],ledger)
    print(len(aliases),"full-sheet inheritances;",len(cells),"corrected identities and environments;",
          len({(e,l,c) for g,e,l,k,c in cells}),"distinct class-level environments",flush=True)


@cache
def inherited():
    p=PATH if PATH.exists() else HERE/"parity-before-subclass.csv.gz"
    if p==PATH:return {(lv,k):cls for _,lv,k,cls,_ in json.loads(p.read_text("utf8"))["aliases"]}
    return {(int(r["等级"]),r["身份"]):r["实际本职"] for r in read(p)}


if __name__=="__main__":build()
