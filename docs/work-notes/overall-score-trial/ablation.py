"""对 T3 牧师同档集中作配对撤除。支付门槛和其余职业的参照保持一致。"""
import json
import subprocess
from shared import *
from field_trials import input_file,inputs,SEED
from missions import guard_margin
from statistics import mean

VARIANTS=("关闭神圣干预","关闭群体治疗真言","两者均关闭")


def run():
    src=input_file()
    doc=json.loads(src.read_bytes()) if src.is_file() else inputs()
    families=[(k,n,fs) for k,n,fs in doc["families"] if SUBJECTS.get(k)=="Cleric" and 11<=n<=16]
    profiles=[];seen={};link={}
    for method in VARIANTS:
        for idx in sorted({i for k,n,fs in families for ps,aa,w in fs for i in ps}):
            p=dict(doc["profiles"][idx])
            remove_di=method!=VARIANTS[1];remove_mass=method!=VARIANTS[0]
            p["options"]=[i for i in p["options"] if not (remove_di and doc["moves"][i]["resource"]=="intervention"
                     or remove_mass and doc["moves"][i]["name"].split("／")[0]=="Mass Healing Word")]
            if remove_di:
                cap,swaps,missing,kept,late,prepared=p["gate"]
                p["gate"]=[cap,swaps,missing,kept,[late[i|2] for i in range(16)],[prepared[i|2] for i in range(16)]]
            code=json.dumps(p,sort_keys=True,separators=(",",":"))
            if code not in seen:seen[code]=len(profiles);profiles.append(p)
            link[method,idx]=seen[code]
    request=dict(moves=doc["moves"],profiles=profiles,seed=SEED,screen=128,confirm=2048)
    sim=json.loads(subprocess.run(["node",str(HERE/"ward_rolls.mjs")],input=json.dumps(request).encode(),stdout=subprocess.PIPE,check=True).stdout)
    primary={};comp={}
    for r in rows(HERE/"ward-levels.csv.gz"):
        lv=int(r["等级"])
        if tier(lv)!=3:continue
        scene=(0 if r["危险"]=="箭阵" else 4)+(0 if r["站位"]=="集中" else 2)+int(r["火力"]=="集火")
        primary[r["身份"],lv,scene,int(r["保留主动作和专注"])]=float(r["综合任务达成"]),float(r["独立护持交付"])
    for lv in range(11,17):
        for i in range(8):
            other=sorted(primary[c,lv,i,1][1] for c in CLASSES if c!="Cleric")
            comp[lv,i]=max(other[-2],primary["Bard",lv,i,1][1],primary["Ref",lv,i,1][1])
    out=[]
    for k,lv,fs in families:
        for method in ("原案",*VARIANTS):
            gaps=[];day=[]
            for i in range(8):
                if method=="原案":a=primary[k,lv,i,0][0];b=primary[k,lv,i,1][1]
                else:
                    a=b=0.
                    for ps,aa,w in fs:
                        open_rows=[sim[link[method,j]][2*i] for j in ps]
                        busy=[sim[link[method,j]][2*i+1] for j in ps]
                        a+=w*max(open_rows,key=lambda x:x["screen"])["values"][-1]
                        b+=w*max(busy,key=lambda x:x["defenseScreen"])["defense"][0]
                ref=primary["Ref",lv,i,0][0];bard=primary["Bard",lv,i,0][0]
                day.append(100*(2*(a-ref)+max(a,ref)-ref+max(a,bard)-max(ref,bard))/4)
                gaps.append(100*(b-comp[lv,i]))
            out.append([k,lv,method,mean(day),guard_margin(gaps),guard_margin(gaps)>=10-1e-10])
    write("cleric-guard-ablation.csv","身份 等级 干预设置 守闸两队净增pp 兼任资格实测差pp 兼任过线".split(),out)
    print(len(profiles),"个撤除后配置，",len(out),"个阶段内逐级对照")

if __name__=="__main__":run()
