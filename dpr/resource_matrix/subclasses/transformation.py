"""Spell and Wild Shape portfolios, with actual setup windows and retained actions."""
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache

from ..model import Access, Route, attack, budget, cantrip, dice, knows, primary, proficiency, read, save, slots, targets
from .adoption import mod_for, slot_owner
from .crossbook import available
from .full_helpers import fallback
from .resources import has_source
from .transformation_forms import ZH, cr, monsters, moves


def access_to(cls,level,spec,name):
    if name=="Metamorphosis":
        return bool(spec and spec.file_class=="demonhunter" and level>=9)
    if cls=="ValorTurret":return knows(cls,level,name)
    if cls=="Warlock" and ((name=="Polymorph" and level>=7) or (name=="Alter Self" and level>=5)):
        return True  # individually priced Sculptor of Flesh / Master of Myriad Forms
    if spec and spec.name=="Arcana Domain" and level>=17 and name in (
            "Shapechange","True Polymorph","Draconic Transformation"):
        return True  # one actual Wizard choice for each of spell levels 6–9
    return available(cls,level,spec,name)


def ninth_arcanum(cls,level,name):
    return cls=="Warlock" and level>=17 and name=="True Polymorph"


def paid(cls,level,spec,name,minimum,repeat):
    if ninth_arcanum(cls,level,name):return not repeat
    if name=="Polymorph" and cls=="Warlock" and not available(cls,level,spec,name):
        return level>=7 and not repeat  # legacy invocation, 1/day and a Pact slot
    pool=budget(slot_owner(cls,spec),level,repeat)
    if pool and pool[0]>=minimum:return True
    # Psychic/Transmutation subclass grants one genuine free casting in addition
    # to the other encounter's real slot, not a second fictitious highest slot.
    return bool(name=="Polymorph" and spec and spec.name=="Transmuter" and level>=10)


def form_deployment_weight(cls,level,spec=None,variant="base"):
    if level<17 or not access_to(cls,level,spec,"True Polymorph") or not paid(cls,level,spec,"True Polymorph",9,False):
        return 0.
    # Explicit prospective build-use priors: a real one-hour channel before
    # adventuring, a dispellable identity, and accepting loss of own spellcasting
    # until released. The Warlock must also select its sole ninth-level Arcanum.
    if spec and spec.name=="Arcana Domain":weight=.025
    elif cls=="Warlock":weight=.04
    elif cls=="Bard":weight=.045
    else:weight=.06
    return weight*{"scarce":.40,"rich":1.80}.get(variant,1.)


def keep(move,name,level):
    m=monsters()[move.monster]
    kind=m["type"] if isinstance(m["type"],str) else m["type"]["type"]
    rating=cr(m)
    if name=="Animal Shapes":
        return kind=="beast" and rating<=4 and all(s in ("T","S","M","L") for s in m["size"])
    if name in ("Polymorph","Mass Polymorph (XGE)"):
        limit=Fraction(level,2) if name.startswith("Mass") else level
        return kind=="beast" and rating<=limit
    if name=="Shapechange" and kind in ("construct","undead"):return False
    return rating<=level


@lru_cache(None)
def fits_size(level,lane,largest):
    from .team_frequency import cr_records
    group=cr_records(str(targets()[level,lane]["cr"]))
    sizes=("T","S","M","L","H","G")
    allowed=set(sizes[:sizes.index(largest)+1])
    return sum(all(s in allowed for s in m["size"]) for m in group)/len(group) if group else 0.


def delivery(move,row,level,lane):
    if move.monster=="Giant Constrictor Snake":
        eligible=fits_size(level,lane,"L")
        return [dict(e,triggerChance=eligible) if e["kind"]=="save" else e for e in row]
    if move.monster in ("Tyrannosaurus Rex","Giant Crocodile","Brown Bear") and len(row)==2:
        # Size stays correlated across rounds. Credit the automatic opening
        # prone when the complete CR cohort meets the printed ceiling.
        maximum="H" if move.monster=="Tyrannosaurus Rex" else "L"
        if fits_size(level,lane,maximum)==1:
            return [dict(row[0],topple=True),dict(row[1],proneAdv=True)]
    return row


