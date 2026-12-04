"""两套事先固定的 2024 无子职施法席位。索引对应职业表逐级增加的准备名额。"""
import json
from functools import lru_cache

from measure import DATA
from seats import BOOK, DAILY

NAMES={"Wizard":"法师","Bard":"吟游诗人","Cleric":"牧师","Druid":"德鲁伊","Sorcerer":"术士","Warlock":"魔契师"}
TIERS=((1,4),(5,10),(11,16),(17,20))
SHEETS=("混合卡","侦察卡")
WINDOWS=("临场","12分钟简报","简报＋短休","简报＋长休")


def data(path):
    return json.loads((DATA/path).read_text("utf-8-sig"))


CLASSES={c:next(r for r in data(f"class/class-{c.lower()}.json")["class"] if r["source"]=="XPHB")
         for c in NAMES}
SPELLS={r["name"]:r for src in ("xphb","au") for r in data("spells/spells-"+src+".json")["spell"]}
SOURCES=data("spells/sources.json")


def parts(line):
    return tuple(x.strip() for x in line.split("|"))


# 顺序按准备数首次增长的时点。三种升级更换法术的职业均无需靠撤换来实现这两条成长轨迹。
DAILY_LISTS={
"Bard":parts("Healing Word|Dissonant Whispers|Faerie Fire|Comprehend Languages|Detect Magic|Suggestion|Invisibility|Hypnotic Pattern|Dispel Magic|Leomund's Tiny Hut|Dimension Door|Polymorph|Greater Restoration|Synaptic Static|Wall of Force|Mass Suggestion|Forcecage|Mind Blank|Wish|Foresight|True Polymorph|Power Word Stun"),
"Cleric":parts("Bless|Cure Wounds|Healing Word|Command|Shield of Faith|Aid|Silence|Revivify|Spirit Guardians|Dispel Magic|Banishment|Death Ward|Insect Plague|Greater Restoration|Raise Dead|Heal|Plane Shift|Holy Aura|Mass Heal|True Resurrection|Earthquake|Freedom of Movement"),
"Druid":parts("Entangle|Healing Word|Goodberry|Fog Cloud|Faerie Fire|Pass without Trace|Lesser Restoration|Call Lightning|Plant Growth|Dispel Magic|Polymorph|Freedom of Movement|Greater Restoration|Wall of Stone|Reincarnate|Heal|Plane Shift|Animal Shapes|Foresight|True Resurrection|Earthquake|Mass Cure Wounds"),
"Sorcerer":parts("Shield|Magic Missile|Mage Armor|Chromatic Orb|Misty Step|Web|Suggestion|Fireball|Counterspell|Hypnotic Pattern|Dimension Door|Polymorph|Synaptic Static|Hold Monster|Dispel Magic|Disintegrate|Teleport|Power Word Stun|Wish|Meteor Swarm|Telekinesis|Globe of Invulnerability"),
"Warlock":parts("Hex|Armor of Agathys|Hellish Rebuke|Misty Step|Suggestion|Hunger of Hadar|Counterspell|Banishment|Dimension Door|Hold Monster|Scrying|Dispel Magic|Invisibility|Fly|Tongues"),
}
# 交换指定成长选择。每份替代表是一张贯穿生涯的人物卡。
SCOUT_SWAPS={
"Bard":{"Invisibility":"Enhance Ability","Dispel Magic":"Clairvoyance","Leomund's Tiny Hut":"Speak with Dead",
        "Greater Restoration":"Scrying","Wall of Force":"Commune with Nature","Mind Blank":"Moment of Prescience","Wish":"Hindsight","Foresight":"Wish","Power Word Stun":"Foresight"},
"Cleric":{"Aid":"Enhance Ability","Revivify":"Clairvoyance","Dispel Magic":"Speak with Dead","Insect Plague":"Commune","Greater Restoration":"Scrying"},
"Druid":{"Pass without Trace":"Enhance Ability","Greater Restoration":"Commune with Nature","Wall of Stone":"Scrying"},
"Sorcerer":{"Chromatic Orb":"Comprehend Languages","Web":"Enhance Ability","Counterspell":"Clairvoyance"},
"Warlock":{"Hold Monster":"Scrying","Scrying":"Hold Monster"},
}
ARCANA={11:"True Seeing",13:"Forcecage",15:"Glibness",17:"Foresight"}
WIZARD_BOOK=BOOK+tuple(parts(s) for s in (
    "Disintegrate|Contingency","Speak with Dead|Contact Other Plane","Teleport|Forcecage","Project Image|Etherealness",
    "Mind Blank|Demiplane","Maze|Moment of Prescience","Wish|Meteor Swarm","Hindsight|Foresight",
    "Gate|Time Stop","True Polymorph|Power Word Kill"))
