"""Paired, source-qualified counterfactuals for uncommon Drops choices."""
import math
import csv
import gzip
from collections import defaultdict
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix.engine import node
from dpr.resource_matrix.engine import rough
from dpr.resource_matrix.model import LANES,CN,attack,dice,proficiency,save,targets,tier
from dpr.resource_matrix.martial import weapon_routes
from dpr.resource_matrix.subclasses.martial_common import without_ba
from dpr.published_sources import drops
from official_damage_export import save as save_csv,HISTORY

def stats(cls,lv,kind):
    # 27-point buy. The Pact Seeker background cannot put +2 into Str.
    # For the blade Warlock both backgrounds can choose +2 Charisma.
    fighter=cls=="Fighter";warlock=cls=="Warlock"
    base=17 if warlock or kind=="control" else 15
    elective="cha" if kind=="fey" else "str"
    schedule=([4,6,8,12,14,16] if fighter else [4,8,12,16])
    for level in schedule:
        if level>lv:break
        if level==4 and kind!="control":
            base+=int(warlock==(elective=="cha"))
        else:base+=2
        base=min(20,base)
    return (base-10)//2


def sheet(cls,lv,kind,lane,vow=False):
    close=lane.startswith("close");sustain=lane.endswith("sustained")
    nround=3 if sustain else 1
    stat=stats(cls,lv,kind);pb=proficiency(lv)
    n=1+int(lv>=5)+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv==20)+int(cls=="Warlock" and lv>=12)
    shield_style=int(cls=="Fighter" or cls=="Paladin" and lv>=2)*2
    # 2024 single-handed longsword, never also pays for a two-handed feat.
    # Blade Warlock uses Cha, the actual weapon choice produced by Pact of the Blade.
    native_mark=cls=="Warlock" and lv>=1
    turns=[]
    for i in range(nround):
        start_shroud=kind=="shadow" and lv>=4
        use_hex=(kind=="fey" and lv>=4 or native_mark) and (not start_shroud or i>=1)
        rider=dice(1,6) if use_hex else []
        if cls=="Paladin" and lv>=11:rider+=dice(1,8)
        edge=vow or start_shroud
        amount=n*(2 if cls=="Fighter" and i==0 and not sustain and lv>=2 else 1)
        hit=attack(dice(1,8)+rider,stat+shield_style,stat+pb,edge=edge,count=amount)
        turns.append([hit])
    return turns

def polearm(cls,lv,kind,lane):
    fighter=cls=="Fighter";sustained=lane.endswith("sustained")
    pact=kind!="control"
    # GWM at 4. Fighters buy the pact's general feat at 6 and PAM at 8,
    # paladins at 8 and 12. The next ASIs actually have to repair Strength.
    str_score=15 if pact else 17
    if lv>=4:str_score+=1
    activate=6 if fighter else 8
    if lv>=activate:str_score+=int(kind=="shadow") if pact else 2
    if lv>=(8 if fighter else 12):str_score+=1
    for g in ((12,14) if fighter else (16,19)):
        if lv>=g:str_score+=2 if g!=19 else 1
    mod=(min(20,str_score)-10)//2;old=3+int(lv>=4)+int(lv>=8)
    plans=[r for r in weapon_routes(cls,lv,lane) if r.loadout=="长柄/重武器" and not r.conc]
    base=max(plans,key=lambda r:rough(r,targets()[lv,lane]))
    out=[]
    for i,turn in enumerate(base.turns):
        armed=kind in ("shadow","fey") and lv>=activate
        seq=without_ba(list(turn),i,base,lv,cls) if i==0 and armed else list(turn)
        result=[]
        for e in seq:
            h=dict(e)
            if h.get("weapon"):
                h["bonus"]+=mod-old;h["flat"]+=mod-old
                if h.get("graze"):h["graze"]=mod
                if armed and kind=="shadow":h["edge"]=True;h["withinFive"]=True
                if armed and kind=="fey":h["dice"]=[*h["dice"],*dice(1,6)]
            result.append(h)
        out.append(result)
    return out