def format_shape(move,turn_count,prepared,level,lane):
    first=0 if prepared else 1
    return [delivery(move,move.turn(i>first),level,lane) if i>=first else list(move.passive)
            for i in range(turn_count)]


def self_form(cls,level,lane,spec,name,minimum,zh,*,extra_spells=()):
    additional=name in extra_spells
    natural=additional or access_to(cls,level,spec,"Mass Polymorph" if name.startswith("Mass") else name)
    wish=(not natural and name in ("Polymorph","Animal Shapes") and level>=17 and
          (access_to(cls,level,spec,"Wish") or spec and spec.name in ("Arcana Domain","The Genie","Genie Patron")))
    if not natural and not wish:
        # XGE was published for all three classes, although the redefined WoW
        # spell no longer has a Bard/Sorcerer list entry.
        if not (name.startswith("Mass") and cls in ("Bard","Sorcerer","Wizard")):return []
    def payable(repeat):
        if additional:
            pool=budget(slot_owner(cls,spec),level,repeat)
            return bool(pool and pool[0]>=minimum)
        return paid(cls,level,spec,name,minimum,repeat)
    if not wish and not payable(False):return []
    sustained=lane.endswith("sustained")
    n=3 if sustained else 1
    out=[]
    for spend in (0,1):
        # Animal Shapes lasts 24h, without concentration. The same cast may
        # commonly span two combats; a one-hour concentration spell instead
        # needs a known close-together pair when there is only one daily slot.
        pair=(not wish and payable(True)) or name=="Animal Shapes"
        for setup in ("cold","warned","persistent"):
            persistent=setup=="persistent"
            if persistent and name!="True Polymorph":continue
            if persistent and not form_deployment_weight(cls,level,spec):continue
            if not persistent and not pair and not sustained and not spend:continue
            prepared=setup!="cold"
            special=0 if persistent else max(int(prepared),int(sustained and not pair))
            if name.startswith("Mass"):special=2   # specifically using the XGE printing
            for m in moves(lane):
                if not keep(m,name,level):continue
                extraordinary=name=="Shapechange" and m.monster in (
                    "Animal Lord","Pit Fiend","Balor","Goristro","Salamander Inferno Master","Marilith","Planetar")
                invocation=not additional and name=="Polymorph" and cls=="Warlock" and not available(cls,level,spec,name)
                required=Access(spend,build=int(invocation),special=max(special,int(extraordinary)))
                note=f"{zh}，{minimum}环；{ZH[m.monster]} CR {cr(monsters()[m.monster])}。"
                if wish:note+="以当日唯一九环祈愿术复制此八环及以下法术，无法另外支出同一九环。"
                if name=="Shapechange":note+="事前见过此类生物，持1500 GP玉环；保留施法，原专注已被形体变化占用。"
                elif name=="Animal Shapes":note+="同一八环法术可维持24小时、无专注；只计本人一名合格受术者。"
                elif persistent:note+="先集中一小时后存续至解除；本人没有原职业施法或装备，今天的个人回合使用形态动作。"
                elif name.startswith("Mass"):note+="指定采用XGE兼容印本；见过的野兽，CR上限为人物等级一半。"
                else:note+="生物变生物，身体不能施法或受益于原装备。"
                if invocation:note+="PHB兼容祈唤 Sculptor of Flesh，须以真实契约位支付，每长休至多一次。"
                if extraordinary:note+="此项另要求曾实际见过罕见的高阶生物，不作为无需条件的常态。"
                if sustained and not pair and not persistent:note+="仅一枚合格法位，两场须均在同一小时内且形态未丢失。"
                timing={"cold":"冷启","warned":"预警","persistent":"一小时固化"}[setup]
                note+=" 首轮自己的动作和形态的附赠／回合末能力分账。充能按统计块；排除传奇动作与巢穴。"
                occupied=(0. if prepared and not m.action else 1.)
                for length in ((1,3) if lane.endswith("aoe") else (n,)):
                    turns=format_shape(m,length,prepared,level,lane)
                    if not any(turns):continue
                    label=("祈愿术复制／" if wish else "")+f"{zh}·{ZH[m.monster]}／{m.title}（{timing}）"
                    out.append(Route(label,turns,required,m.reach,
                                     note,"本职形态",boon=False,conc=name!="Animal Shapes" and not persistent,
                                     occupied=occupied,deploy="form" if persistent else ""))
                    if (spec and spec.name=="Transmuter" and name=="Polymorph" and level>=19
                            and any(e["kind"]=="attack" for t in turns for e in t)):
                        out.append(out[-1].variant(name=out[-1].name+"／保留角色恩惠",boon=True,
                            access=replace(required,special=max(required.special,int(length==3))),
                            ledger=note+" AU变化师每日一次改良变形才保留角色专长。长期两场须共享同次改良。"))
    return out


