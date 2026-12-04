"""Two named, full-HP Lightning Ring witnesses. These are conditional, never Tier grades."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import comb

from dpr.resource_matrix.model import read, spell_data, targets
from dpr.resource_matrix.subclasses.catalog import catalog


def _convolve(left,right):
    out=[0]*(len(left)+len(right)-1)
    for x,n in enumerate(left):
        if n:
            for y,m in enumerate(right):
                if m:out[x+y]+=n*m
    return out


def _rolls(count):
    freqs=Counter(sum(values) for values in product(range(1,7),repeat=count))
    return [freqs[i] for i in range(6*count+1)]


@lru_cache(None)
def _pulse(immune=frozenset(),all_fail=False):
    # Each resistance/save is resolved within its real damage type. Treating
    # every save as successful is safe even with all Legendary Resistances.
    ordinary=_rolls(3);parts=[]
    for damage_type in ("lightning","thunder"):
        if damage_type in immune:parts.append([sum(ordinary)]);continue
        counts=Counter()
        for damage,p in enumerate(ordinary):counts[damage if all_fail else damage//2]+=p
        parts.append([counts[i] for i in range(max(counts)+1)])
    return tuple(_convolve(*parts))


@lru_cache(None)
def damage_bound(entries,hp,immune=frozenset(),all_fail=False):
    distribution=[1]
    for _ in range(entries):distribution=_convolve(distribution,_pulse(immune,all_fail))
    total=sum(distribution);success=Fraction(sum(distribution[hp:]),total)
    effective=Fraction(sum(min(v,hp)*p for v,p in enumerate(distribution)),total)
    raw=Fraction(sum(v*p for v,p in enumerate(distribution)),total)
    return dict(one=success,both=max(Fraction(),2*success-1),raw=2*raw,effective=2*effective)


def initiative_bound(player_bonus,enemy_bonus,player_dice,enemy_disadvantage,groups=1):
    """Strict victory only. Re-roll the lower Advantage die with Heroic Inspiration."""
    p=Fraction()
    for die in range(1,21):
        player=Fraction(die**player_dice-(die-1)**player_dice,20**player_dice)
        below=max(0,min(20,die+player_bonus-enemy_bonus-1))
        foe=1-(1-Fraction(below,20))**2 if enemy_disadvantage else Fraction(below,20)
        p+=player*foe**groups
    return p


@lru_cache(None)
def white_dragon_without_haste():
    """One dragon's exact survival against 22 entries, spending its first four LRs."""
    n=22;hp=333
    # DC 19, Con +8: exactly half the rolls would fail. The dragon's strategy
    # is feasible; two kills cannot be more likely than killing this one.
    half=_pulse();full=_pulse(all_fail=True)
    h=[[1]];f=[[1]]
    for _ in range(n):h.append(_convolve(h[-1],half));f.append(_convolve(f[-1],full))
    count=0
    for failures in range(n+1):
        full_hits=max(0,failures-4)
        outcome=_convolve(h[n-full_hits],f[full_hits])
        count+=comb(n,failures)*sum(outcome[hp:])
    single=Fraction(count,2**n*6**(6*n))
    return {"single":single,"first_clear_upper":single,"same_initiative_upper":initiative_bound(11,12,3,False)*single}


def _grid(wide,entries):
    """Edges of two disjoint footprints. Rider remains on the same square of the mount."""
    foes=({(5*x,-5*y) for x in range(wide) for y in range(wide)},
          {(5*x,5*(y+1)) for x in range(wide) for y in range(wide)})
    if foes[0]&foes[1]:raise ValueError("overlapping monster spaces")
    inside=[False,False];totals=[0,0]
    dist=lambda a,b:max(abs(a[0]-b[0]),abs(a[1]-b[1]))
    for j in range(2*entries):
        x=-10 if j%2==0 else -15
        mount={(x-dx,y) for dx,y in ((0,0),(0,5),(5,0),(5,5))}
        rider=(x,0)
        for i,enemy in enumerate(foes):
            if mount&enemy:raise ValueError("mount enters enemy space")
            separation=min(dist(rider,t) for t in enemy)
            now=separation<=10
            totals[i]+=now and not inside[i];inside[i]=now
    if totals!=[entries,entries] or any(inside):raise ValueError("invalid boundary crossing")
    return tuple(totals),10*entries