def run():
    names={f["name"]:f for f in drops()["feat"]}
    assert "shadow pact" in str(names["Shadow Trapper"]["prerequisite"]).lower()
    assert "fey pact" in str(names["Fey Tormentor"]["prerequisite"]).lower()
    receipts=[];jobs=[];info=[]
    def record(level,lane,cls,case,turns,assumptions):
        jobs.append(dict(turns=turns,target=targets()[level,lane],salt=level*23+LANES.index(lane),
                         boon=level>=19 and cls.startswith(("Fighter","Paladin","Warlock"))))
        info.append((level,lane,cls,case,assumptions))
    for level in range(4,21):
        for lane in ("close_sustained","close_burst"):
            for cls in ("Fighter","Paladin","Warlock"):
                for vow in ((False,True) if cls=="Paladin" else (False,)):
                    label=cls+("／复仇誓言已标此目标" if vow else "／单持")
                    for kind in ("control","shadow","fey"):
                        note=("已实际选契约寻求者背景及其配套通用专长；阴影附赠首轮开五尺微光，妖精附赠施放诅咒并专注。"
                              if kind!="control" else "同一武器与攻击时点，原背景允许主属性+2，四级用于属性值。")
                        if cls=="Warlock":note+=" 刃契用魅力，原本就能取得诅咒；附赠已开斗篷则第二轮才诅咒。"
                        if vow:note+=" 攻击动作内许下誓言。已有优势与斗篷的优势不相叠。"
                        record(level,lane,label,kind,sheet(cls,level,kind,lane,vow),note)
                if cls in ("Fighter","Paladin"):
                    for kind in ("control","shadow","fey"):
                        record(level,lane,cls+"／重型长柄",kind,polearm(cls,level,kind,lane),
                            "固定重武器大师、长柄大师、点购力量和取得顺序。已开启的这场用首次附赠启动，后续附赠可用于长柄。")
        lane="ranged_sustained";t=targets()[level,lane]
        # One separate enemy action injures the wearer within 60 ft, no
        # further wearer damage or triggering spell is purchased by that action.
        record(level,lane,"任意可同调者","Stormwalker's Cloak",
               [[save(dice(2,10),13,"dex")],[],[]],
               "已同调稀有斗篷，看见60尺内伤害自己的生物，使用反应与1充。三轮仅触发一次，其他日期/反应另计。")
        record(level,lane,"持Infernal Pact角色","Infernal Bulwark",
               [[dict(kind="auto",dice=dice(1,10),flat=0)],[],[]],
               "实际成功豁免后，攻击来源在60尺内可见；一反应、每日PB次中的一次。条件值未乘敌方确实施法与本人豁免成功率。")
    scores=node(jobs,8192,0x5A17)
    control={}
    for row,v in zip(info,scores):
        lv,l,c,k,n=row;tar=targets()[lv,l];pct=100*v[1]/(tar["hp"]*tar["count"])
        if k=="control":control[lv,l,c]=pct
        ref=control.get((lv,l,c))
        receipts.append((lv,tier(lv),CN[l],c,k,tar["hp"],v[0],v[1],pct,
            "" if ref is None else ref,"" if ref is None else pct-ref,n))
    save_csv("dpr-conditional-resources.csv",("等级","Tier","分项","角色卡","实测选项","每目标HP","原始DPR","有效DPR",
             "目标削血%","同武器对照%","配对差pp","适用条件"),receipts)
    base=defaultdict(lambda:[0.,0.])
    with gzip.open(HISTORY/"profiles.csv.gz","rt",encoding="utf-8-sig",newline="") as file:
        for r in csv.DictReader(file):
            if r["身份"] not in ("Fighter","Paladin","Warlock","Paladin/Oath of Vengeance/XPHB") or r["分项"] not in ("近距持续","近距爆发"):continue
            k=(r["身份"],int(r["等级"]),r["分项"]);w=float(r["中央权重"])
            for i,label in enumerate(("N可归因%","own可归因%")):base[k][i]+=w*float(r[label])
    save_csv("dpr-conditional-opportunities.csv",("身份","等级","分项","上版N可归因%","上版own可归因%"),
             ((*k,*v) for k,v in sorted(base.items())))
if __name__=="__main__":run()