def wild(cls,level,lane,spec):
    if cls!="Druid" or level<2:return []
    moon=bool(spec and spec.name=="Circle of the Moon" and level>=3)
    limit=level//3 if moon else 1 if level>=8 else Fraction(1,2) if level>=4 else Fraction(1,4)
    n=3 if lane.endswith("sustained") else 1
    rider=dice(1+int(level>=15),8) if level>=7 else []
    if moon and level>=14:rider+=dice(2,10)
    out=[]
    for m in moves(lane):
        record=monsters()[m.monster]
        if record["type"]!="beast" or cr(record)>limit:continue
        if level<8 and "fly" in record["speed"]:continue
        turns=[delivery(m,m.turn(i>0),level,lane) for i in range(n)]
        if rider:
            turns=[[dict(e,first=e.get("first",[])+rider) if e["kind"]=="attack" else e for e in row] for row in turns]
        out.append(Route("荒野形态·"+ZH[m.monster]+"／"+m.title,turns,Access(),m.reach,
                         f"附赠变形，保留本职；已知野兽须符合CR {limit}。原初打击／月相附伤均每个本人回合限一次。"
                         "无同调攻击附魔。巨鳄先尾后咬，下一回合先解除擒抱。","荒野形态"))
    return out


def draconic(cls,level,lane,spec):
    if not access_to(cls,level,spec,"Draconic Transformation") or not paid(cls,level,spec,"Draconic Transformation",7,False):return []
    # A 60-foot cone does not require the caster to close to 15 ft. A genuine
    # close itinerary combines the breath with a touch-range weapon-cantrip.
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    if area and near:return []
    mod=mod_for(cls,level,spec);atk=proficiency(level)+mod
    count=3 if area else 1
    breath=save(dice(6,8),8+atk,"dex",targets=count,selfForm=True)
    blade=attack(dice(1,8)+dice(cantrip(level)-1,6),mod,atk,weapon="main",cantrip=True,selfForm=True)
    bolt=attack(dice(cantrip(level),10),0,atk,cantrip=True,selfForm=True)
    if not has_source(cls,level,"Fire Bolt",spec):bolt=dict(fallback(level),selfForm=True)
    row=[breath] if area else [breath,blade if near else bolt]
    pair=paid(cls,level,spec,"Draconic Transformation",7,True)
    out=[]
    for spend in (0,1):
        if not pair and not sus and not spend:continue
        special=int(sus and not pair)  # one minute must actually span the two encounters
        out.append(Route("龙类变形·吐息"+("＋无位动作" if not area else ""),[row]*(3 if sus else 1),
                         Access(spend,special=special),5 if near else 60,
                         "本人附赠施七环并立即60尺锥6d8，次轮再花附赠。无人手另施高环法术，集中且有500 GP小雕像。"
                         +("只有一枚相应法位时两战须在一分钟内，列条件见证。" if special else ""),
                         "施法",conc=True,occupied=0 if area else 1))
    return out


