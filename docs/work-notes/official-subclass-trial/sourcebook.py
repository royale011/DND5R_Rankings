"""官方子职身份、逐项规则、法表资格与本地中文页。"""
import csv,io,json,re,sys,hashlib
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE=HERE.parent/"base-class-trial"
PARTS=ROOT/"tmp"/"official-subclass-trial-parts"
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(BASE))
from common import CLASSES,js,stable,read
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED, catalog
from cards import SPELL
from html import unescape
# Preserve identities used by the historical input/audit. Active evaluation
# selects the current corpus via catalog() before writing any projected scores.
SUBS={s.key:s for s in catalog(include_superseded=True)
      if s.key not in SUPERSEDED or s.key in {"Fighter/Purple Dragon Knight (Banneret)/SCAG","Warlock/The Celestial/XGE"}}
CNBOOK={"XPHB":"玩家手册2024","XGE":"珊娜萨","TCE":"塔莎","FRHoF":"被遗忘的国度","SCAG":"剑湾","EGW":"荒洲","DMG":"城主指南","PHB":"玩家手册","FTD":"费资本","DSotDQ":"龙后","BGG":"巨人之荣耀","EFA":"奇械锻炉","AU":"启封奥秘","WoW":"魔兽世界","RHW":"鸦阁魔域：魔障深藏"}
CN_ALIASES={"紫龙骑士(旗将)":"紫龙骑士","集群守卫":"集群牧者","天界宗主":"天界","深海意志宗主":"深海意志","咒剑宗主":"咒剑","不朽者宗主":"不朽者"}
FIELDS=("prepared","known","innate","expanded")
NAMES={n.casefold():n for n in SPELL}
def clean(x):
    s=re.sub(r"\{@(?:dice|damage|scaledice|scaledamage) ([^}|]+)(?:\|[^}]*)?\}",r"\1",str(x))
    return re.sub(r"\{@[^ ]+ ([^}|]+)(?:\|[^}]*)?\}",r"\1",s)
def paragraphs(x):
    if isinstance(x,str):yield clean(x)
    elif isinstance(x,list):
        for v in x:yield from paragraphs(v)
    elif isinstance(x,dict):
        if x.get("type","").startswith("ref"):return
        for k in ("name","entries","entry","items","rows"):
            if k in x:yield from paragraphs(x[k])

@lru_cache(None)
def files():
    return [p for p in (ROOT/"DND5e_chm").rglob("*") if p.suffix.casefold() in (".htm",".html")]

@lru_cache(None)
def book_pages(book):
    return [p for p in files() if book in str(p.relative_to(ROOT)) and "第三方" not in str(p)]

@lru_cache(None)
def translated(key):
    s=SUBS[key];rows=js("class/class-"+s.file_class+".json",True).get("subclassFeature",[])
    return {(r.get("ENG_name","").casefold(),max(3,r["level"])):r["name"] for r in rows if r["subclassSource"]==s.source and r.get("ENG_name")}

def feature_name(s,r,lv):return translated(s.key).get((r["name"].casefold(),lv),r["name"])

@lru_cache(None)
def all_features(key):
    s=SUBS[key]
    extra=tuple((r["level"],r) for r in js("class/class-"+s.file_class+".json").get("classFeature",[]) if r["source"]==s.source) if s.file_class in ("deathknight","demonhunter") else ()
    return tuple(s.features)+extra

@lru_cache(None)
def chinese_page(key):
    s=SUBS[key];book="beyond drops" if s.source=="DnDBeyondDrops" else CNBOOK[s.source];title=s.cn.split("（")[0]
    candidates=book_pages(book)
    source=ROOT/"Rankings"/CLASSES[s.cls]
    reviews=list(source.glob(title+"*.md"))
    for path in reviews:
        doc=path.read_text("utf-8-sig")
        for m in re.findall(r"DND5e_chm[\\/][^\n`（）<>|]*?\.html?",doc,re.I):
            p=ROOT/m.replace("\\","/")
            if p.is_file() and p in candidates and (title in p.stem or s.name.lower() in p.stem.lower()):return p
    alias=CN_ALIASES.get(title,title)
    named=[p for p in candidates if alias in p.stem]
    if named:return min(named,key=lambda p:(p.stem!=title,len(str(p))))
    # A book sometimes stores every subclass on its parent class page.
    for path in reviews:
        for m in re.findall(r"DND5e_chm[\\/][^\n`（）<>|]*?\.html?",path.read_text("utf-8-sig"),re.I):
            p=ROOT/m.replace("\\","/")
            if p in candidates and p.is_file() and CLASSES[s.cls] in str(p):return p
    return None

