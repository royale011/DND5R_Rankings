"""Validate the dated expansion careers and build compact replayable character fixtures."""
import hashlib,json,shutil
from dataclasses import replace
from pathlib import Path
from characters import cards,weapon_sheet,PublishedCard,sourcespell_to_engine
from parity_profiles import FOCUS,PSION,REMOVED_PSION_MODES,optional,profile
from parity_utility import conditional_check
from library import HERE,ROOT,TMP,CORE,catalogue,write,plain,load
from casting_book import base_subject
from prepare import raw_profile,writezip
from fractions import Fraction

def build():
    sourcespell_to_engine();folder=TMP/"parity-controls";folder.mkdir(exist_ok=True)
    shutil.copyfile(TMP/"production/world.json.gz",folder/"world.json.gz")
    cases=[];published=[];proof=[];levels=(1,2,3,5,6,7,9,10,11,13,14,17,18,20)
    ss=catalogue()[0]
    scope=[s for s in ss.values() if s.cls in FOCUS and s.group not in ("旧中文档案对照","同书本职配对对照")]
    for s in scope:
        for lv in range(1,21):
            cs=cards(s.key,lv);assert abs(sum(w for w,c in cs)-1)<1e-9
            for w,c in cs:
                p=profile(c)
                if s.cls=="Psion":
                    assert p["disciplineBudget"]==len(p["disciplines"])
                    assert not set(e["name"] for e in c.effects)&REMOVED_PSION_MODES
                    if lv>=17:
                        assert p["ninth"] in c.known
                        from character_spells import db
                        assert sum(db(s.key,False)[n]["level"]==9 for n in c.known)==1
                if lv not in levels:continue
                for stock in (("无相关配发","护卫物资","法术与工具物资") if s.cls=="Pugilist" else ("无相关配发",)):
                    ci=replace(c,stock=stock);st=ci.book_item or {}
                    if st.get("holder")=="hound":assert ci.source.name=="Dog and Hound"
                    if s.cls=='Pugilist' and s.base:assert st.get("holder")!="hound"
                    m=weapon_sheet(ci,True);r=weapon_sheet(ci,False)
                    if s.cls=="Blood Hunter" and lv>=2:
                        assert r["hit"]==ci.prof+ci.stat("dex")+2*int(p["style"]=="Archery")
                        assert m["flat"]==ci.stat("dex")+2*int(p["style"]=="Dueling")
                    if s.cls=="Illrigger":assert len(p["paidBoons"])<=4 and not set(p["paidBoons"])&set(p["grantedBoons"])
                    published.append((s.key,lv,ci.mode,stock,w,ci.hp,ci.ac,ci.speed,m["name"],m["hit"],m["flat"],r["name"],r["hit"],r["flat"],
                        st.get("name",""),st.get("holder",""),st.get("drop",""),p.get("style",p.get("mastery","")),
                        " | ".join(p.get("disciplines",p.get("curses",p.get("paidBoons",()))))," | ".join(p.get("grantedBoons",())),p.get("ninth","")))
                    if lv in (2,7,10,13,17,20):
                        cases.append((s.key,lv,ci.mode,stock,raw_profile(ci)))
    for s in scope:
        source=s.path;proof.append((s.key,s.source,str(source.relative_to(ROOT)),hashlib.sha256(source.read_bytes()).hexdigest()))
    write("parity-profile-samples.csv.gz",["身份","等级","固定路线","物资","路线份额","HP","AC","速度","近武器","近命中","近附值","远武器","远命中","远附值","同书物品","穿戴者","放弃原物品","风格或战技","付费选择","契约免费奖励","九环选法"],published)
    write("parity-profile-sources.csv",["身份","出版源","源文位置","SHA256"],proof)
    writezip(folder/"profiles.json.gz",cases)
    for name,lv,mode in [("Pugilist",20,"徒手守位"),("Psion",17,"调研")]:
        c=next(c for _,c in cards(base_subject(name).key,lv) if c.mode==mode)
        z=conditional_check(c,"cha","Influence",19,2);assert z["success"]>=z["ordinary"] and z["spent"]>0
        if name=="Pugilist":assert z["success"]==sum(Fraction(1,20*36) for r in range(1,21) for a in range(1,7) for b in range(1,7) if r+2>=19 or r+2+a+b>=19)
    print(len(scope),"identity/edition keys",len(published),"profile receipts",len(cases),"real example sheets")

    summaries=[]
    for s in (s for s in ss.values() if s.cls not in CORE and s.group not in ("旧中文档案对照","同书本职配对对照")):
        tests=0;modes=set()
        for lv in range(1,s.limit+1):
            character_set=cards(s.key,lv);assert abs(sum(w for w,_ in character_set)-1)<1e-8
            for _,c in character_set:
                opts=profile(c);modes.add(c.mode)
                assert c.hp>0 and c.ac>0 and c.speed>=0 and len(c.known)==len(set(c.known))
                if s.cls=='Magus' and lv>=18:assert "Disintegrate" in c.extra[1] and max((i+1 for i,n in enumerate(c.slots) if n),default=0)<=5
                if s.cls=='Kindred':assert len(opts['feats'])==sum(lv>=n for n in (2,7,10,13,17))
                if s.cls in ("Captain","Champion","Messenger","Scholar","Treasure Hunter","Warden"):assert lv<=10
                for near in (True,False):
                    w=weapon_sheet(c,near)
                    assert w['range']>=0 and w['dice']>=0 and w['die']>0
                tests+=1
        summaries.append((s.key,s.cls,s.limit,len(modes),tests))
    write("parity-all-chassis-cards.csv",["身份","本职","最高印本等级","不同固定路线数","逐级通过的加权人物卡数"],summaries)
    assert len(set(r[1] for r in summaries))==23
    print(len(summaries),"identities, 23 chassis,",sum(r[-1] for r in summaries),"weighted source sheets checked")

if __name__=="__main__":build()
