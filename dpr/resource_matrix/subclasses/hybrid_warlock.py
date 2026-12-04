"""Published patrons. Attach dice to their actual attack, save, target and resource."""
from functools import lru_cache
from ..model import attack, auto, cantrip, dice, primary, proficiency, read, save, targets
from .hybrid_common import basic, budgets, candidates, native_route, no_bonus_spell, prepare, repeat, rounds, victims


AUDITS={
    "Archfey":"6级惊怖步在起点或终点5尺内群伤，要求本人到过当地；附赠迷踪步可与伤害戏法并用。",
    "Celestial":"6级光耀之魂每回合仅增强一个受击目标。XPHB准备天界召唤，XGE兼容版有炽焰法球和焰击术；复苏需濒死。",
    "Fiend":"新版邪魔法表3级即有灼热射线、5级火球术。14级穿越冥狱先命中再过魅力豁免，仅非邪魔受8d10。",
    "Great Old One":"觉醒心智附赠、有感知豁免；10级魔能诅咒压指定属性豁免；14级异怪召唤可免专注，挥击与诅咒先后占用实际动作。",
    "Fathomless":"深海触须需附赠创造，之后每次攻击也要附赠；10级伤害2d8。雷鸣波、闪电束、寒冰锥和魔手来自本宗主。",
    "Genie":"巨灵之怒每回合第一次攻击命中追加熟练值；土巨灵荆棘丛生与斥力魔爆、火巨灵火球分别为固定宗主路线。次等祈愿按多日恢复。",
    "Hexblade":"咒剑诅咒须30尺内附赠、每短休一次；逐次伤害加熟练，攻击19重击。与脆弱诅咒不能都在首轮启动。",
    "Undying":"不朽者从扩展法表取得致病射线和疫病术。自疗、豁免、稳定与长期存活另计。",
    "Undead":"使用RHW新版，恐惧形态在附赠启动，6级死冥印记每回合仅一次额外死灵伤害骰；10级爆发需实际降至0 HP。",
    "Vestige":"契灵伙伴消耗附赠或替换一击，不能同时行动两次。选择固定领域；14级拟态生命转换用动作、长休一次，变形灵体多重攻击仍需指挥。",
}


@lru_cache(None)
def _nonfiend(cr):
    mons=[]
    for m in read("bestiary/bestiary-xmm.json")["monster"]:
        challenge=m["cr"]
        if (challenge.get("cr") if isinstance(challenge,dict) else challenge)!=cr:continue
        typ=m.get("type")
        mons.append((typ.get("type") if isinstance(typ,dict) else typ)!="fiend")
    return sum(mons)/len(mons) if mons else 1


def _caster(r):
    return (r.loadout in ("施法","武器戏法","职业戏法","魔能爆","弓","基本武器","契刃","长柄/重武器")
            and not r.access.gear and not r.portable_area)


