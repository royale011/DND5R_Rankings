"""Source-qualified alternative casts and the two AU build comparisons."""
from dataclasses import replace
from functools import lru_cache
from ..model import Access, Route, attack, auto, budget, cantrip, dice, knows, primary, proficiency, save, spell_data, read
from ..spells import ONGOING
from .adoption import dice_size, mod_for, profile, slot_owner
from .shared import expanded_spells

EVOCATION = ("Chromatic Orb","Shatter","Fireball","Vitriolic Sphere","Wall of Force")
CONJURATION = ("Entangle","Misty Step","Conjure Animals","Dimension Door","Conjure Elemental")
EVOKE_LABELS = {"橡棍刀法":"Booming Blade","魔能爆":"Eldritch Blast","火焰箭":"Fire Bolt",
                "酸液飞溅":"Acid Splash","剑刃爆发":"Sword Burst","翠炎剑":"Green-Flame Blade",
                "粉碎音波":"Shatter","燃烧之手":"Burning Hands","雷鸣波":"Thunderwave",
                "火球术":"Fireball","冰风暴":"Ice Storm","灼热射线":"Scorching Ray",
                "烈焰斩":"Searing Smite","炽焰斩":"Searing Smite","至圣斩":"Divine Smite",
                "神圣斩":"Divine Smite"}

def selected_slot(cls, level, spec=None):
    return slot_owner(cls, spec)

@lru_cache(None)
def hero_spells(hero):
    lookup=read("generated/gendata-spell-source-lookup.json")
    return frozenset(n for n,(obj,_) in spell_data().items()
        if hero in lookup.get(obj["source"].lower(),{}).get(n.lower(),{}).get("class",{}).get("WoW",{}))

def hero_portfolio(spec,level,lane,base):
    if spec is None or spec.file_class not in ("deathknight","demonhunter"):return base
    hero="Death Knight" if spec.file_class=="deathknight" else "Demon Hunter"
    allowed=hero_spells(hero)
    def legal(r):
        if r.access.gear or r.access.build:return True
        if any(cn in r.name and en not in allowed for cn,en in (("魂灵环绕","Spirit Shroud"),("神圣武器","Holy Weapon"))):return False
        return all(e.get("castSpell", "True Strike") in allowed or e.get("cantrip") or not e.get("castSpell")
                   for t in r.turns for e in t)
    extras=expanded_spells(spec.cls,level,lane,allowed,casting=mod_for(spec.cls,level,spec))
    return [r for r in base+extras if legal(r)]

def has_source(cls, level, name, spec=None):
    key=profile(cls,spec)
    if spec and spec.file_class in ("deathknight","demonhunter"):
        return name in hero_spells("Death Knight" if spec.file_class=="deathknight" else "Demon Hunter")
    if key == "Arcane Trickster":
        return level>=3 and "Wizard" in spell_data()[name][1]
    if key == "Warrior of the Mystic Arts":
        return level>=3 and "Sorcerer" in spell_data()[name][1]
    return knows(slot_owner(cls,spec), level, name)

