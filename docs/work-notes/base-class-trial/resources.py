"""规则资源清册。全文筛查只负责找候选，资格和有效收益由具名路线核对。"""
import argparse
import re
from collections import Counter
from common import *


def feature_id(raw):
    n,c,base,level,*src=raw.split("|")
    return (n,int(level),(src[0] if src and src[0] else base or "PHB"))


def features():
    rows=[]; options=[]; prog=[]
    for cls,cn in CLASSES.items():
        source=book(cls);path=f"class/class-{cls.lower()}.json";d=js(path);c=chassis(cls)
        origin=cnpage(cls)
        assert (ROOT/origin).is_file()
        translations={(r.get("ENG_name"),r["level"],r["source"]):r["name"] for r in js(path,True).get("classFeature",[]) if r.get("classSource")==source}
        obj={(r["name"],r["level"],r["source"]):r for r in d["classFeature"] if r.get("classSource")==source}
        spellings={(name.casefold(),lv,src):key for key in obj for name,lv,src in [key]}
        parents={}
        for ref in c["classFeatures"]:
            key=feature_id(ref if isinstance(ref,str) else ref["classFeature"])
            key=spellings[key[0].casefold(),key[1],key[2]]
            parents[key]="职业表"
        for (name,lv,src),r in obj.items():
            for node in walk(r.get("entries",[])):
                if node.get("type")=="refClassFeature":
                    key=feature_id(node["classFeature"])
                    match=spellings.get((key[0].casefold(),key[1],key[2]))
                    if match:parents.setdefault(match,name)
        for key,r in sorted(obj.items(),key=lambda it:(it[0][1],it[0][0])):
            name,lv,src=key
            if src!=source and not key in parents:continue
            status=("指定子职才可替换" if name=="Pet Specialization" else "替换原始学识" if name=="Totems" else
                    "无子职，节点不领能力" if "subclass" in name.lower() else "可分配构筑位" if name in ("Ability Score Improvement","Epic Boon") else
                    "子选项／正文" if parents.get(key)!="职业表" else "本职资源")
            txt=stable(r.get("entries",[]))
            tags=[v for pattern,v in ((r'Bonus Action','附赠动作'),(r'Reaction','反应'),(r'Magic\|XPHB|Magic action','魔法动作'),
                  (r'Long Rest','长休'),(r'Short Rest','短休'),(r'[Cc]oncentrat','专注'),(r'saving throw','豁免'),(r'ability check','属性检定'),
                  (r'spell slot','法术位'),(r'[Aa]ttun','同调'),(r'[Ii]nitiative','先攻')) if re.search(pattern,txt)]
            rows.append([cn,lv,translations.get(key,name),name,src,r.get("page",""),status,parents.get(key,"职业正文附项"),"／".join(tags),path,digest(r)])
            if name=="Replicate Magic Item":
                for block in walk(r["entries"]):
                    if block.get("type")=="table":
                        for line in block["rows"]:options.append([cn,block["caption"],clean(line[0]),"同调 "+str(line[1]),src,path])
        for lv in LEVELS:
            fields={}
            slots=[]
            for t in c["classTableGroups"]:
                if "rowsSpellProgression" in t:slots=t["rowsSpellProgression"][lv-1]
                elif len(t.get("rows",[]))==20:
                    for col,val in zip(t["colLabels"],t["rows"][lv-1]):
                        title=clean(col)
                        if "filter" in col:title=col.split("|")[0].replace("{@filter ","")
                        if isinstance(val,dict):
                            if "toRoll" in val:val="+".join(f"{d['number']}d{d['faces']}" for d in val["toRoll"])
                            else:val=val.get("value",val)
                        fields[title]=val
            prog.append([cn,lv,tier(lv),pb(lv),c.get("preparedSpellsProgression",[""]*20)[lv-1],
                         "/".join(map(str,slots)),stable(fields),3+sum(cls=="Artificer" and lv>=x for x in (10,14,18))])
    for obj in js("optionalfeatures.json")["optionalfeature"]:
        types=obj.get("featureType",[])
        if not set(types)&{"MM","EI","MV:B","AS"}:continue
        who="术士" if "MM" in types else "魔契师" if "EI" in types else "战士（子职／其他准入）"
        state="职业选择" if obj["source"]=="XPHB" and who in ("术士","魔契师") else "另验版本、先决及子职"
        options.append([who,"／".join(types),obj["name"],state+" "+stable(obj.get("prerequisite",[])),obj["source"],"optionalfeatures.json"])
    for obj in js("items-base.json")["itemMastery"]:
        options.append(["取得对应精通者","武器精通",obj["name"],"须具有相应武器熟练并选择该武器",obj["source"],"items-base.json"])
    for obj in js("feats.json")["feat"]:
        if obj.get("category")=="FS":
            options.append(["有战斗风格资格者","战斗风格",obj["name"],stable(obj.get("prerequisite",[])),obj["source"],"feats.json"])
    return rows,prog,options