def _genie(level,lane,base):
    out=[]
    count=victims(lane)
    nturn=rounds(lane)
    near=lane.startswith("close")
    mod,pb=primary(level),proficiency(level)
    if count==1:
        for r in base:
            if not _caster(r):continue
            seq=[[dict(e,onceBonus=dict(flat=pb,key="灵器")) if e["kind"]=="attack" and not e.get("pet") else e for e in t] for t in r.turns]
            if seq!=r.turns:
                out.append(prepare(r,"巨灵之怒",seq,"触及容器且命中，每回合仅第一次加熟练值；与攻击本身的附伤分别计。"))
    if not near and count==1 and level>=3:
        # Only one hit per later turn is assigned both a push and a pull. Both
        # movements remain within the same 40-foot patch; no infinite treadmill.
        # Extra displacement is environmental damage, not doubled by criticals.
        n=cantrip(level)
        ray=attack(dice(1,10),mod,mod+pb,count=n,cantrip=True,onceBonus=dict(
            dice=dice(4 if level<5 else 8,4),flat=pb,key="推拉穿刺",crit=False))
        for warned in (False,True):
            if not warned and nturn==1:continue
            seq=[[ray] if i or warned else [] for i in range(nturn)]
            out.append(native_route("土巨灵·荆棘推拉",seq,120,
                    "本人专注荆棘丛生，命中后仅一束作10尺推；5级起斥力及哈达之握可推10尺拉回10尺，循环保留足够地形。额外穿刺不随重击。",
                    warn=warned,conc=True,kit="魔能爆"))
    if level>=14 and not near:
        # Mean recharge 2.5 long rests; a daily nova opportunity has 40% access
        # under use-at-first-opportunity across a long series of adventuring days.
        e=save(dice(10,8),8+mod+pb,"dex",targets=count,triggerChance=.4)
        out.append(native_route("次等祈愿·连锁闪电",[[e]]+[[basic("Warlock",level,False)] for _ in range(nturn-1)],
             150,"次等祈愿的1d4次长休间隔按长期每天遇一场机会折算40%可用。动作复制六环连锁闪电。",
             spend=1))
    return out


