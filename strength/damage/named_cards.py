"""Reading a build never substitutes the later capabilities of one of its component classes."""
from __future__ import annotations
from collections import Counter
from functools import cache
from pathlib import Path
import gzip
import json
import re
import sqlite3
from .store import ROOT,connection,digest,packed,unpack

ABILITIES=("str","dex","con","int","wis","cha")
SPELL_ABILITY={"Artificer":"int","Wizard":"int","Rogue":"int","Cleric":"wis","Druid":"wis","Ranger":"wis","Paladin":"cha","Warlock":"cha","Bard":"cha","Sorcerer":"cha"}
HIT_DIE={"Wizard":6,"Sorcerer":6,"Artificer":8,"Bard":8,"Cleric":8,"Druid":8,"Monk":8,"Rogue":8,"Warlock":8,"Fighter":10,"Ranger":10,"Paladin":10}
BEASTS=((3,"Dire Wolf"),(6,"Saber-Toothed Tiger"),(9,"Giant Scorpion"),(12,"Elephant"),(15,"Giant Crocodile"),(18,"Mammoth"))
PERSONAL_ARCHIVE="damage-build-cards.sqlite3"
FIGHTER_VARIANT="Fighter2_turret"
SOURCE_FLEX=("Dora 探险支援","Pistolero 中程炮手","咒唤微元素炮台","光环辅助施法者")

@cache
def classdata(name):
    body=json.loads((ROOT/"5etools-src/data/class"/("class-"+name.lower()+".json")).read_text("utf8"))
    official=next(q for q in body["class"] if q["source"] in ("XPHB","EFA"))
    return official,body

def table(name,cls,level,default=0):
    if not level:return default
    x=cls.get(name,[])
    return x[level-1] if len(x)>=level else default

