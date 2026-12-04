"""从既有的逐职业规则、成长卡与原书怪物生成冒险日的固定输入。"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache, cached_property
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
NOTES = HERE.parents[1]
PREVIOUS = NOTES / "overall-score-trial"
sys.path.insert(0, str(PREVIOUS))
from shared import ROOT, SUBJECTS, SUBS, CLASSES, groups
from actor import Subject, available_cards, investment_choices, parse_num
from cards import Card, SPELL, ATTR, native
from common import chassis, js, tier, pb
from corpus import variants
from gear import PRIMARY, weights
from registry import MODES
from trial import career_weights
from recon_cards import WINDOWS
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED

CACHE = Path(os.environ.get("DND5R_TRIAL_CACHE", ROOT / "tmp" / "tier-adventure-days"))
# Slots, components and timing come directly from the spell. The scenario resolver
# chooses from explicit relevant uses and does not grant a spell from its class list alone.
SPELL_NAMES = """Aid|Alarm|Arcane Eye|Banishment|Bless|Calm Emotions|Chain Lightning|Charm Person|Clairvoyance|Command|Commune|Commune with Nature|Comprehend Languages|Contact Other Plane|Counterspell|Create Food and Water|Create or Destroy Water|Cure Wounds|Detect Magic|Detect Thoughts|Dimension Door|Disguise Self|Disintegrate|Dispel Magic|Entangle|Etherealness|Fabricate|Faerie Fire|Find Familiar|Fireball|Fly|Freedom of Movement|Gate|Greater Invisibility|Greater Restoration|Guidance|Healing Word|Heal|Hindsight|Hold Monster|Hold Person|Hypnotic Pattern|Invisibility|Knock|Lesser Restoration|Locate Object|Mass Cure Wounds|Mass Heal|Mass Healing Word|Mass Suggestion|Mending|Message|Misty Step|Pass without Trace|Passwall|Plane Shift|Plant Growth|Polymorph|Power Word Heal|Power Word Kill|Purify Food and Drink|Ray of Frost|Revivify|Scrying|Sending|Shatter|Shield|Silence|Slow|Speak with Animals|Speak with Dead|Spike Growth|Spirit Guardians|Suggestion|Synaptic Static|Telekinesis|Teleport|Teleportation Circle|Tongues|Transport via Plants|True Seeing|Vortex Warp|Wall of Force|Wall of Stone|Water Breathing|Water Walk|Web|Wish|Word of Recall|Zone of Truth|Meteor Swarm|Healing Spirit|Aura of Vitality|Enhance Ability|Forcecage|Resilient Sphere|Major Image|Illusory Script|Find the Path|Divination|Stone Shape|Summon Construct|Conjure Barrage|Lightning Bolt|Dissonant Whispers|Magic Missile|Mirror Image|Divine Shield|Heroism|Goodberry|Foresight|Death Ward|Spare the Dying|Eldritch Blast|Fire Bolt|Starry Wisp|Sacred Flame|Vicious Mockery""".split("|")
from dpr.published_sources import drops
from dpr.resource_matrix.model import spell_data
PREVIOUS_SOURCES={"XPHB","AU","WoW","EFA","FRHoF","TCE","XGE","FTD","PHB"}
SPELL_NAMES = tuple(dict.fromkeys(n for n in [*SPELL_NAMES,"Holy Nova","Prayer of Mending","Beacon of Hope","Feather Fall",
    *(n for n,(row,classes) in spell_data().items() if row["source"] not in PREVIOUS_SOURCES)] if n in SPELL))
# Fixed alternatives in the existing reconnaissance career (its original
# weight and gear remain intact). A Wizard learns the new spell in place of
# the old book entry. Each replacement removes a real prepared spell, too.
PUBLISHED_REPLACEMENTS={
    "Bard":(("Dissonant Whispers","Silvery Barbs"),),
    "Sorcerer":(("Magic Missile","Silvery Barbs"),),
    "Wizard":(("Feather Fall","Silvery Barbs"),),
    "Cleric":(("Banishment","Holy Nova"),),
    "Warlock":(("Misty Step","Flock of Familiars"),)}
SKILLS = {"Athletics":"str","Stealth":"dex","Tools":"dex","Investigation":"int","Arcana":"int","Perception":"wis",
          "Survival":"wis","Insight":"wis","Persuasion":"cha","Deception":"cha","Intimidation":"cha","Nature":"int","Medicine":"wis"}
MOBS = {
    "MM": "Goblin|Bugbear|Fire Snake|Guard|Kobold|Cultist|Orc|Orog|Hill Giant|Fire Giant|Gargoyle|Animated Armor|Shield Guardian|Mage|Behir|Gibbering Mouther|Aboleth|Beholder|Iron Golem|Archmage|Glabrezu|Flameskull|Arcanaloth|Pit Fiend|Horned Devil|Myconid Adult|Erinyes|Air Elemental|Water Elemental|Gnoll|Death Knight|Hell Hound|Ogre|Hobgoblin|Wight",
    "XMM": "Adult Black Dragon|Darkmantle|Lich|Ghoul|Cultist Fanatic|Young Red Dragon|Mind Flayer",
    "TftYP":"Dread Warrior|Thayan Warrior|Thayan Apprentice", "HotDQ":"Ambush Drake",
    "DoSI":"Fume Drake", "KftGV":"Clockwork Defender|Clockwork Observer", "CM":"Lichen Lich",
    "JttRC":"Whistler","VEoR":"Windfall|Kas the Betrayer|Vecna the Archlich",
    "PaBTSO":"Mind Flayer Prophet","ICC":"Sister Svalna"
}
# Named action selected for the representative attack routine. All other enemy
# turns use the encounter-specific objective or special action defined in scenes.
ATTACKS = {
    "Goblin":("Shortbow",1),"Bugbear":("Morningstar",1),"Fume Drake":("Bite",1),"Fire Snake":("Bite",1),
    "Guard":("Spear",1),"Kobold":("Sling",1),"Cultist":("Scimitar",1),"Orc":("Greataxe",1),
    "Orog":("Greataxe",2),"Fire Giant":("Greatsword",2),"Hill Giant":("Greatclub",2),
    "Clockwork Defender":("Electrified Bite",1),"Shield Guardian":("Fist",2),"Animated Armor":("Slam",2),
    "Gargoyle":("Claws",1),"Adult Black Dragon":("Rend",3),"Darkmantle":("Crush",1),
    "Dread Warrior":("Battleaxe",2),"Thayan Warrior":("Longsword",2),"Thayan Apprentice":("Dagger",1),
    "Lichen Lich":("Wither",4),"Behir":("Bite",1),"Whistler":("Psychic Swipe",3),"Gibbering Mouther":("Bites",1),
    "Lich":("Eldritch Burst",3),"Sister Svalna":("",2),"Iron Golem":("Slam",2),"Windfall":("",2),
    "Kas the Betrayer":("Vengeful Sword",3),"Vecna the Archlich":("Afterthought",2),
    "Mage":("Dagger",1),"Archmage":("Dagger",1),"Mind Flayer Prophet":("",1),"Flameskull":("Fire Ray",2),"Death Knight":("Longsword",3),
    "Glabrezu":("Pincer",2),"Arcanaloth":("Claw",1),"Pit Fiend":("Bite",1)
}

def written_json(path, obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode("utf8")
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(gzip.compress(raw,compresslevel=3,mtime=0))
    return hashlib.sha256(raw).hexdigest()


def monsters():
    index=js("bestiary/index.json")
    out={}
    for source, names in MOBS.items():
        monsters_in_book={m["name"]:m for m in js("bestiary/"+index[source])["monster"]}
        for name in names.split("|"):
            m=monsters_in_book[name]
            if "_copy" in m:
                cp=m["_copy"]
                parent=next(x for x in js("bestiary/"+index[cp["source"]])["monster"] if x["name"]==cp["name"])
                m={**parent,**m}
            cr=m.get("cr","0")
            if isinstance(cr,dict):cr=cr["cr"]
            parts=str(cr).split("/")
            cr=float(parts[0])/(float(parts[1]) if len(parts)>1 else 1)
            ac=m["ac"][0];ac=ac["ac"] if isinstance(ac,dict) else ac
            acts=[(a["name"],str(a.get("entries"))) for a in m.get("action",[]) if "{@hit " in str(a.get("entries"))]
            chosen,count=ATTACKS.get(name,("",1))
            act,entry=next(((n,s) for n,s in acts if n.lower().startswith(chosen.lower())),acts[0] if acts else ("",""))
            damage_text=(entry.partition("{@h}")[2] or entry).split(" or ")[0]
            dmg=[tuple(int(v or 0) for v in (n,d,flat.replace(" ","") if flat else "0"))
                 for n,d,flat in re.findall(r"\{@damage (\d+)d(\d+)([ ]*[+-][ ]*\d+)?\}",damage_text)]
            if not dmg:
                dmg=[tuple(int(v or 0) for v in (n,d,flat.replace(" ","") if flat else "0"))
                     for n,d,flat in re.findall(r"\{@damage (\d+)d(\d+)([ ]*[+-][ ]*\d+)?\}",entry)]
            hit=re.search(r"\{@hit (\d+)\}",entry)
            traits=" ".join(a["name"] for a in m.get("trait",[]))
            lr=re.search(r"Legendary Resistance \((\d+)",traits)
            ty=m.get("type","");ty=ty["type"] if isinstance(ty,dict) else ty
            sav=[int(m.get("save",{}).get(a,(m.get(a,10)-10)//2)) for a in ATTR]
            initiative=m.get("initiative",{})
            init=(m.get("dex",10)-10)//2+initiative.get("proficiency",0)*max(2,2+(int(cr)-1)//4)
            init+=int(initiative.get("bonus",0))
            def listtypes(key):
                vals=m.get(key,[])
                basic=[v for v in vals if isinstance(v,str)]
                nonmagic=any(isinstance(v,dict) and "nonmagical" in str(v) for v in vals)
                return [*basic,*(["mundane"] if nonmagic else [])]
            out[name]=dict(name=name,source=source,hp=m["hp"]["average"],ac=ac,cr=cr,type=ty,init=init,initEdge=initiative.get("advantageMode",""),
                save=sav,lr=int(lr[1]) if lr else 0,mr="Magic Resistance" in traits,
                immune=listtypes("immune"),resist=listtypes("resist"),condition=listtypes("conditionImmune"),
                attack=act,hit=int(hit[1]) if hit else 0,dice=dmg[:2 if "plus " in damage_text.lower() else 1],swings=int(count))
    return out


def cache_properties():
    # Fixed, immutable cards. Avoid recomputing their prepared list for every
    # possible spell. The cache lives on this instance only.
    for cls in (Card,Subject):
        for name,p in list(vars(cls).items()):
            if isinstance(p,property):
                wrapper=cached_property(p.fget)
                wrapper.__set_name__(cls,name)
                setattr(cls,name,wrapper)


@cache
def reloadable(card):
    return [name for name in SPELL_NAMES if card.base_access(name)=="换备"]


def profile(c):
    rules=getattr(c,"rules",{})
    short=c.spec.short if isinstance(c,Subject) and c.lv>=3 else ""
    stats=[c.stat(a) for a in ATTR]
    skills=[]
    for name,attr in SKILLS.items():
        if name=="Tools":
            # Actual thieves' tools proficiency is independent of Sleight of Hand.
            trained=c.cls in ("Artificer","Rogue")
            skills.append(c.stat("dex")+c.prof*trained+(5 if "gloves" in c.gear else 0))
        else:
            skills.append(c.mod(name,attr))
    flags={k:sorted({v for _,v in vv}) for k,vv in rules.items()}
    skill_traits=[]
    for k in ("skillfloor","skilldie","skilladv"):
        for name,val in rules.get(k,()):
            pool=val.split("/")[-1].rstrip("!")
            skill_traits.append((k,name,val.split("/")[0].split(","),parse_num(c,pool),val.endswith("!")))
    active=[];flex=[];bookrit=[];single=[];arcanum=[];mastery=[]
    for n in SPELL_NAMES:
        mode=c.base_access(n,ritual=False)
        if mode=="换备":flex.append(n)
        elif mode:
            active.append(n)
            if mode in ("子职免槽","招牌","宗主"):single.append(n)
            if mode=="秘奥":arcanum.append(n)
            if mode in ("精通","坟茔殁语","书契"):mastery.append(n)
        if SPELL[n].get("meta",{}).get("ritual") and c.base_access(n,ritual=True) in ("书中仪式","书契"):
            bookrit.append(n)
    if c.cls=="Ref":true_skills=[]
    else:true_skills=[s for s in SKILLS if c.trained(s)]
    value=dict(cls=c.cls,short=short,level=c.lv,pb=c.prof,hp=c.hp,ac=c.ac,speed=c.speed,dc=c.dc,
                stat=stats,save=[c.save_mod(a) for a in ATTR],skills=skills,trained=true_skills,atts=c.attacks,
                slots=c.slots,prime=c.prime,gear=sorted(c.gear),known=active,flex=flex,ritual=bookrit,
                releasable=[n for n in c.known if n in SPELL_NAMES and (not isinstance(c,Subject) or n not in c.extra[0])],
                prepCapacity=sum(not isinstance(c,Subject) or n not in c.extra[0] for n in c.known),
                shortBook=reloadable(replace(c,stock=PRIMARY[0],window=WINDOWS[2])),
                longBook=reloadable(replace(c,stock=PRIMARY[0],window=WINDOWS[3])),
                free=single,arcanum=arcanum,mastery=mastery,stored=c.stored(),readyDI=c.intervention,
                greater=c.greater,lay=c.lay,inspire=c.bi,flags=flags,skillTraits=skill_traits,
                mode=getattr(c,"mode",""),evocation=bool(c.feat_at))
    if c.sheet=="侦察卡" and c.cls in PUBLISHED_REPLACEMENTS:
        for old,new in PUBLISHED_REPLACEMENTS[c.cls]:
            if old not in value["releasable"] or new in value["known"] or SPELL[new]["level"]>c.rank or not native(c.cls,new):continue
            if old in value["known"]:value["known"].remove(old)
            value["known"].append(new);value["releasable"].remove(old);value["releasable"].append(new)
            for group in ("shortBook","longBook","flex"):
                if old in value[group] and c.cls=="Wizard":value[group]=[x for x in value[group] if x!=old]
    return value


def variants_of(key,lv):
    if key not in SUBS:
        for variant,w in variants(key,lv) if key!="Ref" else (("标准",1),):
            yield float(w),Card(key,lv,variant=variant)
        return
    s=SUBS[key]
    charts=groups(s)
    for (v,p),branch,mode,(investment,chance) in itertools.product(career_weights(key,lv),range(len(charts)),MODES[key],investment_choices(key)):
        yield float(p*chance)/(len(charts)*len(MODES[key])),Subject(s.cls,lv,variant=v,key=key,branch=branch,mode=mode,invest=investment)


def level_inputs(lv):
    cache_properties_once()
    profiles=[];ids={};families={}
    # Keep windows/gear paired at sampling time for candidate, peers and Ref.
    for key in ("Ref",*(k for k in SUBJECTS if k not in SUPERSEDED)):
        fam=[]
        for window in WINDOWS:
            stock_rows=[]
            for stock in PRIMARY:
                probs=Counter()
                for w,c in variants_of(key,lv):
                    card=replace(c,window=window,stock=stock)
                    alternatives=available_cards(card) if isinstance(card,Subject) else (card,)
                    unique=[]
                    for a in alternatives:
                        val=fingerprint(a)
                        if val not in ids:
                            ids[val]=len(profiles);profiles.append(json.loads(val))
                        unique.append(ids[val])
                    alternatives_id=tuple(sorted(set(unique)))
                    probs[alternatives_id]+=w
                if abs(sum(probs.values())-1)>1e-8:raise ValueError((key,lv,window,stock))
                stock_rows.append([[list(alts),v] for alts,v in probs.items()])
            fam.append(stock_rows)
        families[key]=fam
    out=dict(lv=lv,profiles=profiles,families=families,gearWeights=list(map(float,weights(tier(lv)))))
    digest=written_json(CACHE/f"level-{lv}.json.gz",out)
    fingerprint.cache_clear()
    reloadable.cache_clear()
    print(f"{lv:02}级 {len(profiles)}种有效人物配置 {digest[:10]}",flush=True)
    return lv,digest


@cache
def cache_properties_once():
    cache_properties()


@cache
def fingerprint(card):
    return json.dumps(profile(card),ensure_ascii=False,sort_keys=True,separators=(",",":"))


def world_definition(*,names=None):
    names=SPELL_NAMES if names is None else names
    cardfile=HERE.parent/"cards.json"
    public=json.loads(cardfile.read_text("utf8"))
    physical={n:{"level":SPELL[n]["level"],"conc":any(d.get("concentration") for d in SPELL[n]["duration"]),
                 "ritual":bool(SPELL[n].get("meta",{}).get("ritual")),"time":SPELL[n]["time"][0],
                 "source":SPELL[n]["source"],"material":SPELL[n].get("components",{}).get("m")}
              for n in names}
    resources={}
    for cls in CLASSES:
        group=next(g for g in chassis(cls)["classTableGroups"] if g.get("rows"))
        resources[cls]=[{col: value.get("value",0) if isinstance(value,dict) else int(value)
                         for col,value in zip(group["colLabels"],row)
                         if col in ("Rages","Rage Damage","Channel Divinity","Second Wind","Focus Points","Wild Shape","Favored Enemy","Sorcery Points")}
                        for row in group["rows"]]
    return dict(monsters=monsters(),spells=physical,skills=list(SKILLS),tables=resources,
        clericList=[n for n in names if native("Cleric",n)],cards=public["cards"])

def world():
    CACHE.mkdir(parents=True,exist_ok=True)
    written_json(CACHE/"world.json.gz",world_definition())


def prepare(levels,workers):
    world()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results=dict(pool.map(level_inputs,levels))
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)))
    parser.add_argument("--workers",type=int,default=5)
    parser.add_argument("--world-only",action="store_true")
    args=parser.parse_args()
    if args.world_only:world()
    else:prepare(args.levels,args.workers)