def tensers(cls,level,lane,spec):
    if lane.endswith("aoe") or not access_to(cls,level,spec,"Tenser's Transformation") or not paid(cls,level,spec,"Tenser's Transformation",6,False):return []
    near=lane.startswith("close");sus=lane.endswith("sustained");out=[]
    dex=3;hit=proficiency(level)+dex
    w=attack(dice(1,8)+dice(2,12),dex,hit,weapon="main",count=2,edge=True,selfForm=True)
    for prepared in (False,True):
        turns=[[w] if prepared or i else [] for i in range(3 if sus else 1)]
        if not any(turns):continue
        repeat=paid(cls,level,spec,"Tenser's Transformation",6,True)
        out.append(Route("谭森变形术·双击",turns,Access(int(not repeat),special=max(int(prepared),int(sus and not repeat))),
                         5 if near else 150,"动作集中，武器实际敏捷16；武器每击优势并加2d12。最多两击，不与本职额外攻击叠加，不能施法。结束做DC15体质。仍使用实体武器，外援加速的一击与附魔须另外支付。",
                         "本人武器",conc=True))
    return out


def alter_self(cls,level,lane,spec):
    if not lane.startswith("close") or lane.endswith("aoe") or not access_to(cls,level,spec,"Alter Self"):return []
    atwill=cls=="Warlock" and level>=5
    if not atwill and not paid(cls,level,spec,"Alter Self",2,False):return []
    transmuter=bool(spec and spec.name=="Transmuter" and level>=3)
    mod=mod_for(cls,level,spec);count=1
    if cls in ("Ranger","Paladin","EldritchKnight") and level>=5:
        count=2+int(cls=="EldritchKnight" and level>=11)+int(cls=="EldritchKnight" and level>=20)
    e=attack(dice(2 if transmuter else 1,6),mod,mod+proficiency(level),count=count,weapon="unarmed",selfForm=True)
    n=3 if lane.endswith("sustained") else 1;out=[]
    for warned in (0,1):
        rows=[[] if i==0 and not warned else [e] for i in range(n)]
        if not any(rows):continue
        repeat=atwill or transmuter or paid(cls,level,spec,"Alter Self",2,True)
        out.append(Route("变身术·天生武器",rows,Access(int(not repeat),build=int(atwill),special=max(warned,int(n==3 and not repeat))),
                         5,"动作启动、本人专注。自然武器以施法属性徒手命中。AU变化师提高至2d6；魔契师选取百相大师可任意施展。",
                         "自体变化",conc=True))
    return out


def transmuter_cast(cls,level,lane,spec):
    """A modified Polymorph explicitly retains transmutation-only spellcasting."""
    if not spec or spec.name!="Transmuter" or level<11 or lane!="ranged_sustained":return []
    from .transformation_forms import pulse
    pool=list(slots("Wizard",level))
    # One free use if modified for this *same* one-hour span. No separate claim
    # to two uses of the subclass modification; reserve both casts of Disintegrate.
    paid=next((s for s in pool[1::2] if s>=6),None)
    if not paid:return []
    dc=8+mod_for(cls,level,spec)+proficiency(level)
    ray=save(dice(10+3*(paid-6),6),dc,"dex",half=False,flat=40,
             selfForm=True,castSpell="Disintegrate")
    stone=pulse("Giant Ape","Boulder Toss",1)
    return [Route("变化师·改良变形后解离术",[[stone],[ray],[dict(stone,triggerChance=1-(5/6)**2)]],
                  Access(1,special=1),60,
                  f"AU每日一次改良自变巨猿，提前启动。保留自身智力、施法与专长；独立{paid}环位和可取用的无价矿石、尘土用于解离术。"
                  "同一形态维持两战，第二场也已有实际匹配法位；第二轮若已充能则没有用掉，第三轮已有两次恢复机会。",
                  "本职形态",boon=True,conc=True)]