def native_extras(cls,level,lane,spec=None):
    """Cold openings; separate slots for each simultaneous creature."""
    slot_cls=selected_slot(cls,level,spec)
    if not budget(slot_cls,level,False):return []
    near=lane.startswith("close")
    sus=lane.endswith("sustained")
    area=lane.endswith("aoe")
    count=(2 if near else 3) if area else 1
    mod=mod_for(cls,level,spec); atk=proficiency(level)+mod
    dc=8+atk; stride=cantrip(level)
    fallback=attack(dice(1,8)+dice(stride-1,6),mod,atk,weapon="main",cantrip=True,castSpell="True Strike")
    out=[]
    def has(name):return has_source(cls,level,name,spec)
    if near and has("Arcane Pulse"):
        e=save(dice(1,8),dc,"con",half=False,targets=count,castSpell="Arcane Pulse")
        out.append(Route("奥术脉冲（WoW）",[[e]]*(3 if sus else 1),reach=10,loadout="施法",ledger="10尺内动作戏法，原文仅1d8。"))
    for spend in (0,1):
        pool=budget(slot_cls,level,sus or not spend)
        if not pool:continue
        top=pool[0]
        def add(name, turns, reach, ledger, *, conc=False, occupied=1., special=0):
            if (reach<=15)==near:
                out.append(Route(name,turns,Access(spend,special=special),reach,ledger,"施法",
                                 conc=conc,occupied=occupied))
        if near and has("Lightning Ring") and top>=8:
            ring=save(dice(6,6),dc,"con",targets=count,castSpell="Lightning Ring")
            beam=save(dice(6,6),dc,"dex",targets=count,castSpell="Lightning Ring")
            seq=[ring,beam]
            add("闪电环·光环与射线", [seq]*(3 if sus else 1),10,
                "8环附赠启动再用魔法动作发射直线。两名近距目标均在光环及直线上；每轮每敌至多计一次光环。",conc=True)
        if near and has("Combustion") and top>=6:
            flame=auto(dice(3,8),targets=count,castSpell="Combustion")
            add("燃烧（WoW）·近身",[[flame],[flame,fallback],[flame,fallback]] if sus else [[flame]],
                5,"首轮动作启动，各本人回合末计一次近身火伤。")
        if near and has("Consecration") and top>=2 and (sus or area):
            tick=auto(dice(1,8),targets=count,castSpell="Consecration")
            add("奉献（WoW）·三轮阵地",[[tick],[tick],[tick]] if area else [[tick],[tick,fallback],[tick,fallback]],
                15,"首轮设场，按敌人回合开始仍处于区域结算；不作本人立即首轮爆发。",conc=True,occupied=1/3)
        if not near and has("Void Eruption") and top>=5:
            eruption=save(dice(5,6),dc,"con",targets=count,castSpell="Void Eruption")
            ray=attack(dice(2,6),mod,atk,castSpell="Void Eruption")
            first=[eruption] if area else [eruption,fallback]
            add("虚空爆发（WoW）", [first,[ray,fallback],[ray,fallback]] if sus else [first],
                60 if sus else 120 if area else 80,"附赠施法，与首轮无位动作兼容。后续附赠才可以发射虚空箭。",conc=True,occupied=0 if area else 1)
        if not near and has("Moonfire") and not area:
            event=save(dice(top+1,8),dc,"dex",castSpell="Moonfire")
            if sus:event["failExtra"]=dice(top,8)
            seq=[[event,fallback],[fallback],[fallback]] if sus else [[event,fallback]]
            add("月火术（WoW）＋无位动作",seq,60,"附赠月火与动作戏法；爆发只计立刻伤害。")
        if area:continue
        # A full action summons, with independent initiative for Battle Familiar.
        # The 50% late first turn applies to a cold summons within a round, never
        # count the familiar's independently rolled turn in an own-turn burst.
        pets=(("Battle Familiar",2,1,8,3,False),("Summon Dinosaur",6,2,10,5,True),
              ("Summon Plant",5,1,10,3,True))
        for name,minslot,n,face,flat,conc in pets:
            if not has(name) or top<minslot:continue
            pet=attack(dice(n,face),flat+top,atk,count=top//2,pet=True)
            if sus:
                first=dict(pet,triggerChance=.5) if name=="Battle Familiar" else pet
                add(name+"·当战召唤",[[first],[pet,fallback],[pet,fallback]],5 if near else 60,
                    f"动作启动，{top}环。同行生物各用自己行动；战斗魔宠独立先攻，冷启动首轮按一半能行动。",
                    conc=conc)
            if name=="Battle Familiar" and not near:
                # If precast the slot has been consumed. The owner's displayed
                # attack is a cantrip; another highest slot isn't available for free.
                add("战斗魔宠·战前准备＋本人戏法",[[pet,fallback]]*(3 if sus else 1),60,
                    f"预警时支付{top}环；25 GP不消耗、无专注、维持一小时。此处为本人及魔宠整轮。"
                    if sus else "首回合只计本人动作，独立先攻的魔宠攻击不能归入本人回合。",
                    special=1)
                if not sus:out[-1].turns=[[fallback]]
        if not near and sus and has("Battle Familiar") and has("Summon Dinosaur") and len(pool)>=2:
            r,s=pool[:2]
            if r>=6 and s>=2:
                familiar=attack(dice(1,8),3+s,atk,count=s//2,pet=True)
                dinosaur=attack(dice(2,10),5+r,atk,count=r//2,pet=True)
                add("战斗魔宠＋恐龙召唤术",[[familiar,dinosaur],[familiar,dinosaur,fallback],
                    [familiar,dinosaur,fallback]],60,
                    f"预施{s}环魔宠，当战用{r}环独立专注召暴龙；两枚不同法术位都已按两战配对。",conc=True,special=1)
    return out

def _spell_for(route, event, i):
    if event.get("pet") or event.get("deployedActor") or event.get("markOnly") or event.get("ongoingTick"):return None
    if event.get("castSpell"):
        name=event["castSpell"]
        if i and name in ONGOING and "三轮分摊" not in route.name:return None
        return name
    name=route.name
    if name in spell_data():return name
    for zh,en in EVOKE_LABELS.items():
        if zh in name:
            if event.get("weapon") and zh in ("粉碎音波","火球术","冰风暴","雷鸣波"):continue
            if zh in ("至圣斩","神圣斩","烈焰斩","炽焰斩") and not (event.get("first") or event.get("burn")):continue
            if event["kind"]=="attack" and zh in ("酸液飞溅","剑刃爆发","燃烧之手"):continue
            if zh=="灼热射线" and event.get("weapon"):continue
            return en
    return None

def costed_build(cls,level,lane,routes,spec=None):
    """In a weapon-first progression the mental half-feat delays the martial ASI.
    Use a legal light weapon/basic bow from the same loadout where a required
    weapon feat is not yet available; do not keep a pre-feat GWM/PAM package."""
    key=profile(cls,spec)
    martial=key in ("Ranger","Paladin","EldritchKnight","Arcane Trickster","Warrior of the Mystic Arts")
    if not martial:return list(routes)
    out=[]
    for r in routes:
        if r.loadout=="横扫精通":
            out.append(r);continue  # the actual sheet and its feat timing were priced before generating the two rolls
        if cls=="Paladin" and any("weaponSheet" in e for turn in r.turns for e in turn):
            # This weapon sheet already paid the spell-granting feat at an ASI.
            out.append(r)
            continue
        two_feats = r.loadout in ("长柄/重武器","弩","弓") or "长柄" in r.name or "重弓" in r.name
        if two_feats and level<(6 if key=="EldritchKnight" else 8):continue
        if two_feats and level<(12 if key=="EldritchKnight" else 16) and any(
             e.get("whenCrit") or e.get("dice",[])[:1] in ([[1,4,1]],[[1,4,3]]) for t in r.turns for e in t):
            continue
        delay=level<(8 if key=="EldritchKnight" else 12)
        if not delay:
            out.append(r);continue
        def adjust(e):
            if e.get("weapon") and not e.get("cantrip") and not e.get("pet"):
                n=dict(e,bonus=e["bonus"]-1,flat=max(0,e["flat"]-1))
                if n.get("graze"):n["graze"]-=1
                return n
            return e
        out.append(r.variant(turns=[[adjust(e) for e in t] for t in r.turns]))
    return out

def feat_spells(cls,level,lane,spec,option):
    return expanded_spells(cls,level,lane,EVOCATION if option=="evocation" else CONJURATION,
                           casting=mod_for(cls,level,spec),slot_class=slot_owner(cls,spec))

def empowered(cls,level,lane,routes,spec=None):
    name="塑能专家"
    routes=[r for r in routes if r.name!="储法物品·粉碎音波" or
            cls=="Artificer" and spec and spec.name in ("Armorer","Artillerist")]
    benefited=[]
    for r in routes:
        if r.portable_area or r.loadout in ("独立物品","形态"):continue
        changed=False;turns=[]
        # Reserve half the day's dice for healing and divide the remainder over
        # the two ordinary fights. Burst can expressly consume two still unused.
        left=min(level//4 if lane.endswith("sustained") or not r.access.spend else 2,6)
        for i,t in enumerate(r.turns):
            nt=[]; n=min(2,left); found=False
            for e in t:
                en=_spell_for(r,e,i)
                if n and en in spell_data() and spell_data()[en][0]["school"]=="V":
                    e=dict(e,oneRollRider=dice(n,dice_size(cls)),oneRollRiderCrit=False)
                    found=True;changed=True
                nt.append(e)
            if found:left-=n
            turns.append(nt)
        if changed:
            benefited.append(r.variant(name=name+"／"+r.name,turns=turns,
                ledger=r.ledger+" 塑能助燃在施放轮只加一次伤害掷骰；共享范围骰按人数结算。"))
    return routes+benefited
