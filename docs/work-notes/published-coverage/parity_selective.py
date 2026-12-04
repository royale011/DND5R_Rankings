"""Replay the single paid Valda replacement alongside the two ordinary career choices."""
import argparse
from collections import Counter,defaultdict
from functools import cache
from pathlib import Path
from statistics import mean

from library import HERE,TMP,CORE,read,write,write_bytes
from prepare import readzip,writezip
from parity_inputs import WORK
from valda_selective import KEY, FULL, SELECT, WORK as LAST


def prepare(root):
    from setting_damage import compact_cards
    from copy import deepcopy
    from valda_selective import readobj
    schedules=readobj(LAST/"schedules.json");target=root/"selective"
    target.mkdir(parents=True,exist_ok=True)
    world=readzip(root/"production/world.json.gz")
    world["publishedTables"][SELECT]=deepcopy(world["publishedTables"][KEY])
    writezip(target/"world.json.gz",world)
    write_bytes(target/"targets.json",(root/"production/targets.json").read_bytes())
    rows=[]
    for lv in range(1,21):
        p=root/"production"/f"level-{lv}.json.gz"
        data=compact_cards(p,["Ref",*CORE,KEY])
        fam=deepcopy(data["families"][KEY]);mapping={}
        old=set(schedules[str(lv)]["same"]["actual"])
        desired=set(schedules[str(lv)]["selective"]["actual"])
        drop,add=old-desired,desired-old
        if len(drop)!=len(add) or len(add)>1:raise ValueError(("single-spell career",lv,drop,add))
        for stocks in fam:
            for draw in stocks:
                for entry in draw:
                    indices=entry[0]
                    for j,i in enumerate(indices):
                        if i not in mapping:
                            card=deepcopy(data["profiles"][i]);pub=card["publication"]
                            if drop:
                                lost=next(iter(drop));new=next(iter(add))
                                if lost not in card["releasable"] or lost not in card["known"]:
                                    raise ValueError(("paid spell not on current card",lv,card["mode"],lost))
                                for field in ("known","releasable"):
                                    card[field]=[new if n==lost else n for n in card[field]]
                                pub["innateKnown"]=[new if n==lost else n for n in pub["innateKnown"]]
                            mapping[i]=len(data["profiles"]);data["profiles"].append(card)
                        indices[j]=mapping[i]
        data["families"][SELECT]=fam
        writezip(target/f"level-{lv}.json.gz",data)
        rows.append((lv," / ".join(sorted(drop))," / ".join(sorted(add)),len(mapping)))
    write((root/"results"/"selective-parity-preparations.csv").resolve(),["等级","换出","换入","固定卡去重数"],rows)


def controls(root,levels):
    import legacy_checks as lc
    import characters
    from parity_controls import ward_engine
    from parity_probe_cards import install
    from valda_selective import readobj
    schedules=readobj(LAST/"schedules.json")
    install()
    initial=characters.PublishedCard.sheet_data.fget
    @cache
    def chosen(card):
        data=initial(card)
        if card.key!=KEY:return data
        return (tuple(schedules[str(card.lv)]["selective"]["actual"]), *data[1:])
    characters.PublishedCard.sheet_data=property(chosen)
    lc.CORE=();lc.SHARES={};lc.paired_shelves=lambda s:(True,) if s else (False,)
    lc.LEG=ward_engine(root)
    for lv in levels:
        args=(lv,[KEY],root/"selective")
        lc.runlevel(args);lc.guardlevel(args)