def retained_casting(cls,level,lane,spec):
    """What retaining the caster's Spellcasting feature adds to an actual form."""
    if level<17 or not access_to(cls,level,spec,"Shapechange") or not paid(cls,level,spec,"Shapechange",9,False):return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    n=3 if sus else 1;count=(2 if near else 3) if area else 1
    mod=mod_for(cls,level,spec);dc=8+proficiency(level)+mod
    # No second hypothetical 9th-level slot: reserve the actual cast first.
    slots_left=list(slots(slot_owner(cls,spec),level));slots_left.remove(9)
    pool=slots_left[1::2] if sus else slots_left
    out=[]
    if near:
        first=next(m for m in moves(lane) if m.monster=="Salamander Inferno Master" and "焰爆" not in m.title)
        for spell,low,stat,face,nd,grow in (
                 ("Fireball",3,"dex",6,8,1),("Chain Lightning",6,"dex",8,10,0),
                 ("Fire Storm",7,"dex",10,7,0),("Sunburst",8,"con",6,12,0)):
            if not access_to(cls,level,spec,spell):continue
            for prepared in (0,1):
                rows=[];ranks=iter(r for r in pool if r>=low)
                for i in range(n):
                    row=list(first.passive)
                    if prepared or i:
                        rank=next(ranks,None)
                        if rank is not None:
                            row.insert(0,save(dice(nd+grow*(rank-low),face),dc,stat,targets=count,castSpell=spell,selfForm=True))
                    rows.append(row)
                out.append(Route("形体变化·火蜥蜴炎狱之主＋"+spell,rows,Access(1,special=1),5,
                                 "先付九环并维持形体变化，保留施法。另付剩余实际法位施瞬发非专注法术，接近至5尺用附赠移动、回合末灵光；不重用九环位。",
                                 "本职形态",boon=False,conc=True))
    if not near and level>=20:
        # The pit fiend's explicitly named spellcasting action can cast two 5th
        # level Fireballs with *zero slotted casts*. True Polymorph bars casting.
        # Shapechange keeps the PC's Charisma; Wizard/Druid profiles use +0 CHA.
        raw_dc=8+proficiency(level)+(mod if cls=="Bard" else 0)
        ball=save(dice(10,6),raw_dc,"dex",targets=count,castSpell="Fireball",selfForm=True)
        for prepared in (0,1):
            rows=[[] if i==0 and not prepared else [ball,ball] if i==int(not prepared) else [] for i in range(n)]
            # Recharge 4–6: later single-action double casts need one shared roll.
            for i in range(int(not prepared)+1,n):
                rows[i]=[dict(ball,triggerChance=.5,chanceFlag="hellfireReady"),
                         dict(ball,ifChanceFlag="hellfireReady")]
            if any(rows):
                out.append(Route("形体变化·深狱炼魔狱火施法",rows,Access(1,special=1),150,
                                 "只取本体动作的狱火施法，双五环火球同一动作且均不耗位；四至六充能。保留人物魅力计算此形态施法。",
                                 "本职形态",boon=False,conc=True))
    return out


def transformation_routes(cls,level,lane,spec=None):
    from .transformation_summons import summon_routes, object_forms
    out=wild(cls,level,lane,spec)
    for name,rank,zh in (("Polymorph",4,"变形术"),("Animal Shapes",8,"动物形态"),
                         ("Shapechange",9,"形体变化"),("True Polymorph",9,"完全变形术"),
                         ("Mass Polymorph (XGE)",9,"群体变形术（XGE）")):
        out+=self_form(cls,level,lane,spec,name,rank,zh)
    out+=alter_self(cls,level,lane,spec)+draconic(cls,level,lane,spec)+tensers(cls,level,lane,spec)
    out+=retained_casting(cls,level,lane,spec)+transmuter_cast(cls,level,lane,spec)
    out+=summon_routes(cls,level,lane,spec)+object_forms(cls,level,lane,spec)
    return out


def transform_base(cls,level,lane,spec,base):
    """Replace superseded witnesses; preserve pre-existing class riders and mark their source."""
    out=[]
    for r in base:
        if r.name in ("变形万物·成年金龙（冷启）","变形万物·成年金龙（预警）","变形术·巨猿"):continue
        if r.loadout=="荒野形态" or "巨龙威仪药水" in r.name or "恶魔变身·浩劫" in r.name:
            turns=[[dict(e,selfForm=True) if e.get("ownerForm") or
                   (("巨龙威仪药水" in r.name or "恶魔变身·浩劫" in r.name) and not e.get("deployedActor"))
                   else e for e in row] for row in r.turns]
            r=r.variant(turns=turns)
        out.append(r)
    return out