def spell_index():
    access=[];refs=js("spells/sources.json");entries=[]
    for src,file in js("spells/index.json").items():
        for r in js("spells/"+file)["spell"]:
            if r["source"]!=src:continue
            entries.append((r,file))
    selected={}
    for r,file in entries:
        for kind in ("class","classVariant"):
            for rec in refs.get(r["source"],{}).get(r["name"],{}).get(kind,[]):
                cls=rec["name"]
                if cls not in CLASSES or rec.get("source")!=book(cls):continue
                selected.setdefault((cls,r["name"]),[]).append((r,file,kind))
    for (cls,name),records in sorted(selected.items()):
        latest=any(r["source"]=="XPHB" for r,file,k in records)
        seen=set()
        for r,file,kind in records:
            src=r["source"]
            if (src,kind) in seen:continue
            seen.add((src,kind))
            scope=("旧版同名／再版核对" if r.get("reprintedAs") or (latest and src!="XPHB") else
                   "可选扩表" if kind=="classVariant" else "设定许可" if src in ("EGW","AI","SCC","GGR","AitFR-AVT") else "法表入口")
            times="／".join(str(t["number"])+" "+t["unit"] for t in r.get("time",[]))
            comp=r.get("components",{});mat=comp.get("m",{})
            access.append([CLASSES[cls],name,src,r["level"],r.get("school",""),scope,kind,times,
                           any(v.get("concentration",False) for v in r.get("duration",[])),bool(r.get("meta",{}).get("ritual")),
                           mat.get("cost",0) if isinstance(mat,dict) else 0,mat.get("consume",False) if isinstance(mat,dict) else False,
                           r.get("page",""),"spells/"+file])
    return access


TAGS={
"伤害／命中":r"damage|attack roll|bonusweapon","自身防御":r"armor class|saving throw|resistance|immunity|temporary hit|hit point",
"救援":r"regain.{0,20}hit point|restore.{0,25}hit point|reviv|resurrect|stabiliz|heal",
"控场":r"restrained|incapacitated|stunned|speed.{0,15}(reduc|0)|difficult terrain|wall of|hold person|web\|",
"反制":r"dispel|counterspell|concentration|absorp|nullif","队友支援":r"ally|allies|another creature|spell stor|bless\|",
"移动":r"speed|teleport|flying|flight|movement|dimension door","情报":r"detect|perception|investigation|scry|divination|clairvoy",
"社交":r"persuasion|deception|charm|language|tongues|influence","操作":r"stealth|sleight|lock|thieves|invisible|climb",
"补给":r"craft|food|water|contain|ration|repair|suppl","战役许可":r"plane|portal|wish\||dead\||teleport|sending\|",
"资源引擎":r"charge|spell slot|without expending|without using|store.{0,20}spell|attunement"}


def item_index():
    retained=[]
    for filename,key in (("items.json","item"),("magicvariants.json","magicvariant"),("items-base.json","baseitem")):
        for obj in js(filename)[key]:
            r={**obj,**obj.get("inherits",{})}
            src=r.get("source","");rar=r.get("rarity","")
            kind=r.get("type","").split("|")[0]
            raw=stable(r)
            tags=[k for k,pattern in TAGS.items() if re.search(pattern,raw,re.I)]
            status=("模板，需实体与法术" if key=="magicvariant" else "继承对象，需展开原文" if r.get("_copy") else
                    "再版／保留历史证据" if r.get("reprintedAs") else "魔法稀有度未定，保留待核" if rar.startswith("unknown") else "普通装备／组" if rar in ("","none") and not r.get("wondrous") else
                    "有候选信号，需逐条核实" if tags else "未命中规则词，保留待核")
            retained.append([key,obj["name"],src,rar,kind,stable(r.get("reqAttune",False)),stable(r.get("reqAttuneTags",[])),
                             r.get("charges",""),r.get("recharge",""),"／".join(tags),status,str(r.get("page","")),filename,digest(obj)])
    return retained


def feat_index():
    return [[r["name"],r["source"],r.get("category",""),stable(r.get("prerequisite",[])),stable(r.get("additionalSpells",[])),
             "旧版指向" if r.get("reprintedAs") else "需实际花费名额／合法来源",digest(r)] for r in js("feats.json")["feat"]]


def budgets():
    rows=table("xdmg","Magic Items Awarded by Level")[:4]
    starts=table("xphb","Starting Equipment at Higher Levels")
    total=[0]*5;out=[]
    for t,(r,h) in enumerate(zip(rows,starts),1):
        gains=list(map(int,r[1:6]));total=[x+y for x,y in zip(total,gains)]
        personal=[0]*5
        for n,rary in re.findall(r"(\d+) \{@filter (Common|Uncommon|Rare|Very Rare|Legendary)\|",h[2],re.I):
            personal[("common","uncommon","rare","very rare","legendary").index(rary.lower())]=int(n)
        out.append([t,r[0],*gains,sum(gains),*total,*[str(F(x,4)) for x in total],h[0],*personal])
    assert sum(sum(map(int,r[1:6])) for r in rows)==100
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("--check",action="store_true");args=cli.parse_args()
    f,p,o=features()
    for name,h,rs in [
        ("features.csv","职业 等级 名称 EN 来源 页 资格 所属 原文检索信号 文件 SHA256",f),
        ("progression.csv","职业 等级 Tier PB 普通准备名额 常规各环位 原职业表各栏 个人同调上限",p),
        ("choices.csv","可选者 类别 名称 条件 来源 文件",o),
        ("spells.csv","职业 法术 来源 环阶 学派 资格 分类 施法时长 专注 仪式 材料CP 消耗材料 页 文件",spell_index()),
        ("feats.csv","名称 来源 类别 先决 额外法术 资格 SHA256",feat_index()),
        ("items-screen.csv","对象类 名称 来源 稀有度 类型 同调条文 同调标签 充能 恢复 候选分项 筛查状态 页 文件 SHA256",item_index()),
        ("loot.csv","Tier 队伍等级 本阶普通 本阶非普通 本阶珍稀 本阶极珍稀 本阶传说 本阶合计 累计普通 累计非普通 累计珍稀 累计极珍稀 累计传说 四人均分普通 四人均分非普通 四人均分珍稀 四人均分极珍稀 四人均分传说 起始等级 开卡普通 开卡非普通 开卡珍稀 开卡极珍稀 开卡传说",budgets())]:
        publish(name,h.split(),rs,args.check)