def _companion(level,lane,base,name):
    count=victims(lane)
    if count>1:return []
    near=lane.startswith("close")
    mod,pb=primary(level),proficiency(level)
    if name=="Fathomless":
        pet=attack(dice(1+int(level>=10),8),0,mod+pb)
        reach=60
    else:
        pet=attack(dice(1,6),3+mod,mod+pb,pet=True,ownTurn=True)
        reach=60
    out=[]
    for r in candidates(base,no_bonus_spell,level=level,lane=lane,limit=5):
        seq=[list(t)+[pet] for t in r.turns]
        out.append(prepare(r,"深海触须" if name=="Fathomless" else "契灵伙伴",seq,
                "附赠命令且每轮只击一次；本人的主动作与专注仍可用于上述路线。",reach=min(r.reach,reach)))
        if name=="Vestige" and level>=14:
            rank=min(9,level//2)
            spirit=attack(dice(2,6),3+rank,mod+pb,count=rank//2,pet=True,ownTurn=True)
            for warn in (False,True):
                seq=[(list(t) if i or warn else [])+[spirit] for i,t in enumerate(r.turns)]
                out.append(prepare(r,"契灵拟态生命（魔鬼）",seq,"长休一次，动作转化、附赠命令；每次仅一个灵体动作。本体与灵体分别攻击。",spend=True,warn=warn,reach=min(r.reach,150)))
    return out


def _old_one(level,lane,base):
    if level<6:return []
    count=victims(lane)
    mod,pb=primary(level),proficiency(level)
    dc=8+mod+pb
    near=lane.startswith("close")
    out=[]
    if count==1:
        t=targets()[level,lane]
        fail=max(0,min(1,(dc-t["saves"]["wis"]-1)/20))
        for r in candidates(base,no_bonus_spell,level=level,lane=lane):
            # The save is made only once for the bond, not per attack. Use a
            # persistent scene switch supported by the simulator for all attacks.
            seq=[[dict(e,conditionalEdge=fail,edgeKey="心灵") if e["kind"]=="attack" and not e.get("pet") else e for e in tr] for tr in r.turns]
            if seq!=r.turns:
                out.append(prepare(r,"心灵洞察战斗",seq,"附赠觉醒心智，目标仅在首次失败感知豁免时给本人优势，限制30尺。",
                                  spend=True,reach=min(r.reach,30)))
    if level>=7 and not near and not lane.endswith("burst"):
        for spend,pool in budgets("Warlock",level,lane):
            rank=pool[0]
            if rank<4:continue
            strike=attack(dice(1,8),rank+3,mod+pb,pet=True,count=rank//2)
            aura=save(dice(2,6),dc,"wis",half=False,targets=count,pet=True)
            summon=[aura] if count>1 else [strike,aura]
            row=summon+([basic("Warlock",level,False)] if count==1 else [])
            seq=[summon]+[row for _ in range(rounds(lane)-1)]
            out.append(native_route("异怪召唤·夺心魔低语",seq,90,"动作召唤至敌阵，灵体回合开始感知失败受2d6，之后它攻击。人物距召唤点最多90尺。",spend=spend,conc=level<14))
            if level>=14 and count==1 and rounds(lane)>1:
                eb=attack(dice(1,10)+dice(1,6),mod,mod+pb,count=cantrip(level))
                hexed=dict(strike,first=dice(1,6))
                out.append(native_route("先造奴仆再下魔能诅咒",[summon,[hexed,aura,eb],[hexed,aura,eb]],90,
                     "14级起召异怪可免专注；次轮附赠用另一契约位下咒，指定诅咒能力，灵体每回合最多一次附伤。",
                     spend=1,conc=True))
    if level>=10 and count==1 and rounds(lane)==3:
        for r in candidates(base,lambda r:_caster(r) and not r.conc and r.loadout=="施法" and
                            all(any(e["kind"]=="save" for e in t) for t in r.turns),level=level,lane=lane):
            if not nontaxing_hex(level,r):continue
            seq=[[basic("Warlock",level,near)]]
            for tr in r.turns[1:]:
                seq.append([dict(e,saveDisadv=True) if e["kind"]=="save" else e for e in tr])
            out.append(prepare(r,"魔能诅咒",seq,"第1轮附赠以独立契约位诅咒并施戏法；后两轮该单目标所选属性豁免劣势。",spend=True,conc=True,reach=min(90,r.reach)))
    if level>=10 and count==1 and not near:
        strike=save(dice(cantrip(level),6),dc,"int",half=False,flat=mod,saveDisadv=True,castSpell="Mind Sliver")
        out.append(native_route("魔能诅咒＋苦痛心灵之楔",repeat([strike],lane),60,
            "附赠耗一契约位指定智力，同回合动作用魔契戏法；苦痛魔爆祈唤选择此戏法。目标豁免劣势，不计命中型脆弱诅咒附伤。",conc=True))
    return out


def nontaxing_hex(level,route):
    # At least four slots across two encounters pay for Hex plus one more spell
    # each. Do not construct a three-slotted-round sustained plan out of two.
    return level>=17 and "三轮分摊法术位" not in route.name


def warlock(spec,level,lane,base):
    if level<3:return base
    name=spec.short
    nturn=rounds(lane)
    near=lane.startswith("close")
    count=victims(lane)
    mod,pb=primary(level),proficiency(level)
    dc=8+mod+pb
    out=list(base)
    if name=="Genie":out+=_genie(level,lane,base)
    if name in ("Fathomless","Vestige"):out+=_companion(level,lane,base,name)
    if name=="Great Old One":out+=_old_one(level,lane,base)
    if name in ("Undying","Undead") and count==1:
        for spend,pool in budgets("Warlock",level,lane):
            rank=pool[0]
            if near and level>=9 and rank>=5 and name=="Undying":
                e=save(dice(11,8),dc,"con",half=False)
                out.append(native_route("疫病术",[[e]]+[[basic("Warlock",level,near)] for _ in range(nturn-1)],5,
                         "五环、动作触及，体质豁免成功无伤。",spend=spend))
            elif not near:
                e=attack(dice(rank+1,8),0,mod+pb)
                out.append(native_route("致病射线",[[e]]+[[basic("Warlock",level,near)] for _ in range(nturn-1)],60,
                         "相应法表的致病射线为带位远程法术攻击。",spend=spend))
    if name=="Archfey" and level>=6 and near:
        step=save(dice(2,10),dc,"wis",half=False,targets=count)
        if count>1:
            out.append(native_route("惊怖迷踪步",[[step]],5,"附赠迷踪步，各目标需距起点／终点5尺；魅力次无位施法。",occupied=0))
        for r in candidates(base,no_bonus_spell,level=level,lane=lane):
            seq=[t+([step] if i<max(1,mod//2) else []) for i,t in enumerate(r.turns)]
            out.append(prepare(r,"惊怖迷踪步",seq,"每轮附赠至多一次；魅力次无位用法在两场间平分。",reach=min(5,r.reach)))
    if name=="Celestial" and count==1:
        if not near:
            e=save(dice(cantrip(level),8),dc,"dex",half=False,flat=mod if level>=6 else 0)
            out.append(native_route("圣火术",repeat([e],lane),60,"天界法表获得光耀戏法；6级起加一次魅力。"))
        if level>=6:
            prefixes=("克敌先击","火焰箭","光导箭","焰击术","圣火术","火球术")
            for r in base:
                if not _caster(r) or not r.name.startswith(prefixes):continue
                seq=[]
                for t in r.turns:
                    row=list(t)
                    if row and not row[0].get("pet"):
                        if row[0]["kind"]=="attack":
                            row[0]=dict(row[0],onceBonus=dict(flat=mod,key="光耀之魂"))
                        else:row[0]=dict(row[0],flat=row[0].get("flat",0)+mod)
                    seq.append(row)
                out.append(prepare(r,"光耀之魂",seq,"明确造成光耀或火焰伤害的本人法术对一个目标增加魅力。"))
    if name=="Fiend" and level>=14 and count==1:
        prob=_nonfiend(targets()[level,lane]["cr"])
        for r in candidates(base,_caster,level=level,lane=lane,limit=4):
            if not any(e["kind"]=="attack" and not e.get("pet") for e in r.turns[-1]):continue
            seq=[list(t) for t in r.turns]
            # The foe vanishes upon transport. Only the last attack tries, leaving
            # every earlier hit achievable even if this last save fails.
            for i in reversed(range(len(seq[-1]))):
                e=seq[-1][i]
                if e["kind"]!="attack" or e.get("pet"):continue
                if i!=len(seq[-1])-1:continue
                bonus=dict(dice=dice(8,10),key="冥狱",crit=False,dc=dc,stat="cha",chance=prob)
                chosen=dict(e,onceBonus=bonus,count=1)
                seq[-1][i:]=([dict(e,count=e["count"]-1)] if e.get("count",1)>1 else [])+[chosen]
                out.append(prepare(r,"穿越冥狱",seq,"最后一击命中后再魅力豁免；离场前没有虚构的后续攻击。邪魔构成取同CR的XMM样本。",spend=True))
                break
    if name=="Hexblade" and count==1 or name=="Undead" and level>=6 and count==1:
        for r in candidates(base,no_bonus_spell,level=level,lane=lane,limit=5):
            seq=[]
            for t in r.turns:
                tr=[]
                for e in t:
                    if e.get("pet"): tr.append(e);continue
                    if name=="Hexblade":
                        if e["kind"]=="attack":tr.append(dict(e,crit=min(19,e.get("crit",20)),flat=e.get("flat",0)+pb))
                        else:tr.append(dict(e,flat=e.get("flat",0)+pb))
                    elif e["kind"]=="attack" and (not e.get("weapon") or r.loadout=="契刃") and e.get("dice"):
                        die=max(x[1] for x in e["dice"])
                        tr.append(dict(e,onceBonus=dict(dice=dice(1,die),key="死灵印记")))
                    else:tr.append(e)
                seq.append(tr)
            if seq!=r.turns:
                out.append(prepare(r,"咒剑诅咒" if name=="Hexblade" else "恐惧形态·死冥印记",
                  seq,"附赠占用首轮；本人单目标伤害。咒剑每短休一次且30尺，死冥印记须本次攻击造成死灵伤害且每回合一次。",
                  reach=min(30,r.reach) if name=="Hexblade" else r.reach,spend=name=="Hexblade"))
    return out
