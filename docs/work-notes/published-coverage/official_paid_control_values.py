"""Apply one paid-choice prior to a controlled operator, with fixed comparison cards."""
from functools import cache
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean
import official_paid_apply as paid
from official_paid_run import SUFFIX
from official_func_controls import HERE
from shared import rows
from missions import duties

@cache
def load(root):
    folder=root/"controls"
    probes={(r["身份"],int(r["等级"]),r["功能"],r["题目"]):float(r["付费端点减原卡"]) for r in rows(HERE/"official-paid-probes.csv.gz")}
    civic={(r["身份"],int(r["等级"]),r["公务"]):float(r["付费端点减原卡"]) for r in rows(HERE/"official-paid-civil.csv.gz")}
    joint={(r["身份"],int(r["等级"]),r["位置"],r["队形"],r["任务"]):tuple(float(r[n]) for n in ("本人击破变化","被动支援变化","联合变化"))
           for r in rows(HERE/"official-paid-joint.csv.gz")}
    ward={};alarm={}
    for r in rows(folder/"ward-levels.csv.gz"):
        if not r["身份"].endswith(SUFFIX):continue
        k=(r["身份"].removesuffix(SUFFIX),int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"])
        ward[k]=float(r["综合任务达成"]),float(r["独立护持交付"])
    for r in rows(folder/"alarm-levels.csv.gz"):
        if r["身份"].endswith(SUFFIX):
            k=(r["身份"].removesuffix(SUFFIX),int(r["等级"]),r["任务"],r["站位"],int(r["保留主动作和专注"]))
            alarm[k]=float(r["指定目标全部达成"])
    return probes,civic,joint,ward,alarm
def modify_tables(wards,alarms,tiers,root):
    for tab in (wards,alarms):
        tab.update({("Bard@fixed",*k[1:]):v for k,v in list(tab.items()) if k[0]=="Bard"})
    if not root:return
    _,_,_,w,a=load(root)
    for key,v in w.items():
        if key in wards:
            p=paid.share(key[0],root);wards[key]=tuple((1-p)*x+p*y for x,y in zip(wards[key],v))
    for key,v in a.items():
        if key in alarms:
            p=paid.share(key[0],root);alarms[key]=(1-p)*alarms[key]+p*v
def civil_rows(history,root):
    result={(r["身份"],int(r["等级"]),r["任务条件"]):float(r["整件达成"]) for r in rows(history/"civil-levels.csv.gz")}
    new=dict(result)
    if root:
        for key,v in load(root)[1].items():
            base="Fighter" if key[0]=="Fighter/Sorrow Knight/DnDBeyondDrops" else key[0]
            new[key]=result[base,*key[1:]]+paid.share(key[0],root)*v
    return result,new

def control_witnesses(tiers,root,alarm,old_civic,civic,fn):
    from official_func_summary import CLASSES,SUBJECTS,levels,HISTORY,SORROW
    from missions import AXES,INIT,SAVE,CRITICAL,SEAL,RELAY
    result=defaultdict(dict)
    original_joint={(r["身份"],int(r["等级"]),r["距离"],r["站位"],r["协同目标"]):tuple(float(r[n]) for n in
        ("只计本人击破","只计无动作支援","两项同时完成")) for r in rows(HISTORY/"joint-levels.csv.gz")}
    merged=dict(original_joint)
    for k in (SORROW,):
        for key,v in original_joint.items():
            if key[0]=="Fighter":merged[k,*key[1:]]=v
    for key,change in load(root)[2].items():
        p=paid.share(key[0],root)
        if key in merged:merged[key]=tuple(v+p*d for v,d in zip(merged[key],change))
    @cache
    def runnerup(cls,group,lv,tags):
        if group=="alarm":values=[alarm[o,lv,*tags] for o in CLASSES if o!=cls]
        elif group=="civic":values=[civic[o,lv,tags] for o in CLASSES if o!=cls]
        elif group=="functional":values=[fn(o,lv,*tags)[0] for o in CLASSES if o!=cls]
        else:values=[merged[o,lv,*tags[:-1]][tags[-1]] for o in CLASSES if o!=cls]
        return sorted(values,reverse=True)[1]
    for k,cls in SUBJECTS.items():
        for t in tiers:
            for lv in levels(t):
                passed=result[k,lv]
                for task,label in (("先攻",INIT),("豁免",SAVE),("指定一人豁免",CRITICAL)):
                    geo=[]
                    for pos in ("集中","分散"):
                        gaps=[]
                        for m in (1,2):
                            x,b,h=(alarm[z,lv,task,pos,m] for z in (k,"Ref","Bard@fixed"))
                            gaps.append(100*(x-max(b,h,runnerup(cls,"alarm",lv,(task,pos,m)))))
                        geo.append(.75*gaps[0]+.25*gaps[1])
                    passed[label]=min(geo)+1e-9>=(20 if label==CRITICAL else 10)
                highest={}
                for a in AXES[6:]:
                    margins=[];clean=[]
                    for case in "ABCD":
                        x,b,h=fn(k,lv,a,case);gap=100*(x-max(b,h,runnerup(cls,"functional",lv,(a,case))))
                        clean.append(gap);margins.append(gap if x>=.65 else 0.)
                    highest[a]=max(clean);passed[a]=sorted(margins,reverse=True)[1]+1e-9>=25
                for lab,axis,tests in ((SEAL,AXES[7],("普通验签","严格验签")),
                                      (RELAY,AXES[10],("明亮走廊","昏暗走廊","远地无树","远地配树"))):
                    gaps=[]
                    for case in tests:
                        x=civic.get((k,lv,case),old_civic["Fighter",lv,case] if k==SORROW else 0.)
                        b=old_civic["Ref",lv,case];h=old_civic["Bard",lv,case]
                        gaps.append(100*(x-max(b,h,runnerup(cls,"civic",lv,case))) if x>=.65 else 0.)
                    passed[lab]=min(sorted(gaps,reverse=True)[1],5*highest[axis])+1e-9>=25
                near=[];wide=[]
                for reach,pos,job in product(("近位","远位"),("集中","分散"),(INIT,SAVE,CRITICAL)):
                    gaps=[]
                    for j,x in enumerate(merged[k,lv,reach,pos,job]):
                        alt=runnerup(cls,"joint",lv,(reach,pos,job,j))
                        b,h=(original_joint[z,lv,reach,pos,job][j] for z in ("Ref","Bard"))
                        gaps.append(100*(x-max(b,h,alt)))
                    (near if pos=="集中" else wide).append(min(gaps))
                passed["同回合双重见证"]=min(max(near),max(wide),sorted(near+wide,reverse=True)[1])+1e-9>=10
    return result