def own_max(cls,lv,sub):
    if not lv:return 0
    if cls=="Warlock":return min(5,(lv+1)//2)
    if cls=="Rogue" and sub=="Arcane Trickster":return 0 if lv<3 else 1 if lv<7 else 2 if lv<13 else 3 if lv<19 else 4
    record,_=classdata(cls);t=next((q for q in record.get("classTableGroups",[]) if "rowsSpellProgression" in q),None)
    if t:return max((i for i,count in enumerate(t["rowsSpellProgression"][lv-1],1) if count),default=0)
    return 0

def slots(levels,subs):
    full=sum(levels.get(k,0) for k in ("Bard","Cleric","Druid","Sorcerer","Wizard"))
    full+=sum((levels.get(k,0)+1)//2 for k in ("Paladin","Ranger","Artificer"))
    full+=levels.get("Rogue",0)//3 if subs.get("Rogue")=="Arcane Trickster" else 0
    ranks=next(x for x in classdata("Wizard")[0]["classTableGroups"] if "rowsSpellProgression" in x)["rowsSpellProgression"]
    normal=list(ranks[full-1]) if full else [0]*9
    normal.extend([0]*(9-len(normal)))
    wl=levels.get("Warlock",0)
    return normal,{"rank":min(5,(wl+1)//2),"count":0 if not wl else 1+int(wl>=2)+int(wl>=11)+int(wl>=17),"recharge":"short or long rest"}

_spell_mentions={}

def translated_spells(catalog,md,spec):
    key=(hash(tuple(md)),tuple(spec["spell_ranges"]))
    if key in _spell_mentions:return _spell_mentions[key]
    names=[]
    for a,b in spec["spell_ranges"]:
        for idx,line in enumerate(md[a-1:b],a):
            if any(x in line for x in ("不能同时","不采用","不是默认","不默认获得","不计入","不作为默认","需额外","若取得","若改为","另列","额外卷轴市场")):continue
            for word in re.findall(chr(96)+"([^"+chr(96)+"]+)"+chr(96),line):
                for x in re.split("[、／/]",word):
                    options=catalog.find(x.strip(),kind="spell")
                    if options:
                        pick=min(options,key=lambda r:(r["source"]!="XPHB",r["source"]=="PHB",r["source"]))
                        names.append((pick["name"],idx))
    _spell_mentions[key]=names
    return names

@cache
def game_spells():
    from dpr.resource_matrix.model import spell_data
    return spell_data()

def automatic(cls,sub,lv):
    if not sub:return set()
    _,body=classdata(cls)
    row=next((s for s in body["subclass"] if s["name"]==sub and s["source"] in ("EFA","XPHB")),None)
    names=set()
    for grp in (row or {}).get("additionalSpells",[]):
        for tag in ("prepared","known","innate"):
            for which,values in grp.get(tag,{}).items():
                if not which.isdigit() or int(which)>lv:continue
                if not isinstance(values,list):continue
                names.update(v.split("|")[0].casefold() for v in values if isinstance(v,str))
    return {name for name in game_spells() if name.casefold() in names}

def as_dpr_vocabulary(name):
    names={"Tasha's Hideous Laughter":"Tasha's Hideous Laughter","Summon Fiend":"Summon Fiend","Pact of the Blade":"Pact of the Blade"}
    return names.get(name,name)

def listed_owner(name,levels,subs,slug):
    data=game_spells().get(name);owners=set(data[1]) if data else set()
    if not data:return None
    if slug=="技能控制混合" and name in ("Mage Hand","True Strike","Shield","Disguise Self","Tasha's Hideous Laughter","Invisibility","Web","Mirror Image"):
        return "Rogue" if levels.get("Rogue",0)>=3 else None
    if slug=="神术装甲法师" and name in ("Guidance","Resistance","Spare the Dying","Thaumaturgy","Bless","Healing Word","Cure Wounds","Sanctuary"):
        return "Cleric" if levels.get("Cleric") else None
    if name in ("Eldritch Blast","Hex") and levels.get("Warlock"):return "Warlock"
    for cls in sorted(levels,key=lambda c:-levels[c]):
        if cls in owners:return cls
    if levels.get("Bard",0)>=10 and owners & {"Wizard","Cleric","Druid","Bard"}:return "Bard"
    return None

def spell_choices(catalog,md,spec,levels,slug,progression):
    db=game_spells();printed=translated_spells(catalog,md,spec)
    registered=[]
    for name,line in printed+[(x,None) for x in spec["known"]]:
        if name not in db or any(v[0]==name for v in registered):continue
        if slug=="Pistolero 中程炮手" and name=="Conjure Minor Elementals":continue
        registered.append((name,line))
    wl=levels.get("Warlock",0)
    arcanum={rank:n for rank,n in ((6,"Summon Fiend"),(7,"Crown of Stars"),(8,"Maddening Darkness"),(9,"Foresight"))
              if wl>=2*rank-1 and slug.startswith("The Celestial")}
    personal={};open_slots={};written={};auto={};free={}
    for cls,lv in levels.items():
        sub=spec["subclasses"].get(cls);record,_=classdata(cls)
        available=own_max(cls,lv,sub)
        if not available:continue
        cap=table("preparedSpellsProgression",record,lv)
        can=table("cantripProgression",record,lv)
        if cls=="Rogue" and sub=="Arcane Trickster":
            cap=3+int(lv>=4)+int(lv>=7)+int(lv>=8)
            can=3
        if cls=="Cleric" and slug=="神术装甲法师":can+=1
        cands={name:line for name,line in registered if listed_owner(name,levels,spec["subclasses"],slug)==cls}
        free_spells=automatic(cls,sub,lv)
        if cls=="Ranger":free_spells.add("Hunter's Mark")
        if cls=="Paladin" and lv>=2:free_spells.add("Divine Smite")
        if cls=="Paladin" and lv>=5:free_spells.add("Find Steed")
        if cls=="Druid" and sub=="Circle of the Moon" and lv>=7:free_spells.add("Fount of Moonlight")
        if cls=="Wizard" and sub=="Illusionist" and lv>=3:free_spells.add("Minor Illusion")
        if cls=="Warlock" and sub=="Celestial Patron" and lv>=3:free_spells.update(("Light","Sacred Flame"))
        # The source never grants an entire mobile spellbook to a preparation.
        qualified=[n for n in cands if db[n][0]["level"]<=available and n not in free_spells and n not in arcanum.values()]
        if cls=="Wizard":
            book=[]
            for j in range(1,lv+1):
                ceiling=own_max("Wizard",j,sub)
                new=[n for n in qualified if n not in book and 0<db[n][0]["level"]<=ceiling]
                new.sort(key=lambda n:(-db[n][0]["level"],list(cands).index(n)))
                book.extend(new[:6 if j==1 else 2])
            written[cls]=book
            qualified=[n for n in qualified if not db[n][0]["level"] or n in book]
        beams=[n for n in qualified if not db[n][0]["level"]][:can]
        ranked=[n for n in qualified if db[n][0]["level"]]
        # A held representative card uses the manuscript's highest unlocked
        # spell and keeps low-level defensive staples. Full book is separate.
        utility=[n for n in ("Shield","Healing Word","Bless","Hunter's Mark") if n in ranked]
        ranked.sort(key=lambda n:(-db[n][0]["level"],list(cands).index(n)))
        highest=list(dict.fromkeys([*utility,*ranked]))[:cap]
        personal[cls]=beams+highest;auto[cls]=sorted(free_spells)
        open_slots[cls]={"prepared":max(0,cap-len(highest)),"cantrip":max(0,can-len(beams)),
                    "ceiling":available,"capacity":cap,"cantrip_capacity":can}
    if slug.startswith("The Celestial"):free["Magic Initiate (Wizard)"]=["Shield","Blade Ward","Booming Blade"]
    return {"prepared":personal,"always_prepared":auto,"written":written,"limited_uses":free,"arcanum":arcanum,
            "additional_unallocated":open_slots,"source_spell_mentions":[{"name":x,"source_line":ln} for x,ln in registered],
            "selection_basis":"Fixed manuscript classes and legal capacities. Where only a repertoire was listed, the published representative card fixes the printed options in advance; empty allowances grant no unnamed effect."}

def data_for(output):
    p=Path(output)/"review-index.sqlite3"
    if not p.is_file():raise FileNotFoundError(p)
    return connection(p)

def build_cards(output,only=(),*,source_dir=None,original_inputs=False):
    from strength.resources import Catalog
    from .named_rules import PLANS
    from .store import legacy_imports
    legacy_imports()
    from strength.reviews.original import INPUTS, original_bytes, source_path
    from strength.reviews.builds import manuscript_index
    output=Path(output);shared=Path(source_dir or output);out=output/PERSONAL_ARCHIVE
    use_originals=original_inputs and (INPUTS/"sources.json").is_file()
    src=manuscript_index() if use_originals else data_for(shared)
    dst=connection(out,write=True)
    try:
        dst.executescript("""CREATE TABLE IF NOT EXISTS build(id TEXT NOT NULL,variant TEXT NOT NULL,level INTEGER NOT NULL,card BLOB NOT NULL,
             proof TEXT NOT NULL,source TEXT NOT NULL,PRIMARY KEY(id,variant,level)) WITHOUT ROWID;""")
        summaries=[]
        with Catalog(shared) as cat:
            for base in src.execute("SELECT * FROM build ORDER BY identity"):
                key=base["identity"];slug=key.split("：",1)[-1]
                if only and key not in only and slug not in only:continue
                config=PLANS[slug];path=ROOT/base["source_path"]
                if original_inputs:
                    raw=source_path(key).read_bytes() if use_originals else original_bytes(src,key)
                else:raw=path.read_bytes()
                text=raw.decode("utf-8-sig")
                md=text.splitlines();declared=[{"line":i,"text":line} for i,line in enumerate(md,1) if i<205 and line and
                     any(tag in line for tag in ("起始装备","魔能祈唤","祈唤按","背景增幅后","背景后属性","起始豁免","武器精通","战斗风格","普通专长","魔法物品方案","传奇恩惠","默认三项","不默认"))]
                records=src.execute("SELECT * FROM build_level WHERE identity=? ORDER BY variant,level",(key,)).fetchall()
                for row in records:
                    variant=row["variant"];lv=row["level"];levels=json.loads(row["class_levels"])
                    if sum(levels.values())!=lv:raise ValueError(("level conservation",key,lv,levels))
                    adjusted=dict(config["changes"])
                    if variant==FIGHTER_VARIANT:
                        adjusted={7:{"cha":1,"con":1},11:{"cha":2}}
                    elif not config["source_fixes"]:
                        first=min(adjusted);adjusted[first]=dict(adjusted[first],con=1)
                    stats=dict(zip(ABILITIES,config["scores"]))
                    for when,mods in adjusted.items():
                        if when<=lv:
                            for stat,n in mods.items():stats[stat]+=n
                    mods={k:(v-10)//2 for k,v in stats.items()};pb=2+(lv-1)//4
                    prof=tuple(("str","con") if variant==FIGHTER_VARIANT else config["start_saves"])
                    feat_list=[{"at":when,"name":feat} for when,feat in config["feats"] if when<=lv]
                    for feat in feat_list:
                        if feat["name"].startswith("Resilient: "):prof=(*prof,feat["name"].split(": ",1)[1][:3])
                    normal,pact=slots(levels,config["subclasses"])
                    caster={cls:{"ability":SPELL_ABILITY[cls],"mod":mods[SPELL_ABILITY[cls]],"attack":pb+mods[SPELL_ABILITY[cls]],"dc":8+pb+mods[SPELL_ABILITY[cls]]}
                            for cls,n in levels.items() if own_max(cls,n,config["subclasses"].get(cls)) and cls in SPELL_ABILITY}
                    start=next(r["added_class"] for r in records if r["level"]==1 and r["variant"]==variant)
                    hp=sum((HIT_DIE[c]//2+1)*n for c,n in levels.items())+HIT_DIE[start]-(HIT_DIE[start]//2+1)+lv*mods["con"]
                    if any(x["name"]=="Tough" for x in feat_list):hp+=2*lv
                    if any(x["name"]=="Boon of Fortitude" for x in feat_list):hp+=40
                    spells=spell_choices(cat,md,config,levels,slug,records)
                    if slug.startswith("Sorlock"):config_far="Dagger"
                    else:config_far=config["far"]
                    chosen_sub={c:(config["subclasses"].get(c) if n>=3 else None) for c,n in levels.items()}
                    record={"id":key,"variant":variant,"level":lv,"levels":levels,"first_class":start,"proficiency":pb,
                       "stats":stats,"modifiers":mods,"ability_history":{str(j):x for j,x in adjusted.items() if j<=lv},"save_training":prof,
                       "spellcasting":caster,"spell_slots":normal,"pact_slots":pact,"spells":spells,"hit_points":hp,
                       "subclasses":chosen_sub,"unfixed_subclasses":[c for c,n in levels.items() if n>=3 and not chosen_sub[c]],
                       "features":[x for x in feat_list],"weapons":{"near":config["near"],"far":config_far},
                       "attunement_capacity":3+sum(levels.get("Artificer",0)>=g for g in (10,14,18)),
                       "printed_passages":declared,"model_assumptions":config["assumptions"],"source_path":base["source_path"],
                       "progression_line":row["source_line"],"source_sha256":digest(raw),"progression_basis":row["basis"]}
                    from .named_features import capacities
                    if slug=="技能控制混合":record["weapons"]["near"]="Shortsword"
                    if slug=="魔法装备武器平台" and levels.get("Artificer",0)<3:record["weapons"]["near"]="Dagger"
                    if slug=="魅力武器前排":
                        for cls,names in record["spells"]["prepared"].items():record["spells"]["prepared"][cls]=[v for v in names if v!="Spirit Shroud"]
                        record["optional_source_spells"]={"TCE":["Spirit Shroud"]}
                    record.update(capacities(slug,record))
                    proof=digest(record)
                    dst.execute("INSERT OR REPLACE INTO build VALUES(?,?,?,?,?,?)",(key,variant,lv,packed(record),proof,base["source_path"]))
                    summaries.append((key,variant,lv,proof))
        dst.commit()
        summaries=[tuple(r) for r in dst.execute("SELECT id,variant,level,proof FROM build ORDER BY id,variant,level")]
        return {"works":len({v[0] for v in summaries}),"careers":len({v[:2] for v in summaries}),"levels":len(summaries),"sha_of_cards":digest(summaries)}
    finally:dst.close();src.close()


def card(output,identity,level,variant="default"):
    db=connection(Path(output)/PERSONAL_ARCHIVE)
    try:r=db.execute("SELECT card,proof FROM build WHERE id=? AND variant=? AND level=?",(identity,variant,level)).fetchone()
    finally:db.close()
    if r is None:raise KeyError((identity,level,variant))
    obj=unpack(r[0])
    if digest(obj)!=r["proof"]:raise ValueError((identity,level,"card provenance mismatch"))
    return obj
