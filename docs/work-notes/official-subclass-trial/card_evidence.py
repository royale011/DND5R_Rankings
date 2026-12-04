"""固定成长卡与取得门槛。普通名额、常备、免槽、仅扩表及书中法术分别导出。"""
import csv,gzip,io,json
from sourcebook import *
from actor import Subject,available_cards,investment_choices,planned_replacements,SCHOOL,acquired_book
from registry import MODES,THIRDS,SAVANTS,NOTES,RULES
from trial import career_weights
from panels import WINDOWS
from common import LEVELS,publish
from cards import Card,native

def option_nodes(x,trail=""):
    if isinstance(x,dict):
        for k,v in x.items():
            if k in ("choose","all"):yield trail,k,v
            else:yield from option_nodes(v,trail+"/"+str(k))
    elif isinstance(x,list):
        for v in x:yield from option_nodes(v,trail)

def export():
    src=[];choices=[];trace=[]
    for key,s in SUBS.items():
        noted={n for n,_ in NOTES[key]}
        for lv,r in s.features:
            n=r["name"];ops=[op for f,op,_,_,_ in RULES[key] if f==n]
            if ops:
                strategy="共同题或具名条件" if any(x!="case" for x in ops) else "具名条件／支付说明"
            elif n in noted:strategy="规则限制单列"
            elif n==s.name or n==s.short:strategy="子职入口"
            elif "additionalSpells" in s.record and (" Spells" in n or n.endswith("Magic") or "Savant" in n):strategy="取得法术，按对应来源和卡检查"
            else:strategy="原文登记；仅对实际进入本批题面的效果取值"
            trace.append([key,lv,n,feature_name(s,r,lv),strategy," / ".join(ops)])
        for i,g in enumerate(groups(s)):
            for path,kind,choice in option_nodes(g):
                choices.append([key,i,g.get("name",""),path,kind,stable(choice)])
        for lv in LEVELS:
            for var,prob in career_weights(key,lv):
                for b,g in enumerate(groups(s)):
                    for mode in MODES[key]:
                        for keep,share in investment_choices(key):
                            c=Subject(s.cls,lv,key=key,branch=b,mode=mode,variant=var,invest=keep)
                            a,f,x,book=c.extra
                            old=Card(s.cls,lv,variant=var)
                            if c.cls=="Wizard" and s.short in SCHOOL and lv>=3:
                                needed=2+sum(lv>=i for i in range(5,18,2))
                                if len(book)!=needed:raise ValueError((key,lv,"学派入书配额"))
                            if key in THIRDS and lv>=3:
                                expected=s.record["subclassTableGroups"][0]["rows"][lv-1][0]
                                if len(c.known)!=expected or any(SPELL[n]["level"]>c.rank for n in c.known):raise ValueError((key,lv,"三分之一施法"))
                            elif len(c.known)!=len(old.known):raise ValueError((key,lv,"付费名额被扩写"))
                            src.append([key,lv,var,g.get("name",""),mode,keep,prob*share/(len(groups(s))*len(MODES[key])),
                                        "/".join(str(c.stat(k)) for k in ("str","dex","con","int","wis","cha")),c.hp,c.ac,c.rank,
                                        " / ".join(c.known)," / ".join(sorted(a))," / ".join(sorted(f))," / ".join(sorted(x)),
                                        " / ".join(sorted(book))," / ".join(sorted(set(old.known)-set(c.known))),
                                        ("祈愿术" if c.base_access("Wish")=="秘奥" else "预见术" if c.base_access("Foresight")=="秘奥" else "")])
    path=HERE/"career-inputs.csv.gz"
    with path.open("wb") as f,gzip.GzipFile(fileobj=f,filename="",mtime=0,mode="wb") as gz,io.TextIOWrapper(gz,encoding="utf-8-sig",newline="") as stream:
        w=csv.writer(stream,lineterminator="\n")
        w.writerow("身份 等级 构筑 法表分支 实际模式 选修扩表 配置份额 六属性修正 HP AC 最高常规位 实际常备或已选 额外始终准备 独立免槽 仅列入选择池 额外已入书 被换出的普通准备 九环秘奥".split());w.writerows(src)
    write("feature-treatment.csv","身份 生效等级 原文特性 中文特性 本次处理 对应机制".split(),trace)
    write("optional-gates.csv","身份 分支 分支名 等级和资格 选择种类 原始筛选范围".split(),choices)
    heroes=[]
    for key,s in SUBS.items():
        if s.file_class not in ("deathknight","demonhunter"):continue
        for r in js("class/class-"+s.file_class+".json")["classFeature"]:
            heroes.append([key,r["level"],r["name"],r["source"],hashlib.sha256(stable(r).encode()).hexdigest()," ".join(paragraphs(r["entries"])).split(". ")[0]])
    write("hero-replacements.csv","身份 等级 替换或特殊本职特性 来源 规则指纹 入口条文".split(),heroes)
    print(len(src),"成长记录；",len(trace),"特性；",len(choices),"可选法术入口；",len(heroes),"英雄职业特性")
if __name__=="__main__":export()