def _monster(name):
    return next(x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["source"]=="XMM" and x["name"]==name)


def _rules(level):
    name="Vampire" if level==15 else "Ancient White Dragon";creature=_monster(name)
    book=read("spells/spells-au.json")["spell"];ring=next(s for s in book if s["name"]=="Lightning Ring")
    assert ring["source"]=="AU" and ring["page"]==41 and ring["level"]==8 and ring["time"][0]["unit"]=="bonus"
    assert ring["duration"][0]["concentration"] and ring["range"]["distance"]["amount"]==10 and "once" not in ring["entries"][0].lower()
    assert ring["damageInflict"]==["lightning","thunder"]
    text={s["name"]:s for s in read("spells/spells-xphb.json")["spell"]}
    assert text["Phantom Steed"]["meta"]["ritual"] and "100 feet" in str(text["Phantom Steed"]["entries"])
    assert "any damage" in str(text["Phantom Steed"]["entries"]) and "10 feet" in str(text["Longstrider"]["entries"])
    assert text["Enhance Ability"]["duration"][0]["concentration"] and not text["Foresight"]["duration"][0].get("concentration")
    assert "Disengage" in str(text["Haste"]["entries"]) and text["Haste"]["duration"][0]["concentration"]
    spells=spell_data()
    assert all({"Bard","Wizard"}<=spells[n][1] for n in ("Longstrider","Enhance Ability","Foresight"))
    assert all("Wizard" in spells[n][1] for n in ("Phantom Steed","Lightning Ring","Haste"))
    secrets=next(f for f in read("class/class-bard.json")["classFeature"] if f["name"]=="Magical Secrets" and f["source"]=="XPHB")
    assert secrets["level"]==10 and "class=Wizard" in str(secrets["entries"])
    human=next(r for r in read("races.json")["race"] if r["name"]=="Human" and r["source"]=="XPHB")
    traits_h={e["name"]:str(e["entries"]) for e in human["entries"]}
    assert "Heroic Inspiration" in traits_h["Resourceful"] and "Origin feat" in traits_h["Versatile"]
    alert=next(f for f in read("feats.json")["feat"] if f["name"]=="Alert" and f["source"]=="XPHB")
    assert {"Initiative Proficiency","Initiative Swap"}<={e["name"] for e in alert["entries"] if isinstance(e,dict)}
    assert not {"lightning","thunder"}&set(creature.get("resist",[])+creature.get("immune",[]))
    assert not creature.get("reaction") and creature["initiative"]["proficiency"]==2
    expected=targets()[level,"close_aoe"]
    assert expected["cr"]==creature["cr"]["cr"] and expected["count"]==2
    traits={v["name"]:str(v["entries"]) for v in creature["trait"]}
    if level==15:
        assert "M" in creature["size"] and creature["hp"]["average"]==195 and creature["dex"]==18
        assert "destroyed" in traits["Misty Escape"] and "ability checks" in traits["Vampire Weakness"]
        assert "sunlight" in str(creature["bonus"]) and "3/Day" in str(traits) and "reach 5 ft." in str(creature["action"])
    else:
        assert creature["size"]==["G"] and creature["hp"]["average"]==333 and creature["dex"]==10
        assert "4/Day, or 5/Day in Lair" in str(traits) and "reach 15 ft." in str(creature["action"])
        assert "Freezing Burst" in str(creature["legendary"]) and "Pounce" in str(creature["legendary"])
    return creature


