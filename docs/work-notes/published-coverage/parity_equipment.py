"""Check every positive-weight loadout against the same departure stock and printed restrictions."""
import argparse
from collections import Counter
from pathlib import Path

from library import CORE,write
from parity_inputs import WORK,subjects
from prepare import readzip
from gear import PRIMARY,attunement,item,occupied,package,weights
from dpr.resource_matrix.model import tier
from run_trial import digest


def audit(root,destination):
    rows=[];receipts=[];cases=Counter()
    for group in ("production","shelves"):
        roster=subjects(group)
        for lv in range(1,21):
            path=root/group/f"level-{lv}.json.gz"
            data=readzip(path);t=tier(lv);expected=[float(v) for v in weights(t)]
            if max(abs(x-y) for x,y in zip(expected,data["gearWeights"],strict=True))>1e-12:
                raise ValueError(("unequal equipment distribution",group,lv))
            count=0;checked=set()
            for key,windows in data["families"].items():
                s=roster.get(key.removesuffix(" [关联出版物]"))
                if not s or s.cls in CORE:continue
                if lv>s.limit:raise ValueError(("unpublished level",key,lv))
                for win,stocks in enumerate(windows):
                    for stock,draws in enumerate(stocks):
                        if abs(sum(weight for _,weight in draws)-1)>1e-7:raise ValueError(("career shares",key,lv))
                        budget=package(s.cls,lv,PRIMARY[stock])
                        for ids,weight in draws:
                            if weight<=0:raise ValueError(("zero-weight candidate",key,lv))
                            for idx in ids:
                                p=data["profiles"][idx];pub=p.get("publication",{});book=pub.get("equipment") or {}
                                stamp=idx,stock
                                count+=1
                                if stamp in checked:continue
                                checked.add(stamp)
                                held=set(p["gear"]);drop=book.get("drop")
                                if drop:
                                    if drop not in budget or item(drop)["rarity"]!=book["rarity"]:
                                        raise ValueError(("unfunded book substitution",key,lv,book,budget))
                                if held!=(set(budget)-({drop} if drop else set())):
                                    raise ValueError(("inconsistent external loot",key,lv,stock,held,budget,book))
                                receiver=book.get("holder",book.get("recipient","本人"))
                                pet=receiver in ("companion","hound","pet","Beast") or bool(book.get("toCompanion"))
                                if occupied(held)+int(bool(book.get("att")) and not pet)>attunement(s.cls,lv):
                                    raise ValueError(("attunement overflow",key,lv,book))
                                cases["all"]+=1
                                if book:
                                    if "Collar" in book["name"] and not pet:
                                        raise ValueError(("Beast-only item assigned to its owner",key,lv,book))
                                    cases["substitutions"]+=1
                                    rows.append((group,key,lv,t,PRIMARY[stock],p.get("mode",""),drop,book["name"],
                                                 book["rarity"],receiver,int(bool(book.get("att"))),weight))
            receipts.append((group,lv,t,len(data["families"]),count,len(checked),
                             *data["gearWeights"],digest(path),digest(root/group/"world.json.gz")))
    if len(receipts)!=40 or not cases["substitutions"]:raise ValueError(("incomplete equipment audit",cases))
    destination=destination.resolve();destination.mkdir(parents=True,exist_ok=True)
    write(destination/"parity-character-inputs.csv",
          ["人物组","等级","Tier","含对照身份数","正权重人选次数","配发与人物去重数",*PRIMARY,"人物SHA256","世界SHA256"],receipts)
    write(destination/"parity-equipment-replacements.csv",
          ["人物组","身份","等级","Tier","出发配发","预定构筑","换出物品","同书换入","稀有度","受益者","同调","该抽样组权重"],rows)
    print(len(receipts),"level/roster sets;",dict(cases),"distinct loaded participants and stock pairs",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=WORK);p.add_argument("--output",type=Path,default=WORK/"results")
    a=p.parse_args();audit(a.root,a.output)