WIZARD_SWAPS={"Web":"Enhance Ability","Fireball":"Clairvoyance","Clairvoyance":"Speak with Dead",
              "Speak with Dead":"Web","Wall of Stone":"Divination","Demiplane":"Moment of Prescience",
              "Moment of Prescience":"Antimagic Field","Meteor Swarm":"Hindsight","Hindsight":"Meteor Swarm"}
EARLY=(
    parts("Shield|Mage Armor|Magic Missile|Find Familiar"),
    parts("Shield|Mage Armor|Magic Missile|Feather Fall|Burning Hands"),
    parts("Shield|Mage Armor|Magic Missile|Feather Fall|Web|Misty Step"),
    parts("Shield|Mage Armor|Magic Missile|Feather Fall|Web|Misty Step|Invisibility"))
POST_DAILY=DAILY+("Disintegrate","Teleport","Etherealness","Mind Blank","Maze","Contingency","Wish","Foresight","Forcecage","Scrying")


def primary(lv):
    return 3+(lv>=4)+(lv>=8)


def pb(lv):
    return 2+(lv-1)//4


def tier(lv):
    return next(n for n,(a,b) in enumerate(TIERS,1) if a<=lv<=b)


@lru_cache(None)
def slots(cls,lv):
    table=CLASSES[cls]["classTableGroups"]
    if cls=="Warlock":
        row=table[0]["rows"][lv-1]
        return tuple(row[-2] if i==row[-1] else 0 for i in range(1,10))
    return tuple(next(t["rowsSpellProgression"] for t in table if "rowsSpellProgression" in t)[lv-1])


def native(cls,name):
    item=SPELLS[name]
    pool=SOURCES[item["source"]].get(name,{}).get("class",[])
    return any(r["name"]==cls and r["source"]=="XPHB" for r in pool)


@lru_cache(None)
def wizard_book(lv,sheet):
    substitutions=WIZARD_SWAPS if sheet==SHEETS[1] else {}
    return tuple(substitutions.get(name,name) for pair in WIZARD_BOOK[:lv] for name in pair)


def wizard_extra(lv,sheet):
    mastery=() if lv<18 else (("Magic Missile","Web") if sheet==SHEETS[0] else ("Comprehend Languages","Enhance Ability"))
    signature=() if lv<20 else (("Fireball","Counterspell") if sheet==SHEETS[0] else ("Clairvoyance","Speak with Dead"))
    return mastery,signature


@lru_cache(None)
def prepared(cls,lv,sheet):
    count=CLASSES[cls]["preparedSpellsProgression"][lv-1]
    if cls=="Wizard":
        base=EARLY[lv-1] if lv<=4 else POST_DAILY[:count]
        if sheet==SHEETS[1]:
            base=tuple(WIZARD_SWAPS.get(x,x) for x in base)
            swaps={"Magic Missile":"Comprehend Languages"}
            if 10<=lv<20:swaps["Wall of Force"]="Scrying"
            if lv>=15:swaps["Etherealness"]="Moment of Prescience"
            if lv>=17:swaps["Mind Blank"]="Hindsight"
            base=tuple(swaps.get(x,x) for x in base)
        mastery,signature=wizard_extra(lv,sheet)
        always=set(mastery+signature)
        kept=[n for n in base if n not in always]
        for n in ("Scrying","Contact Other Plane","Hindsight","Project Image","Greater Invisibility","Detect Magic",*wizard_book(lv,sheet)):
            if len(kept)==count:break
            if n in wizard_book(lv,sheet) and n not in kept and n not in always:kept.append(n)
        return tuple(kept)
    base=DAILY_LISTS[cls][:count]
    swaps=SCOUT_SWAPS[cls] if sheet==SHEETS[1] else {}
    return tuple(swaps.get(x,x) for x in base)