def local_text(p):
    raw=p.read_bytes()
    for enc in ("utf-8-sig","gb18030","utf-16"):
        try:return unescape(re.sub(r"<[^>]*>"," ",raw.decode(enc)))
        except UnicodeError:pass
    raise ValueError(p)

def groups(s):return s.record.get("additionalSpells",[]) or [{}]

def listed(x,route=()):
    if isinstance(x,str):
        n=x.split("|")[0].split("#")[0]
        if n.casefold() in NAMES:yield NAMES[n.casefold()],route
    elif isinstance(x,list):
        for v in x:yield from listed(v,route)
    elif isinstance(x,dict):
        if "choose" in x or "all" in x:return
        for k,v in x.items():yield from listed(v,(*route,str(k)))

@lru_cache(None)
def spell_access(key,choice=0):
    s=SUBS[key];sheets=groups(s);g=sheets[choice];result=[]
    for kind in FIELDS:
        for when,data in g.get(kind,{}).items():
            match=re.fullmatch(r"(?:s(\d+)|(\d+)|_)",str(when))
            if not match:continue
            for name,uses in listed(data):
                level=max(3,int(match[2] or 0))
                if match[1]:
                    rank=int(match[1]);full=s.cls in ("Wizard","Warlock","Sorcerer","Cleric","Druid","Bard")
                    level=max(level,2*rank-1 if full else 4*rank-3)
                result.append((level,kind,name,uses))
    return tuple(result)

def write(name,head,rows):
    dest=HERE/name;buf=io.StringIO(newline="");w=csv.writer(buf,lineterminator="\n");w.writerow(head);w.writerows(rows)
    raw=buf.getvalue().encode("utf-8-sig")
    if not dest.exists() or dest.read_bytes()!=raw:dest.write_bytes(raw)

def inventory():
    rows=[];features=[];magic=[]
    for s in SUBS.values():
        p=chinese_page(s.key);cn=local_text(p) if p else ""
        rows.append([s.key,CLASSES[s.cls],s.cn,s.source,"独立EGW对照" if s.source=="EGW" else "第一方",
                     str(p.relative_to(ROOT)).replace("\\","/") if p else "",len(s.features),hashlib.sha256(stable(s.record).encode()).hexdigest()])
        for level,r in s.features:
            n=feature_name(s,r,level)
            features.append([s.key,level,r["level"],r["name"],n,r["source"],r.get("page",""),bool(cn and (n in cn or r["name"].casefold() in cn.casefold())),hashlib.sha256(stable(r).encode()).hexdigest()])
        for i,g in enumerate(groups(s)):
            for lv,k,n,pay in spell_access(s.key,i):magic.append([s.key,i,g.get("name",""),lv,k,n,"/".join(pay)])
    write("sources.csv","身份 职业 子职 来源 范围 中文核对页 已读特性条数 来源指纹".split(),rows)
    write("features.csv","身份 生效等级 原始等级 原文特性 中文特性 特性来源 页 中文页命中 指纹".split(),features)
    write("spells.csv","身份 选择 选择名 生效等级 入口 法术 附加使用限制".split(),magic)
    print(len(rows),len(features),len(magic),"无单独中文页",[r[2] for r in rows if not r[5]])

if __name__=="__main__":
    if len(sys.argv)==1:inventory()
    else:
        for s in SUBS.values():
            if sys.argv[1] not in (s.cls,s.short,s.key):continue
            print("\n"+s.key+" "+s.cn)
            for lv,r in s.features:
                if r["name"] in (s.name,s.short) or r["name"].endswith(" Spells"):continue
                v=" ".join(paragraphs(r.get("entries",[])))
                limit=int(sys.argv[2]) if len(sys.argv)>2 else 380
                print(lv,r["name"],v[:limit])
