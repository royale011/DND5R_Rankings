"""Oath deltas against the XPHB chassis. The death knight uses its WoW substitutions."""
from ..model import attack, auto, dice, primary, proficiency, save
from .hybrid_common import basic, budgets, candidates, native_route, prepare, repeat, rounds, victims
from .paladin_weapons import genie_area, genie_smites, noble_scion, reaction_attack, spell_weapons, vengeance_haste


AUDITS = {
    "Devotion":"圣洁武器在攻击动作内启动，仅所持一件近战武器获得魅力命中；焰击术与20级神圣灵光单列。",
    "Ancients":"月华之光、冰风暴改变远程法表；20级在灵光内豁免劣势，附赠激活与当轮附赠施法互斥。",
    "Vengeance":"攻击动作在30尺内发誓并获优势，猎人印记与神恩分付附赠；15级复仇之魂用当时的实际近战武器还击。自施加速另占动作与专注。",
    "Glory":"光导箭、加速术、约兰德的王者威仪提供新路线；15级防御反击必须把一次命中改成失手。",
    "Conquest":"制导打击每次消耗一次引导神力；恐惧灵光需先通过豁免，20级化身先用动作。",
    "Redemption":"力场墙17级原生取得。谴责暴行需30尺内敌人先以攻击伤害别人；按同CR普通攻击的伤害和实际反应机会单列。",
    "Crown":"9级灵体卫士、13级信仰守卫进入法表；分摊伤害、临时生命与同伴增益另归防护。",
    "Watchers":"月华之光5级获得。先攻加值不直接扣血；警觉斥责需己方先通过智感魅豁免。",
    "Noble Genies":"元素斩要求刚施展至圣斩并另用引导，狂怒跳火只打两个目标，碾压在首击后给优势。13级微元素分冷启／预施。元素守御灵光给抗性，20级次等祈愿与元素叱喝共用反应。",
    "Oathbreaker":"7级憎恨灵光只给近战武器伤害；与操纵亡灵、操纵原尸来源分开。20级黑暗领主先用动作。",
    "Holy":"誓言法表、光明道标、治疗灵光、圣疗补充与20级治疗均未新增直接削血，持续／爆发／范围继承圣武士。",
    "Ebon Blade":"死亡缠绕自1级替换圣疗；符文打击、符文附伤区分霜／邪，15级冰霜吐息只替一击。符文平时不能临战切换。",
}


def _weapon(route):
    return (route.loadout in ("双持","长柄/重武器","单手盾","弓","弩","投掷","基本武器") and not route.access.gear and
            any(e.get("weapon") for turn in route.turns for e in turn))


def _each(route, fn):
    return [[fn(e) if e.get("weapon") and not e.get("pet") else e for e in t] for t in route.turns]


def _attack_before_bonus(level, near):
    return basic("Paladin", level, near)


