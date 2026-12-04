"""One level-20 caster turn, against the full-health XMM Tarrasque at 5 or 60 ft.

Spells are chosen before combat for each individual build. The target spends
its remaining Legendary Resistances to avoid immediate HP loss. These cold
openers require at most two saves, so every consequential save succeeds.
Return a set of measured witnesses; an empty result means no modeled route.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import comb, fsum
from .resource_matrix.model import CLASSES, knows, read, spell_data


@dataclass(frozen=True)
class SpellCandidate:
    name: str
    source: str
    reach: int
    start: str
    slot: int
    raw: float
    effective: float
    kill: float
    note: str
    maximum: int

    @property
    def conditions(self):return self.note


@dataclass(frozen=True)
class Packet:
    n: int
    d: int
    type: str
    flat: int=0
    critical_dice: bool=True


@dataclass(frozen=True)
class Hit:
    packets: tuple
    bonus: int
    crit: int=20
    double: bool=False
    edge: bool=False
    disadvantage: bool=False


@lru_cache(None)
def monster():
    return next(m for m in read("bestiary/bestiary-xmm.json")["monster"] if m["name"]=="Tarrasque")


@lru_cache(None)
def pmf(n,die,minimum=1):
    pool=[1.]
    for _ in range(n):
        successor=[0.]*(len(pool)+die)
        for i,p in enumerate(pool):
            for j in range(1,die+1):successor[i+max(j,minimum)]+=p/die
        pool=successor
    return tuple(pool)


@lru_cache(None)
def packet_result(p,save_half=False,critical=False,minimum=1):
    """Round down separately on the success half and the resistance half."""
    foe=monster()
    if p.type in foe["immune"]:return 0.,0
    scale=(2 if save_half else 1)*(2 if p.type in foe["resist"] else 1)
    n=p.n*(2 if critical and p.critical_dice else 1)
    # floor(floor(x/2)/2) = floor(x/4) for one physical packet.
    prob=pmf(n,p.d,minimum)
    return fsum(q*((roll+p.flat)//scale) for roll,q in enumerate(prob)),(n*p.d+p.flat)//scale


def _hit_stats(e,minimum=1):
    m=2 if e.double else 1
    legal=[packet_result(p,critical=False,minimum=minimum) for p in e.packets]
    crit=[packet_result(p,critical=True,minimum=minimum) for p in e.packets]
    return m*sum(x[0] for x in legal),m*sum(x[0] for x in crit),m*sum(x[1] for x in crit)


def attack_sequence(events,*,boon=False,guided=False,minimum=1):
    """Allocate a genuine 1/turn Prowess conversion and/or one Guided Strike after a miss."""
    events=tuple(events);ac=monster()["ac"][0]
    points=tuple(_hit_stats(e,minimum) for e in events)
    @lru_cache(None)
    def visit(i,prowess,guide):
        if i==len(events):return 0.
        e=events[i];norm,critical,_=points[i];unchanged=visit(i+1,prowess,guide)
        total=0.
        for d20 in range(1,21):
            weight=(2*d20-1)/400 if e.edge and not e.disadvantage else (41-2*d20)/400 if e.disadvantage and not e.edge else .05
            if d20>=e.crit:value=critical+unchanged
            elif d20!=1 and d20+e.bonus>=ac:value=norm+unchanged
            else:
                choices=[unchanged]
                if prowess:choices.append(norm+visit(i+1,False,guide))
                if guide and d20!=1 and d20+e.bonus+10>=ac:choices.append(norm+visit(i+1,prowess,False))
                value=max(choices)
            total+=weight*value
        return total
    return visit(0,boon,guided),sum(x[2] for x in points)


@lru_cache(None)
def reroll_gain(n,die,limit):
    """Optimal expected Empowered Spell gain, rerolling at most limit low dice once."""
    def selected(at_most):
        p=at_most/die
        return fsum(min(i,limit)*comb(n,i)*p**i*(1-p)**(n-i) for i in range(n+1))
    return fsum(((die+1)/2-face)*(selected(face)-selected(face-1)) for face in range(1,(die+1)//2+1))


def _book(name):
    obj=spell_data()[name][0]
    return f"{name}（{obj['source']} {obj.get('page','')}）"


THIRD={"Arcane Trickster":"Wizard","Eldritch Knight":"Wizard","Warrior of the Mystic Arts":"Sorcerer"}


def _limit(cls,spec):
    if cls=="ValorTurret":return 8
    if cls=="EldritchKnight" or getattr(spec,"name","") in THIRD:return 4
    if cls in ("Artificer","Paladin","Ranger"):return 5
    if cls in ("Bard","Cleric","Druid","Sorcerer","Warlock","Wizard"):return 9
    return 0


def _spell_access(cls,spec,name):
    obj,owners=spell_data()[name]
    if obj["level"]>_limit(cls,spec):return ""
    sub=getattr(spec,"name","")
    if cls=="ValorTurret":
        return "固定战士2／魔契师2／勇气诗人16的已选法术" if knows(cls,20,name) else ""
    # Hero classes use their real lists and the hero subclass's actual grants.
    file_class=getattr(spec,"file_class","")
    hero=None
    if file_class in ("deathknight","demonhunter"):
        from .resource_matrix.subclasses.resources import hero_spells
        hero="Death Knight" if file_class=="deathknight" else "Demon Hunter"
        if name in hero_spells(hero):return hero+" 的正式法表"
    elif cls in owners:return cls+" 职业法表"
    if cls=="EldritchKnight" and "Wizard" in owners:return "奥法骑士法表，最高四环"
    if sub in THIRD and THIRD[sub] in owners:return sub+" 的施法法表，最高四环"
    if cls=="Bard" and owners & {"Cleric","Druid","Wizard"} and obj["level"]:
        return "魔法奥秘实际准备 "+name
    if sub=="Divine Soul" and "Cleric" in owners:return "神圣之魂实际从牧师法表学习"
    if sub=="Arcana Domain" and obj["level"] in (6,7,8,9) and "Wizard" in owners:
        return f"奥秘领域将唯一的{obj['level']}环法师选法用于 {name}"
    if spec is not None:
        # Scope each additional-list branch. A new spell is not available merely
        # because a different subclass of the same base class learns it.
        for block in getattr(spec,"record",{}).get("additionalSpells",[]):
            for kind in ("prepared","known","expanded","innate"):
                def strings(value):
                    if isinstance(value,str):yield value.split("|")[0].split("#")[0].lower()
                    elif isinstance(value,list):
                        for x in value:yield from strings(x)
                    elif isinstance(value,dict):
                        for x in value.values():yield from strings(x)
                if name.lower() in strings(block.get(kind,{})):
                    return f"{sub}（{spec.source}）的{block.get('name','子职')}法表选项"
    return ""


# Only the initial damage of an action spell is admitted. The local spell
# record supplies range, book, base spell level, legal access and upcasting.
# (English name, delivery distance, type, base dice count, sides, dice/slot, flat)
SAVE_HALF=(
    ("Inflict Wounds",5,"necrotic",2,10,1,0),("Blight",30,"necrotic",8,8,1,0),
    ("Finger of Death",60,"necrotic",7,8,0,30),("Harm",60,"necrotic",14,6,0,0),
    ("Fractured Awareness",120,"psychic",12,10,0,0),("Wail of the Banshee",60,"psychic",12,10,0,0),
    ("Psychic Scream",90,"psychic",14,6,0,0),("Sunburst",150,"radiant",12,6,0,0),
    ("Chain Lightning",150,"lightning",10,8,0,0),("Lightning Bolt",100,"lightning",8,6,1,0),
    ("Cone of Cold",60,"cold",8,8,1,0),("Shatter",60,"thunder",3,8,1,0),
    ("Conjure Barrage",60,"force",5,8,1,0),("Conjure Volley",150,"force",8,8,0,0),
    ("Laeral's Silver Lance",120,"force",3,10,1,0),("Wardaway",60,"force",2,4,2,0),
    ("Mind Spike",120,"psychic",3,8,1,0),("Synaptic Static",120,"psychic",8,6,0,0),
    ("Thunderwave",15,"thunder",2,8,1,0),("Arms of Hadar",10,"necrotic",2,6,1,0),
    ("Call Lightning",120,"lightning",3,10,1,0),("Moonbeam",120,"radiant",2,10,1,0),
    ("Starfall",120,"radiant",7,8,0,0),("Negative Energy Flood",60,"necrotic",3,10,1,25),
    ("Abi-Dalzim's Horrid Wilting",150,"necrotic",12,8,0,0),
    ("Erupting Earth",120,"bludgeoning",3,12,1,0),
)
MELEE=(
    ("Vampiric Touch",5,3,6,1,False,"necrotic"),
    ("Spiritual Weapon",60,1,8,1,True,"force"),
    ("Conjure Fey",60,3,12,1,True,"psychic"),
    ("Mordenkainen's Sword",90,4,12,0,True,"force"),
    ("Bigby's Hand",120,5,8,2,False,"force"),
    ("Steel Wind Strike",30,6,10,0,False,"force"),
    ("Grasping Vine",60,4,8,0,False,"bludgeoning"),
)
REFLECTED=("Magic Missile","Spellfire Flare","Scorching Ray","Eldritch Blast",
           "Holy Star of Mystra","Guiding Bolt","Flurry","Shattering Star")
ZH={
    "Eldritch Blast":"魔能爆","True Strike":"克敌先击","Inflict Wounds":"致伤术","Guiding Bolt":"光导箭",
    "Thunderwave":"雷鸣波","Arms of Hadar":"哈达之臂","Magic Missile":"魔法飞弹","Conjure Celestial":"咒唤圣光",
    "Finger of Death":"死亡一指","Mordenkainen's Sword":"魔邓肯之剑","Vampiric Touch":"汲血之触","Lightning Bolt":"闪电束",
    "Call Lightning":"召雷术","Conjure Barrage":"箭如雨下","Power Word Kill":"律令死亡","Meteor Swarm":"流星爆",
    "Scorching Ray":"灼热射线","Cloud of Daggers":"匕首之云","Moonbeam":"月华之光","Shatter":"粉碎音波",
    "Spiritual Weapon":"灵体武器","Mind Spike":"心灵尖刺","Cone of Cold":"寒冰锥","Bigby's Hand":"毕格比之手",
    "Steel Wind Strike":"钢风斩","Destructive Wave":"湮灭波","Conjure Volley":"万箭齐发","Synaptic Static":"突触静止",
    "Hallow":"圣居","Sunburst":"阳炎爆","Chain Lightning":"连锁闪电","Conjure Fey":"咒唤妖精","Harm":"重伤术",
    "Conjure Woodland Beings":"咒唤林地卫士","Grasping Vine":"擒抱藤","Blight":"枯萎术","Fractured Awareness":"破碎神识",
    "Power Word Pain":"律令痛苦","Wail of the Banshee":"女妖之嚎","Negative Energy Flood":"负能量洪流",
    "Blade of Disaster":"灾厄之刃","Wardaway":"制敌术","Spellfire Flare":"咒火闪焰","Holy Star of Mystra":"密斯特拉圣星",
    "Laeral's Silver Lance":"莱拉的银辉长枪","Erupting Earth":"土石喷发","Psychic Scream":"心灵尖啸",
    "Abi-Dalzim's Horrid Wilting":"亚比达奇凋死术","Primal Savagery":"原初蛮击","Befuddlement":"摧心术",
}


def _cn(label):
    first=label.split("＋",1)[0].split("／",1)[0]
    return ZH.get(first,first)+label[len(first):]


def source_rank(cls,spec,name):
    """One eligible cast; an Arcanum is a specific spell at its printed level."""
    access=_spell_access(cls,spec,name)
    if not access:return 0,""
    base=spell_data()[name][0]["level"]
    if cls=="Warlock":
        if base>=6:return base,access+f"；唯一{base}环玄奥秘法选此术，免位施放"
        return (5 if base else 0),access+"；常规契约位最高五环"
    # Never spend a larger spell slot just to print the identical damage deal.
    maximum=_limit(cls,spec)
    return (maximum if base and spell_data()[name][0].get("entriesHigherLevel") else base),access


def _raw_and_max(packets,success=False):
    vals=[packet_result(p,save_half=success) for p in packets]
    return fsum(v[0] for v in vals),sum(v[1] for v in vals)


def _row(name,source,reach,slot,value,maximum,note):
    hp=monster()["hp"]["average"]
    if maximum>=hp:
        raise ValueError((name,"requires explicit overkill probability; cannot substitute uncapped mean"))
    return SpellCandidate(name,source,reach,"冷启动·本人回合",slot,value,value,0.,note,maximum)


@lru_cache(None)
def _penance(prowess,disadvantage):
    """Exact ten-bolt HP distribution, including one missed roll optionally made a hit."""
    hp=monster()["hp"]["average"]
    hit=.35**2 if disadvantage else .35
    crit=.05**2 if disadvantage else .05
    normal=[(2*(v+5),q) for v,q in enumerate(pmf(2,10)) if q]
    critical=[(2*(v+5),q) for v,q in enumerate(pmf(4,10)) if q]
    states={(0,bool(prowess)):1.}
    for _ in range(10):
        after={}
        for (total,available),p in states.items():
            for damage,q in normal:
                key=(total+damage,available)
                after[key]=after.get(key,0.)+p*(hit-crit)*q
                if available:
                    key=(total+damage,False)
                    after[key]=after.get(key,0.)+p*(1-hit)*q
            for damage,q in critical:
                key=(total+damage,available)
                after[key]=after.get(key,0.)+p*crit*q
            if not available:
                key=(total,False);after[key]=after.get(key,0.)+p*(1-hit)
        states=after
    if abs(fsum(states.values())-1)>1e-10:raise ValueError("unnormalized Holy Bolt distribution")
    return (fsum(h*p for (h,_),p in states.items()),fsum(min(h,hp)*p for (h,_),p in states.items()),
            fsum(p for (h,_),p in states.items() if h>=hp),max(h for h,_ in states))


def _casting_mod(cls,spec):
    if cls in ("Paladin","Ranger") or getattr(spec,"name","")=="Warrior of the Mystic Arts":return 3
    return 5


def _weapon_fallback(cls,spec,near):
    """One ordinary, actually possessed weapon or a legal close-range True Strike.
    No remote spell attack or ammunition enchantment is silently granted.
    """
    mod=_casting_mod(cls,spec)
    if near and _spell_access(cls,spec,"True Strike"):
        return Hit((Packet(1,6,"radiant",mod),Packet(3,6,"radiant")),6+mod),"克敌先击·近战光耀"
    if near and _spell_access(cls,spec,"Shocking Grasp"):
        return Hit((Packet(4,8,"lightning"),),6+mod),"电爪"
    if near and _spell_access(cls,spec,"Primal Savagery"):
        return Hit((Packet(4,10,"acid"),),6+mod),"原初蛮击"
    return (Hit((Packet(1,6 if near else 8,"piercing",2),),8),"普通短矛" if near else "普通轻弩")


def spell_candidates(cls,spec=None,lane="ranged_burst"):
    """Return conditional legal solo-turn witnesses for one starting position.

    Passing a local catalog Spec enables its own real choices. No returned
    records means no measured spell opener; it never certifies zero total DPR.
    """
    if lane not in ("close_burst","ranged_burst"):raise ValueError(lane)
    if cls not in CLASSES and cls not in ("ValorTurret","EldritchKnight"):raise ValueError(cls)
    if _limit(cls,spec)==0:return []
    near=lane=="close_burst";distance=5 if near else 60
    mod=_casting_mod(cls,spec);bonus=6+mod;sub=getattr(spec,"name","")
    boon_eligible=cls!="ValorTurret"
    answer=[]
    def add(spell,reach,slot,val,hi,reason,label=None,source=None):
        if reach>=distance:answer.append(_row(_cn(label or spell),source or _book(spell),reach,slot,val,hi,reason))
    def melee(spell,rank,events,reach,access,body=None):
        if reach<distance:return
        for p in ((False,True) if boon_eligible else (False,)):
            e=list(events)+([body[0]] if body else [])
            v,hi=attack_sequence(e,boon=p)
            extra="＋"+body[1] if body else ""
            label=spell+extra+("／英勇战斗之恩惠" if p else "")
            add(spell,min(reach,5) if near and body else reach,rank,v,hi,access+"；施法者自己的近战法术攻击不受甲壳反射。"+
                ("英勇战斗之恩惠仅把这个回合的一次失手改成普通命中。" if p else ""),label)
    for spell,reach,kind,n,sides,growth,flat in SAVE_HALF:
        rank,access=source_rank(cls,spec,spell)
        if not access or reach<distance:continue
        printed=spell_data()[spell][0]["level"]
        if not growth and not (cls=="Warlock" and printed<=5):rank=printed
        P=Packet(n+growth*(rank-printed),sides,kind,flat)
        val,hi=_raw_and_max([P],True)
        add(spell,reach,rank,val,hi,access+"；目标以魔法抗性与可用传奇抗性通过豁免，取首次半伤。")
    for spell,reach,n,sides,growth,flat,kind in MELEE:
        rank,access=source_rank(cls,spec,spell)
        if not access:continue
        obj=spell_data()[spell][0]
        if not growth and not (cls=="Warlock" and obj["level"]<=5):rank=obj["level"]
        h=Hit((Packet(n+growth*(rank-obj["level"]),sides,kind,mod if flat else 0),),bonus)
        melee(spell,rank,[h],reach,access,
              _weapon_fallback(cls,spec,near) if obj["time"][0]["unit"]=="bonus" else None)
    for spell in REFLECTED:
        rank,access=source_rank(cls,spec,spell)
        if access:
            reach=120 if spell in ("Magic Missile","Eldritch Blast","Holy Star of Mystra","Guiding Bolt","Flurry","Scorching Ray") else 90 if spell=="Shattering Star" else 60
            add(spell,reach,rank,0.,0,access+"；反射甲壳六面都不伤泰拉斯奎，自伤不计输出。")
    for spell,reach,ps in (
        ("Destructive Wave",30,(Packet(5,6,"thunder"),Packet(5,6,"radiant"))),
        ("Meteor Swarm",5280,(Packet(20,6,"fire"),Packet(20,6,"bludgeoning")))):
        rank,access=source_rank(cls,spec,spell)
        if access:
            val,hi=_raw_and_max(ps,True)
            add(spell,reach,rank,val,hi,access+"；各伤害类型分别处理成功半伤及本体抗性。流星爆只取一个重叠区域，将施法者放在爆区之外。")
            if spell=="Meteor Swarm" and cls=="Sorcerer":
                val,hi=_raw_and_max([Packet(20,6,"cold"),ps[1]],True)
                add(spell,reach,rank,val,hi,"转化超魔花1术法点，仅把火伤转寒冷，钝击仍受抗性。","流星爆／转化超魔")
    rank,access=source_rank(cls,spec,"Cloud of Daggers")
    if access:
        v,hi=packet_result(Packet(2*rank,4,"slashing"))
        add("Cloud of Daggers",60,rank,v,hi,access+"；区域出现时一次自动挥砍，逐包取整受抗性。")
    rank,access=source_rank(cls,spec,"Power Word Pain")
    if access:
        v,hi=packet_result(Packet(6,8,"force"))
        add("Power Word Pain",60,rank,v,hi,access+"；满血超过100，只有6d8力场，不触发低血量魅惑。")
    _major_turns(answer,cls,spec,near,bonus)
    _epic_and_feat_turns(answer,cls,spec,near,bonus)
    _one_target_adept(answer,cls,spec)
    return sorted(answer,key=lambda x:(-x.effective,x.name))


def _one_target_adept(out,cls,spec):
    if cls=="ValorTurret":return
    rank=min(5,_limit(cls,spec)) if cls=="Warlock" else _limit(cls,spec)
    if rank<4:return
    side=10 if cls in ("Fighter","EldritchKnight","Ranger","Paladin") else 6 if cls in ("Wizard","Sorcerer") else 8
    acid=pmf(10+2*(rank-4),4);hp_dice=pmf(2,side)
    v=fsum(p*q*((a+b)//2) for a,p in enumerate(acid) for b,q in enumerate(hp_dice))
    hi=((len(acid)-1)+(len(hp_dice)-1))//2
    out.append(_row("塑能专家／强酸球",_book("Vitriolic Sphere")+"；AU 30",150,rank,v,hi,
           "一个通用专长位，获得相应法表，初次施放塑能法术时付两枚未用生命骰。在同一次强酸伤害掷骰上成功半伤后取整；成功豁免没有延迟酸伤。"))


def _major_turns(out,cls,spec,near,bonus):
    """Explicit combinations: one action, one bonus action, one real slot cast."""
    R=spell_data()
    sub=getattr(spec,"name","");mod=_casting_mod(cls,spec)
    body,body_name=_weapon_fallback(cls,spec,near)
    allow_boon=cls!="ValorTurret"
    def put(title,books,slot,reach,v,maximum,note):
        if reach>=(5 if near else 60):
            out.append(_row(_cn(title),books,reach,slot,v,maximum,note))
    pw,access=source_rank(cls,spec,"Power Word Kill")
    if access:
        power,cap=packet_result(Packet(12,12,"psychic"))
        put("律令死亡",_book("Power Word Kill"),9,60,power,cap,
            access+"；初始697 HP，高于100，立即受12d12心灵。没有攻击或豁免。")
        if allow_boon and cls!="Warlock":
            v,hi=packet_result(Packet(12,12,"psychic"),minimum=3)
            put("律令死亡／咒能爆发之恩惠",_book("Power Word Kill")+"；AU 33",9,60,v,hi,
                access+"；19级选咒能爆发之恩惠，每次先攻仅一次，实际用九环位，所有1、2按3。")
        if cls=="Sorcerer":
            gain=reroll_gain(12,12,mod)
            for prowess in (False,True):
                hit,mx=attack_sequence((body,),boon=prowess)
                effects=[("","",0.,0)]
                if near and sub=="Wild Magic Sorcery":
                    effects.append(("＋定向狂涌", "；18级每日一次，施法完毕选择89–92，30尺内追加4d10闪电",22.,40))
                if near and sub=="Spellfire Sorcery":
                    effects.append(("＋咒火迸发","；花术法点时30尺内追加1d8火焰或光耀，选光耀",4.5,8))
                for suffix,details,extra,more in effects:
                    put("迅捷强效律令死亡＋"+body_name+suffix+("／英勇战斗之恩惠" if prowess else ""),
                        _book("Power Word Kill")+"；XPHB 超魔"+("；"+spec.source if suffix else ""),
                        9,5 if near else 60,power+gain+hit+extra,cap+mx+more,
                        "选迅捷与强效超魔，共花3术法点。先附赠律令死亡，至多重掷5枚低骰；动作仅戏法或普通武器。"
                        +"强效可与其他超魔兼用，迅捷妨碍同轮再施任何1环以上法术。"+details)
        if cls=="Warlock" and sub=="The Hexblade" and near:
            put("咒剑诅咒＋律令死亡",_book("Power Word Kill")+"；XGE 咒剑",9,30,power+6,cap+6,
                "附赠咒剑诅咒需要30尺内，自己的唯一九环玄奥秘法选律令死亡。熟练加值只加一次伤害掷骰。")
        if cls=="Warlock" and sub=="The Fathomless":
            tentacle=Hit((Packet(2,8,"cold"),),bonus)
            for prowess in (False,True):
                v,hi=attack_sequence((tentacle,),boon=prowess)
                put("律令死亡＋深海触须"+("／英勇战斗之恩惠" if prowess else ""),_book("Power Word Kill")+"；TCE 深海意志",
                    9,60,power+v,cap+hi,"一次九环玄奥秘法，附赠召出60尺内的触须，立即作一次近战法术攻击。")
        if cls=="Warlock" and _spell_access(cls,spec,"Spiritual Weapon"):
            h=Hit((Packet(4,8,"force",mod),),bonus)
            for prowess in (False,True):
                v,hi=attack_sequence((h,),boon=prowess)
                put("律令死亡＋五环灵体武器"+("／英勇战斗之恩惠" if prowess else ""),
                    _book("Power Word Kill")+"；"+_book("Spiritual Weapon"),9,60,power+v,cap+hi,
                    "所选九环玄奥秘法无位施放，另用一枚五环契约位附赠施法；须有提供灵体武器的实际领域法表。")
    blade,who=source_rank(cls,spec,"Blade of Disaster")
    if who:
        e=Hit((Packet(10,6,"force"),),bonus,crit=18)
        for pro in (False,True):
            v,hi=attack_sequence((e,e,body),boon=pro)
            put("灾厄之刃两击＋"+body_name+("／英勇战斗之恩惠" if pro else ""),
                _book("Blade of Disaster"),blade,5 if near else 60,v,hi,who+"；附赠施法立即两次近战法术攻击，18–20重击，主动作另计。")
            if cls=="Warlock":
                # Different arcanum ranks, each selected once. Two ninth-level
                # alternatives can never be cast by this same warlock.
                a,b=attack_sequence((e,e),boon=pro)
                amt,mx=packet_result(Packet(12,10,"psychic"),True)
                put("灾厄之刃＋破碎神识"+("／英勇战斗之恩惠" if pro else ""),
                    _book("Blade of Disaster")+"；"+_book("Fractured Awareness"),9,60,a+amt,b+mx,
                    "九环与七环玄奥秘法分别专选这两道，两次均不花契约位。九环已经选择灾厄之刃。")
    for name,reach,base_n,side,grow,kind in (("Moonfire",60,2,8,1,"radiant"),
                                             ("Void Eruption",120,5,6,0,"necrotic")):
        rank,who=source_rank(cls,spec,name)
        if not who:continue
        packet=Packet(base_n+grow*(rank-R[name][0]["level"]),side,kind)
        v,hi=packet_result(packet,True)
        for pro in ((False,True) if allow_boon else (False,)):
            a,mx=attack_sequence((body,),boon=pro)
            put(name+"＋"+body_name+("／英勇战斗之恩惠" if pro else ""),_book(name),rank,5 if near else min(80,reach),
                v+a,hi+mx,who+"；附赠造成首次半伤，主动作仍可用。只计本人这一回合。")
    if _spell_access(cls,spec,"Befuddlement"):
        v,hi=packet_result(Packet(10,12,"psychic"),True)
        put("摧心术",_book("Befuddlement"),8,150,v,hi,"八环印刷法术。智力豁免成功仍受一半心灵，不叠持续控制。")
    if _spell_access(cls,spec,"Lightning Ring"):
        v,hi=packet_result(Packet(6,6,"lightning"),True)
        put("闪电环／当轮发射直线",_book("Lightning Ring"),8,60,v,hi,
            "八环附赠施放，当轮魔法动作发射60尺直线。固定站位不假定刚形成的发散区移动进入目标空间，不预支敌方回合末的伤害。")
    rank,who=source_rank(cls,spec,"Conjure Celestial")
    if who:
        v,hi=packet_result(Packet(6+rank-7,12,"radiant"),True)
        put("咒唤圣光",_book("Conjure Celestial"),rank,90,v,hi,who+"；光柱初现一次敏捷豁免，成功半伤。")
    if cls=="Cleric":
        # Divine Intervention casts Hallow as the action without spending a
        # spell slot. The area includes the one Monstrosity, and does not veto
        # the cleric. Spiritual Weapon is an actual melee spell attack at range.
        tag=_book("Hallow")+"；"+_book("Spiritual Weapon")
        for pro in (False,True):
            attack_roll=Hit((Packet(8,8,"force",mod),),bonus,double=True)
            v,hi=attack_sequence((attack_roll,),boon=pro,guided=sub=="War Domain")
            put("神圣干预圣居＋九环灵体武器"+("／英勇战斗之恩惠" if pro else ""),tag,9,60,v,hi,
                "动作干预，圣居选怪兽的力场易伤。附赠另付真实九环位并专注，战争领域的可用导引限一次；场地无原圣居。")
            if sub=="Death Domain":
                # The Channel Divinity is a fixed necrotic rider, and no die
                # from it doubles on a critical. Hallow applies only to it.
                weapon=Hit((Packet(8,8,"force",mod),Packet(0,1,"necrotic",90)),bonus)
                v,hi=attack_sequence((weapon,),boon=pro)
                put("神圣干预死灵易伤＋灵体武器／死亡之触"+("／英勇战斗之恩惠" if pro else ""),
                    tag+"；DMG Death Domain",9,60,v,hi,"选择死灵易伤，近战法术攻击命中后另用引导追加固定45死灵→90；力场武器骰照常。")
            # The feat's extra HP dice are rolled and added as a number to a
            # single roll. They are not separately doubled by a critical.
            fuel=Packet(2,8,"force",critical_dice=False)
            for death in ((False,True) if sub=="Death Domain" else (False,)):
                packs=(Packet(8,8,"force",mod),fuel)+((Packet(0,1,"necrotic",90),) if death else ())
                v,hi=attack_sequence((Hit(packs,bonus,double=not death),),boon=pro,guided=sub=="War Domain")
                label=("干预死灵易伤／死亡之触" if death else "干预力场易伤")+"＋九环灵体武器／塑能专家"
                put(label+("／英勇战斗之恩惠" if pro else ""),tag+"；AU 30"+("；DMG 死亡领域" if death else ""),
                    9,60,v,hi,"本构筑在普通专长位购买塑能专家，保留感知20。初次施放塑能系灵体武器时付2d8生命骰。"
                    +"死灵易伤只翻死亡之触；力场易伤才翻武器骰与塑能助燃。")
            if sub=="Discipline Domain":
                for gunner in ((False,True) if near else (False,)):
                    raw,eff,kill,mx=_penance(pro,near and not gunner)
                    out.append(SpellCandidate("神圣干预光耀易伤＋圣光箭十发"+("／枪手" if gunner else "")+("／英勇战斗之恩惠" if pro else ""),
                          _book("Hallow")+"；WoW Discipline Domain, Ultimate Penitence"+("；TCE Gunner" if gunner else ""),60,
                          "冷启动·本人回合",9,raw,eff,kill,
                          "附赠用引导发动职业特性，另付九环位使圣光箭1+9发，逐击对同一目标。它们是远程法术攻击，来源为职业特性而非一道法术。"
                          +"5尺受贴身远程劣势；若选择TCE Gunner，其消除5尺内远程攻击劣势的文字不限武器。不用传送移动测点。",mx))


def _epic_and_feat_turns(out,cls,spec,near,bonus):
    if cls=="ValorTurret":return  # Bard 16 / Fighter 2 / Warlock 2 lacks a class-19 boon.
    mod=_casting_mod(cls,spec)
    sub=getattr(spec,"name","")
    body,body_name=_weapon_fallback(cls,spec,near)
    body0,cap0=attack_sequence((body,))
    body1,cap1=attack_sequence((body,),boon=True)
    def add(label,source,slot,v,hi,note,reach=60):
        out.append(_row(label,source,reach,slot,v,hi,note))
    pw,pwa=source_rank(cls,spec,"Power Word Kill")
    if pwa and cls!="Sorcerer":
        # General feat and level-19 boon occupy two different picks. This
        # investment supplies 2 SP per day, enough for Quickened OR Empowered.
        add("律令死亡／超魔专家迅捷＋"+body_name+"／英勇战斗之恩惠",_book("Power Word Kill")+"；TCE Metamagic Adept／XPHB 迅捷",9,
            78+body1,144+cap1,pwa+"；普通专长给2术法点，全部用于迅捷。不能同时支付强效；英勇战斗之恩惠给这次独立武器攻击。",5 if near else 60)
        if sub=="Evoker":
            # PWK has already damaged this 697-HP creature, so Toll the Dead
            # now uses d12. A successful save still takes half via Potent Cantrip.
            toll,tmax=packet_result(Packet(4,12,"necrotic"),True)
            add("迅捷律令死亡＋强力戏法丧钟",_book("Power Word Kill")+"；"+_book("Toll the Dead")+"；TCE Metamagic Adept",
                9,78+toll,144+tmax,pwa+"；先于动作花2点作迅捷施法。目标已失HP，丧钟升为4d12；塑能法师强力戏法使成功豁免仍受半伤。")
    if cls=="Warlock" and pwa:
        # This feat uses Charisma for its reroll cap; the pact caster has 20 CHA.
        gain=reroll_gain(12,12,5)
        choices=[("",(),0,0,"")]
        if sub=="The Fathomless":choices.append(("＋深海触须",(Hit((Packet(2,8,"cold"),),bonus),),0,0,"；附赠触须"))
        if sub=="The Hexblade" and near:choices.append(("＋咒剑诅咒",(),6,6,"；附赠诅咒"))
        if _spell_access(cls,spec,"Spiritual Weapon"):
            choices.append(("＋五环灵体武器",(Hit((Packet(4,8,"force",mod),),bonus),),0,0,
                            "；战争领域契灵法表，附赠另花一个真实五环契约位"))
        for name,hits,flat,mx,why in choices:
            v,hi=attack_sequence(hits,boon=True)
            add("律令死亡／超魔专家强效"+name+("／英勇战斗之恩惠" if hits else ""),
                _book("Power Word Kill")+"；TCE Metamagic Adept",9,78+gain+flat+v,144+mx+hi,
                "为免位的九环玄奥秘法使用1术法点强效，至多重掷5枚低骰。"+why)

    # Mandatory first-level Divination *on this class's list*. A third caster
    # draws its entire list from Wizard/Sorcerer. A multiclass holdout cannot
    # silently add an ASI. The off-list seventh-level spell is named explicitly.
    if not _spell_access(cls,spec,"Detect Magic"):return
    signed,hi=packet_result(Packet(12,10,"psychic"),True)
    label="学派宗师之恩惠／破碎神识"
    book=_book("Fractured Awareness")+"；AU 33"
    note="19级选预言学派，常规法术明确选本职业法表一环侦测魔法，招牌奥秘选七环破碎神识，每长休一次免位施法。"
    add(label,book,7,signed,hi,note,120)
    for name in ("Spiritual Weapon","Blade of Disaster","Moonfire","Void Eruption"):
        rank,access=source_rank(cls,spec,name)
        if not access:continue
        if name=="Spiritual Weapon":
            a,mx=attack_sequence((Hit((Packet(rank-1,8,"force",mod),),bonus),),guided=sub=="War Domain")
        elif name=="Blade of Disaster":
            h=Hit((Packet(10,6,"force"),),bonus,crit=18)
            a,mx=attack_sequence((h,h))
        elif name=="Moonfire":a,mx=packet_result(Packet(rank+1,8,"radiant"),True)
        else:a,mx=packet_result(Packet(5,6,"necrotic"),True)
        add(label+"＋"+ZH.get(name,name),book+"；"+_book(name),rank,signed+a,hi+mx,note+
            " 原动作施放免位招牌奥秘，附赠另施本已取得、施法时间原本就是附赠的法术；不使用迅捷，不带另一19级恩惠。"+access)
    if cls=="Sorcerer" and sub=="Wild Magic Sorcery" and pw:
        add("强效律令死亡＋定向狂涌额外动作／免位破碎神识",
            _book("Power Word Kill")+"；"+book+"；XPHB Wild Magic Sorcery",9,
            78+reroll_gain(12,12,5)+signed,144+hi,
            note+" 先以正常魔法动作、一个九环位和1术法点强效施律令死亡，18级定向狂涌指定53–56。额外动作施另一道免位的招牌法术。"
            +"这条路线不使用迅捷；两个法术总共只为施法花一个法术位。")