def score(root,dpr_file,folder):
    from model_scores import bunch, perlevel, source_dpr, harm_cases, base_cap, project, CN, LANES, TIER_LEVELS, tier, FIELD
    from parity_score_inputs import expansion_lanes
    from parity_obligations import label,source_manifest
    from parity_controls import residual_controls
    from run_trial import digest
    from settings import fraction
    import json
    raw=expansion_lanes(dpr_file);signed=source_dpr(release=folder)
    scenes=json.loads((HERE.parent/"tier-adventure-days/cards.json").read_text("utf8"))["cards"]
    scale={int(r["Tier"]):tuple(float(r[k]) for k in ("净增中心pp","档序中心","每pp斜率")) for r in read(FIELD/"conversion.csv")}
    layers=defaultdict(list);receipts=[]
    residual=residual_controls(source_manifest(TMP/"parity-residual"))
    for lv in range(1,21):
        if fraction(KEY,lv):raise ValueError("the selective career now needs a local environment")
        tag=tier(lv);primary=root/"production";other=root/"selective"
        current=primary/"batches"/label(root,"production")
        days,fields=bunch(current,"standard",lv)
        extra,field=bunch(other/"batches"/label(root,"selective"),"standard",lv)
        for i in (0,1):
            for (k,day,sh),v in extra[i].items():
                if k==SELECT:days[i][KEY,day,sh]=v
        for (k,idx,sub,locked),v in field.items():
            if k==SELECT:fields[KEY,idx,sub,locked]=v
        legacy=readzip(primary/"legacy"/f"level-{lv}.json.gz")
        receipt=residual.get(("selective",lv,SELECT))
        if receipt:
            p=json.loads(receipt.with_name(f"level-{lv}.receipt.json").read_text("utf8"))
            candidate=readzip(receipt)
            if digest(receipt)!=p["result"] or any(candidate[z]!=legacy[z] for z in ("Ref",*CORE)):
                raise ValueError(("selective controlled comparison",lv))
            legacy[KEY]=candidate[SELECT]
        else:legacy[KEY]=readzip(other/"legacy"/f"level-{lv}.json.gz")[FULL]
        hp=harm_cases(current,lv,signed,expansion=raw)
        for lane in LANES:hp[KEY,lane]=raw[SELECT,lv,CN[lane]]
        measured=perlevel(KEY,lv,legacy,days,fields,hp,scenes,current_peers=True)
        seats=tuple(sum(v[i] for v in measured["parts"].values()) for i in (0,1))
        layers[tag].append((seats,measured["gates"]))
        receipts.extend((lv,tag,group,*v) for group,v in measured["parts"].items())
    main={(r["身份"],int(r["Tier"])):r for r in read(folder/"scores.csv")}
    cols=list(next(iter(read(HERE/"valda-selective-scores.csv"))));out=[]
    for t,ls in sorted(layers.items()):
        for k,mode in ((KEY,"same"),(FULL,"full")):
            entry=main[k,t];net=float(entry["最终扩展净增pp"])
            uncapped=project(net,scale[t],entry["资格上限"])[0]
            out.append((k,t,entry["综合定档分"],entry["综合档"],mode,len(ls),net,entry["混合队净增pp"],entry["诗人队净增pp"],entry["资格上限"],entry["高档见证"],uncapped))
        v=tuple(map(mean,zip(*(s for s,_ in ls))))
        gates=Counter(n for _,labels in ls for n in labels);labels=sorted(n for n,c in gates.items() if c>len(ls)/2)
        cap=base_cap(labels);raw_score,score,rank=project(mean(v),scale[t],cap)
        out.append((SELECT,t,score,rank,"selective",len(ls),mean(v),*v,cap," / ".join(labels),raw_score))
    write(folder/"valda-selective-scores.csv",cols,out)
    write(folder/"selective-parity-components.csv",["等级","Tier","模块","混合贡献pp","诗人贡献pp"],receipts)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("step",choices=("prepare","controls","score"))
    p.add_argument("--root",type=Path,default=WORK);p.add_argument("--output",type=Path,default=WORK/"results")
    p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    p.add_argument("--dpr",type=Path,default=HERE/"extension-damage-levels.csv.gz")
    a=p.parse_args()
    if a.step=="prepare":prepare(a.root)
    elif a.step=="controls":controls(a.root,a.levels)
    else:score(a.root,a.dpr,a.output.resolve())