def has_slot(cls,lv,name):
    r=SPELLS[name]["level"]
    return sum(slots(cls,lv)[r-1:])>0


def access(cls,lv,sheet,name,window,*,ritual_time=False):
    """返回已付款方式。每个带简报的题目只要求一次换备；并用的选项另查。"""
    if cls=="Wizard":
        mastery,signature=wizard_extra(lv,sheet)
        if name in mastery:return "法术精通"
        if name in signature:return "招牌法术"
    if name in prepared(cls,lv,sheet):return "常备"
    if cls=="Warlock":
        if name in (v for k,v in ARCANA.items() if lv>=k):return "固定秘奥"
        if name=="Contact Other Plane" and lv>=9:return "联络宗主"
        if name=="Speak with Dead" and sheet==SHEETS[1] and lv>=7:return "坟茔殁语"
        if name in ("Find Familiar","Detect Magic"):return "书契仪式"
        if name=="Comprehend Languages" and window in WINDOWS[2:]:return "重结书契"
    if cls=="Druid" and name=="Speak with Animals":return "德鲁伊语常备"
    if cls=="Cleric" and lv>=10 and native(cls,name) and SPELLS[name]["level"]<=5:
        if window!=WINDOWS[3]:return "神圣干预"
    if cls=="Wizard" and name in wizard_book(lv,sheet):
        if ritual_time and SPELLS[name].get("meta",{}).get("ritual"):return "法术书仪式"
        if window==WINDOWS[3] or (lv>=5 and window==WINDOWS[2]):return "从书换备"
    if cls in ("Druid","Cleric") and window==WINDOWS[3] and native(cls,name) and has_slot(cls,lv,name):
        return "长休换备"
    return ""


def validate_cards():
    for cls in NAMES:
        for sheet in SHEETS:
            prior=set()
            for lv in range(1,21):
                spells=prepared(cls,lv,sheet)
                count=CLASSES[cls]["preparedSpellsProgression"][lv-1]
                assert len(spells)==len(set(spells))==count,(cls,sheet,lv,spells)
                for n in spells:
                    secrets=cls=="Bard" and lv>=10 and any(native(k,n) for k in ("Cleric","Druid","Wizard"))
                    assert (native(cls,n) or secrets) and has_slot(cls,lv,n),(cls,lv,n)
                if cls=="Wizard":
                    book=wizard_book(lv,sheet)
                    mastery,signature=wizard_extra(lv,sheet)
                    assert len(book)==len(set(book))==6+2*(lv-1)
                    assert set(spells)<=set(book),(sheet,lv,set(spells)-set(book))
                    assert all(has_slot(cls,lv,n) and native(cls,n) for n in book)
                    assert not set(spells)&set(mastery+signature) and set(mastery+signature)<=set(book)
                    assert all(SPELLS[n]["time"][0]["unit"]=="action" for n in mastery)
                    assert not mastery or tuple(SPELLS[n]["level"] for n in mastery)==(1,2)
                    assert all(SPELLS[n]["level"]==3 for n in signature)
                if cls in ("Bard","Sorcerer","Warlock"):
                    assert prior<=set(spells),(cls,lv,"超出预定的固定成长选择")
                prior=set(spells)
    assert all(native("Warlock",name) and SPELLS[name]["level"]==(lv+1)//2 for lv,name in ARCANA.items())