def _death(level, lane, base):
    near, count = lane.startswith("close"), victims(lane)
    pb, cha, dc = proficiency(level), 3, 11 + proficiency(level)
    nturn = rounds(lane)
    result = []
    for r in base:
        if "至圣斩" in r.name:
            result.append(r.variant(name=r.name.replace("至圣斩","符文打击"),
                          ledger="符文打击替换圣武士每日免费至圣斩，命中及升环骰相同。"))
        else:
            result.append(r)
    if count == 1:
        shot = _attack_before_bonus(level, near)
        for spend in (0,1):
            per_fight = cha + 1 if spend and nturn == 1 else (cha+1)//2
            coil = save(dice(min(cha, per_fight),8), dc, "con", flat=cha if level>=14 else 0)
            seq = [[shot, coil]] + [[shot] for _ in range(nturn-1)]
            if nturn > 1 and level >= 14 and per_fight >= 2:
                per_die = dict(coil,dice=dice(1,8))
                seq = [[shot,per_die] if n < per_fight else [shot] for n in range(nturn)]
            result.append(native_route("死亡缠绕＋攻击",seq,5 if near else 60,
                  "附赠与本人武器攻击配合。每长休4d8、每次至多3d8，持续两场平分；14级每次另加魅力。",spend=spend,kit="双持"))
    if level < 3:
        return result
    if count == 1:
        for r in base:
            if not _weapon(r):
                continue
            if r.loadout == "长柄/重武器" and near:
                seq=_each(r,lambda e:dict(e,onceBonus=dict(flat=cha,key="邪恶符文")))
                result.append(prepare(r,"邪恶重武器符文",seq,"邪恶符文只增幅铭刻的重型近战武器，每回合首次命中。"))
            if r.loadout == "双持" and (near or any(e.get("returningWeapon") for t in r.turns for e in t)):
                seq=[]
                for t in r.turns:
                    marked=False
                    row=[]
                    for e in t:
                        if not marked and (e.get("lightAttack")=="nick" or
                            e.get("weapon")=="off" and e.get("actionEconomy")!="bonus" and not e.get("lightAttack")):
                            marked=True
                            row.append(dict(e,dice=e["dice"]+dice(1,4)))
                        else:
                            row.append(e)
                    seq.append(row)
                result.append(prepare(r,"冰霜轻武器符文",seq,"轻型属性的一次额外攻击命中多1d4，双持者的另一附赠不重复。"))
    for spend,pool in budgets("Paladin",level,lane):
        rank=pool[0]
        if near:
            trigger=attack(dice(1,6)+(dice(1,8) if level>=11 else []),primary(level),pb+primary(level),
              first=dice(rank+1,8),link=save(dice(2,6),100,"dex",half=False,targets=count),triggerOnly=True,
              count=1+int(level>=5), weapon="main")
            result.append(native_route("冰霜符文打击迸裂",[[trigger]]+[[basic("Paladin",level,True)] for _ in range(nturn-1)],
                5,"命中才花符文打击的附赠、法术位和引导神力；目标与附近敌人各自动受2d6。",spend=spend))
            if level>=17 and rank>=5:
                result.append(native_route("Bonestorm",repeat([save(dice(4,8),dc,"con",targets=count)],lane) if nturn==1 else
                   [[save(dice(4,8),dc,"con")],[basic("Paladin",level,near)],[basic("Paladin",level,near)]],10,
                   "血符文5环、自身10尺发散。",spend=spend))
        else:
            for title,unlock,rad,stat,n,face in (
                ("Death and Decay",5,60,"wis",2,6),("Frostscythe",5,20,"con",rank+1,8),
                ("Remorseless Winter",9,30,"con",rank+3,6)):
                minimum=(unlock-1)//4+1
                if level<unlock or rank<minimum:continue
                cast=save(dice(n,face),dc,stat,targets=count)
                result.append(native_route(title,[[cast]]+[[basic("Paladin",level,False)] for _ in range(nturn-1)],
                     rad,"实际计入一个誓言法术位。冰霜符文的不同等级可选攻击不在同一施法动作叠加。",spend=spend))
            if count>1 and level>=15:
                result.append(native_route("冰霜符文掌控·一换吐息",[[save(dice(8,6),dc,"dex",targets=count)]],30,
                    "攻击动作替换一次，长休一次；字符仍可正常攻击其他目标。",spend=1))
    return result