@lru_cache(None)
def witness(level):
    if level not in (15,20):raise ValueError("only the two registered encounters have certificates")
    foe=_rules(level);vampire=level==15;entries=22 if vampire else 44
    geometry=_grid(1 if vampire else 4,entries)
    init=initiative_bound(9 if vampire else 11,14 if vampire else 12,3,vampire)
    separate=initiative_bound(9 if vampire else 11,14 if vampire else 12,3,vampire,2)
    damage=damage_bound(entries,foe["hp"]["average"])
    no_hero=initiative_bound(9 if vampire else 11,14 if vampire else 12,2,vampire)
    return {"level":level,"tier":3 if vampire else 4,"target":foe["name"],"page":foe["page"],
            "hp":foe["hp"]["average"],"cr":foe["cr"]["cr"],"crossings":geometry[0],"feet":geometry[1],
            "group_initiative":init,"separate_initiative":separate,"single_damage_success":damage["one"],
            "both_damage_lower":damage["both"],"joint_lower":init*damage["both"],
            "separate_joint_lower":separate*damage["both"],"without_inspiration":no_hero*damage["both"],
            "first_effective_lower":damage["effective"],"first_raw_lower":damage["raw"],
            "effective_lower":init*damage["effective"],"raw_lower":init*damage["raw"],
            "mount_damage":0,"phase_ex":False}


def ex_witnesses(*,include_inherited=True):
    """Rows in deployment-ex.csv's native schema. All scores are joint lower bounds."""
    from dpr.resource_matrix.subclasses.deployment_ex import _row
    result=[]
    for lv in (15,20):
        w=witness(lv);vampire=lv==15
        subject=("Vampire ×2（XMM p317，非巢穴 CR13，各195 HP，原形处于日照）" if vampire else
                 "Ancient White Dragon ×2（XMM p330，非巢穴 CR20，各333 HP，地面相邻）")
        task="闪电之环骑乘同轮清除两只满血"+("吸血鬼" if vampire else "远古白龙")
        for cls,title in (("Wizard","法师"),("Bard","吟游诗人")):
            learned="法术书中已记载幻影驹。" if cls=="Wizard" else "10级起以魔法奥秘选取幻影驹，15级再取闪电之环。"
            setup=learned+("警觉人类，敏捷18、施法主属性20，英雄激励。本人战前仪式幻影驹、一环大步奔行、二环敏捷增强，掷先攻后附赠八环开环，坐骑疾走220尺，两敌各进22次。" if vampire else
                  "警觉人类，敏捷20、施法主属性20，英雄激励。本人预备幻影驹、一环大步奔行、九环预警术；队友战前以三环加速术专注于马。掷先攻后本人附赠八环开环，马疾走与撤离各一次，440尺，两敌各进44次。")
            note=("所有豁免一概成功，闪电、雷鸣各自取半，计入两敌前先攻与群灭并集下界，平手判敌。不计骑手主动作伤害，马输出0。"
                  +("日照妨碍吸血鬼先攻且阻止雾化，未计任何阳光伤害。" if vampire else
                     "受控马的行动发生在骑手回合；若盟友原本更快，用警觉与最快自愿盟友交换，在龙能执行传奇动作之前完成。")
                  +" 完整地图、独立先攻与移除资源对照见 docs/work-notes/2026-11-28-dpr-lightning-ring-ex.md。阶段上界未认证。")
            row=_row("具名路线",cls,w["tier"],"近距范围",lv,task,subject,setup,
                float(w["joint_lower"]),"",float(w["raw_lower"]),float(w["effective_lower"]),
                status="条件EX" if w["joint_lower"]>=Fraction(1,2) else "该条件未达EX",note=note,
                owner=float(w["effective_lower"]),unit=0.)
            result.append(row)
            if not include_inherited or w["joint_lower"]<Fraction(1,2):continue
            for s in catalog():
                if s.cls!=cls or s.file_class!=cls.lower() or s.source=="EGW":continue
                result.append({**row,"记录":"本职见证继承","身份":s.key,"任务":"继承本职条件EX（"+title+"） · "+task,
                               "依据":f"原证人 {cls}／{lv}级／近距范围。该正式子职保留相同的法表、先攻与真实资源。"
                               +("开始时没有上一回合奥术偏转施法限制。" if s.name=="War Magic" else "")+note})
    return result