def paladin(spec, level, lane, base):
    name = spec.short
    if spec.name=="Oath of the Ebon Blade":
        return _death(level,lane,base)
    if level<3 or name=="Holy":
        return base
    near=lane.startswith("close")
    count=victims(lane)
    mod,pb=primary(level),proficiency(level)
    dc=11+pb
    nturn=rounds(lane)
    if name=="Vengeance":base=base+spell_weapons(level,lane,base,("猎人印记",))
    if name=="Noble Genies":base=base+spell_weapons(level,lane,base,("咒唤微元素群",))
    result=list(base)
    for r in base:
        if not _weapon(r) or count!=1:
            continue
        if name=="Devotion" and (near or r.loadout=="双持"):
            seq=_each(r,lambda e:dict(e,bonus=e["bonus"]+3) if e["weapon"]=="main" else e)
            if not near:
                # The imbued melee weapon leaves the hand after a throw. The
                # other axes in this non-returning loadout were never imbued.
                seq=[list(t) for t in r.turns]
                first=next(((t,i,e) for t in seq for i,e in enumerate(t)
                            if e.get("kind")=="attack" and e.get("weapon")=="main"),None)
                if first:
                    t,i,e=first
                    buffed=dict(e,bonus=e["bonus"]+3,count=1)
                    rest=[dict(e,count=e["count"]-1)] if e.get("count",1)>1 else []
                    t[i:i+1]=[buffed,*rest]
            result.append(prepare(r,"圣洁武器",seq,"引导神力2次足够两场，每场为单件主手近战武器提高命中。"))
        if name=="Vengeance":
            if "［长投］" in r.name and r.reach>=60:
                # Its paired 20-foot option can use the vow, but a fresh target
                # first seen 60 feet away cannot be named. Preserve the original
                # same-build long throw when the distance fallback is evaluated.
                seq=[[dict(e,paladinVowFarFallback=True) for e in t] for t in r.turns]
                result.append(prepare(r,"仇敌誓言",seq,"目标最初在60尺外，无法30尺起誓。此格仅供同配近投路线在60尺使用未立誓的原武器攻击。"))
                continue
            reach=min(r.reach,30)
            seq=_each(r,lambda e:dict(e,edge=True))
            if level>=15 and near and nturn>1:
                # A reaction is a later turn. The first-turn nova never receives it.
                seq=[t+(reaction_attack(r,t,level) if i<2 else []) for i,t in enumerate(seq)]
            result.append(prepare(r,"仇敌誓言",seq,"攻击动作内启动，限30尺。15级满三轮按前两次敌方回合各65%有一次可达攻击的场景估计。",reach=reach))
        if name=="Oathbreaker" and near and level>=7:
            result.append(prepare(r,"憎恨灵光",_each(r,lambda e:dict(e,flat=e["flat"]+3)),"只给本人近战武器伤害加魅力。"))
        if name=="Conquest":
            seq=[]
            for i,t in enumerate(r.turns):
                seq.append([dict(e,boostMissDie=[10,1],boostMissUses=1) if
                            e.get("weapon") and i==0 else e for e in t])
            result.append(prepare(r,"制导打击",seq,"一次引导神力留给首轮失手的武器攻击，增加固定10。"))
        if name in ("Noble Genies","Glory","Watchers","Conquest","Redemption") and nturn==3:
            # Incoming hit probabilities are evidence-limited sensitivity inputs.
            event=None
            if name=="Noble Genies" and level>=15:
                event=save(dice(2,10),dc,"dex",flat=3,triggerChance=.45)
            if name=="Glory" and level>=15:
                event=dict(basic("Paladin",level,near),count=1,triggerChance=.15)
            if name=="Watchers" and level>=15:
                event=auto(dice(2,8),3,triggerChance=.125)
            if name=="Conquest" and level>=15:
                event=auto([],3,triggerChance=.45)
            if name=="Redemption":
                from ..model import targets
                # Normal single-hit source from same CR only; see package README.
                e_damage=representative_hit(targets()[level,lane]["cr"])
                if e_damage:
                    event=save([],dc,"wis",flat=e_damage,triggerChance=.25)
            if event:
                seq=[]
                for i,t in enumerate(r.turns):
                    if i>=2 or name=="Redemption" and i:
                        seq.append(list(t));continue
                    # CHA 16 supplies three rebukes per long rest. Across both
                    # reference fights, reserve the second enemy-round reaction
                    # in only one, even if the previous possible triggers landed.
                    billed=(dict(event,tableKey="圣武士两战资源",tableSides=2,tableFace=1)
                            if name=="Noble Genies" and i==1 else event)
                    seq.append(t+[billed])
                result.append(prepare(r,"敌方回合的反应",seq,
                    "同窗口前两个敌方回合。被命中45%、+3护甲恰好挡中15%、盟友被击且可谴责25%、通过指定豁免12.5%均为情形估计。",
                    reach=min(r.reach,30) if name=="Redemption" else r.reach))
        if name=="Glory" and level>=9 and not r.conc and nturn==3:
            # Haste's own first-turn constrained action can make one attack immediately.
            hit = next(e for e in r.turns[0] if e.get("weapon"))
            haste = dict(hit,count=1,whenCrit=False,first=[],flat=mod,
                         dice=dice(1,8)+(dice(1,8) if near and level>=11 else []))
            result.append(prepare(r,"自施加速术",[[haste],*[t+[haste] for t in r.turns[1:]]],
                          "首轮用动作专注3环加速，当轮及之后的加速动作均只一击；再恢复原攻击动作。",spend=True,conc=True))
    if name=="Conquest" and level>=7 and near and count>1:
        result.append(native_route("征服灵光＋威压",[[save([],dc,"wis",half=False,flat=level//2,targets=count)]],
                        10,"首轮动作用引导神力，恐惧目标在其回合开始时受半圣武士等级伤害。"))
    if name=="Devotion" and level==20 and count>1:
        result.append(native_route("神圣灵光",[[auto([],3+pb,targets=count)]],10 if near else 30,
                      "附赠激活灵光，每个敌人于其回合开始时受到固定伤害；不占主动作。",spend=1,occupied=0))
    if name=="Vengeance":result+=vengeance_haste(level,lane,base)
    if name=="Noble Genies":
        result.extend(genie_smites(level,lane,base))
        result.extend(genie_area(level,lane))
        result.extend(noble_scion(level,lane,base))
    if name=="Ancients" and level==20:
        for r in candidates(base,lambda x:x.loadout=="施法" and not x.access.gear,level=level,lane=lane):
            seq=[[dict(e,saveDisadv=True) if e["kind"]=="save" else e for e in t] for t in r.turns]
            if seq!=r.turns:
                result.append(prepare(r,"古贤勇士",seq,"附赠激活，位于本人30尺灵光内的目标对法术豁免劣势；当轮魔法动作仍可施法。",spend=True,reach=min(30,r.reach)))
                if count==1:
                    w=basic("Paladin",level,near)
                    result.append(prepare(r,"预启古贤勇士·迅捷法术",[t+[w] for t in seq],
                              "提前用附赠激活，后续把每个施法动作改为附赠，主动作仍可发动近战或短弓攻击。",
                              spend=True,warn=True,reach=min(30,r.reach)))
    if name=="Conquest" and level==20 and count==1:
        for r in candidates(base,_weapon,level=level,lane=lane):
            bonus=basic("Paladin",level,near)
            bonus=dict(bonus,count=1,crit=19 if near else 20)
            for pre in (False,True):
                if not pre and nturn==1:continue
                seq=[[dict(e,crit=19) if near and e.get("weapon") else e for e in t]+[bonus]
                     if i or pre else [] for i,t in enumerate(r.turns)]
                result.append(prepare(r,"无敌征服者",seq,"先以动作启动，再用攻击动作多打一击；只有近战武器19重击。",spend=True,warn=pre))
    if name=="Glory" and level==20 and count==1:
        for r in candidates(base,_weapon,level=level,lane=lane):
            if not r.access.spend and "原武器" not in r.name and r.loadout not in ("弓","基本武器"):continue
            seq=[]
            for tr in r.turns:
                # Reserve the free 1/turn success for a rolled miss. Existing epic
                # Boon of Combat Prowess already independently converts a miss.
                seq.append([dict(e,boostMissDie=[25,1],boostMissUses=1) if e.get("weapon") else e for e in tr])
            result.append(prepare(r,"活体传说·必中",seq,"预先以附赠开启，普通每回合额外必中；此路线保守只另用一次，原史诗恩惠仍照算。",warn=True,spend=True))
    if name=="Oathbreaker" and level==20 and count==1:
        field=attack(dice(3,10),3,3+pb)
        for pre in (False,True):
            seq=[[field]+([basic("Paladin",level,near)] if pre or i else []) for i in range(nturn)]
            result.append(native_route("黑暗领主·阴影攻击",seq,10 if near else 30,"先花动作启动，附赠作一次阴影攻击，生命削减与恐惧场景分开。",spend=1,warn=pre))
    if name=="Glory" and near and level>=17:
        e=save(dice(4,6),dc,"wis",targets=count)
        result.append(native_route("约兰德的王者威仪",repeat([e],lane),10,"五环专注、首轮动作，逐轮每个目标只计一次触发。",spend=1,conc=True))
    return result


from functools import lru_cache
import re
from statistics import median
from ..model import read


@lru_cache(None)
def representative_hit(cr):
    """Median printed damage of one ordinary weapon/spell hit (exclude Multiattack)."""
    hits=[]
    for monster in read("bestiary/bestiary-xmm.json")["monster"]:
        challenge=monster.get("cr",{})
        if (challenge.get("cr") if isinstance(challenge,dict) else challenge)!=cr:
            continue
        for action in monster.get("action",[]):
            text=" ".join(s for s in action.get("entries",[]) if isinstance(s,str))
            if "{@atkr" not in text and "{@atk " not in text:
                continue
            damage=re.search(r"(\d+) \(\{@damage",text)
            if damage:hits.append(int(damage[1]))
    return median(hits) if hits else 0
