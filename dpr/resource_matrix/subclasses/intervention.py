"""XPHB Cleric setup, bonus attacks and finite short-rest recovery."""
from dataclasses import dataclass
from ..model import Access, Route, attack, auto, budget, cantrip, dice, primary, proficiency, save


def _war_weapon(level, guided=False, multiplier=1):
    e=attack(dice(1,8),3,proficiency(level)+3,weapon="main",damageMultiplier=multiplier,
             damageType="slashing")
    if guided:e.update(boostMissDie=[10,1],boostMissUses=1)
    return e


def _divine_strike(level, multiplier=1):
    return auto(dice(1+int(level>=14),8),ifHit=True,followHitCrit=True,
                damageMultiplier=multiplier,damageType="radiant",divineStrikeChosen=True)


def war_divine_strike(level, base):
    if level<7:return []
    out=[]
    for r in base:
        if not any(s in r.name for s in ("战斗祭司","战争祭司")):continue
        rows=[]
        for tr in r.turns:
            t=list(tr)
            if (t and t[-1].get("weapon") in ("main","off") and not t[-1].get("pet")
                    and not any((e.get("weapon") and not e.get("pet")) or e.get("divineStrikeChosen") for e in t[:-1])):
                t.append(_divine_strike(level))
            rows.append(t)
        if rows!=r.turns:
            out.append(r.variant(name=r.name.replace("战斗祭司","战争祭司")+"／神圣打击",turns=rows,
                                 ledger=r.ledger+" 已选择神圣打击，主动作未作武器攻击，本人附赠命中额外光耀一次。"))
    return out


def _channel_pool(level, paired):
    count=2+int(level>=6)+int(level>=18)
    return count//2 if paired else count


def _spectral(level,rank,force_vulnerable=False,guided=False,tick=False):
    ability=primary(level)
    e=attack(dice(rank-1,8),ability,proficiency(level)+ability,
             castSpell="Spiritual Weapon",ongoingTick=tick,damageType="force",
             damageMultiplier=2 if force_vulnerable else 1)
    if guided:e.update(boostMissDie=[10,1],boostMissUses=1)
    return e


def _action(level,near):
    if near:
        # This protector can use a longsword, and has chosen Divine Strike
        # rather than Potent Spellcasting. The other hand is available for S.
        return [_war_weapon(level)]+([_divine_strike(level)] if level>=7 else [])
    return [save(dice(cantrip(level),8),8+primary(level)+proficiency(level),"dex",half=False,
                 flat=primary(level) if level>=7 else 0,castSpell="Sacred Flame",damageType="radiant")]


def _leveled_action(level,rank,near):
    if near:
        return save(dice(rank+1,10),8+proficiency(level)+primary(level),"con",castSpell="Inflict Wounds",
                    damageType="necrotic")
    return attack(dice(rank+3,6),0,proficiency(level)+primary(level),castSpell="Guiding Bolt",damageType="radiant")


def _matching(events,kind):
    return [dict(e,damageMultiplier=2) if e.get("damageType")==kind else e for e in events]


def cleric_routes(cls,level,lane,spec):
    if cls!="Cleric" or level<3:return []
    near=lane.startswith("close");area=lane.endswith("aoe");sustained=lane.endswith("sustained")
    mod,pb=primary(level),proficiency(level);dc=8+mod+pb
    war=bool(spec and spec.name=="War Domain")
    n=3 if sustained else 1;step=cantrip(level);out=[]
    fallback=_action(level,near)
    def add(text,turns,reach,ledger,spend=0,tag="",conc=False,warn=0,occupied=1.):
        if near==(reach<=15):
            out.append(Route(text,turns,Access(spend=spend,special=warn),reach,ledger,"神术",
                             conc=conc,occupied=occupied,deploy=tag))
    if not area:
        for spend in (0,1):
            pool=budget(cls,level,sustained or not spend)
            if not pool:continue
            rank=pool[0]
            if rank<2:continue
            def spectral(r,bright=False,guided=False,tick=False):
                return _spectral(level,r,bright,guided,tick)
            # Each owner turn has its one BA. For a near entry the owner actually
            # uses a close action; the floating weapon alone can strike at 60 ft.
            turns=[[spectral(rank,tick=i>0),*fallback] for i in range(n)]
            add("灵体武器＋本人无位动作",turns,5 if near else 60,
                f"附赠支付{rank}环并专注，立即作近战法术攻击；以后附赠再攻，无位主动作。",spend,conc=True)
            if len(pool)>=2:
                # Reserve both slots, once per fight (and both fights if n=3).
                # A *later* BA attacks with the already cast weapon, so casting
                # a slotted action on this turn complies with the one-slot rule.
                for sw,body in sorted(set(((rank,pool[1]),(pool[1],rank)))):
                    if sw<2:continue
                    action=_leveled_action(level,body,near)
                    seq=[[action,spectral(sw,tick=True)]]+[[*fallback,spectral(sw,tick=True)] for _ in range(1,n)]
                    add("已施灵体武器／当轮有位神术",seq,5 if near else 60,
                        f"预警后先付{sw}环，无须提前攻击本次目标；首轮主动作另付{body}环，附赠只作原灵体武器的攻击。",spend,conc=True,warn=1)
            if war and level>=6:
                channels=_channel_pool(level,sustained or not spend)
                first=_leveled_action(level,rank,near)
                for guide in ([False,True] if channels>=2 else [False]):
                    seq=[[first,spectral(2,guided=guide)]]+[[*fallback,spectral(2,tick=True)] for _ in range(1,n)]
                    add("战神祝福／免专注二环灵体武器"+("／导引" if guide else ""),seq,5 if near else 60,
                        f"战神祝福付一次引导，附赠施基础二环而不花位和专注；动作付{rank}环。只有还有一次引导时才用导引打击。",spend)
            if level>=9:
                seq=[[*fallback,spectral(rank,True,war,tick=i>0)] for i in range(n)]
                add("既有圣居阵地／力场灵体武器",seq,5 if near else 60,
                    f"同一座已付资源的场地选择力场易伤；{rank}环附赠施法并专注，无位动作照常。",spend,"hallow_site",True)
            if level<10:continue
            if not near or sustained:
                rows=[[spectral(rank,True,war)]]
                rows += [[*fallback,spectral(rank,True,tick=True)] for _ in range(n-1)]
                add("神圣干预圣居／力场易伤·灵体武器",rows,5 if near else 60,
                    f"触及地点用魔法动作施圣居，选敌方类型力场易伤；同回合附赠支付{rank}环灵体武器，保留专注。"
                    +(" 战争领域首个失手可花导引打击。" if war else ""),spend,"intervention",True)
                if war:
                    channels=_channel_pool(level,sustained or not spend)
                    add("神圣干预圣居／战神祝福基础二环",[[spectral(2,True,channels>=2)]]+
                         [[*fallback,spectral(2,True,tick=True)] for _ in range(n-1)],5 if near else 60,
                         "干预为魔法动作；附赠用一次引导施二环免专注灵体武器。有第二次引导才可救一次失手。",spend,"intervention")
            if war and near:
                weapon=_war_weapon(level,True,2)
                rows=[[weapon,_divine_strike(level)]]
                rows += [[_war_weapon(level,False,2),_divine_strike(level)] for _ in range(n-1)]
                add("神圣干预圣居／挥砍易伤·战争祭司",rows,5,
                    "首轮魔法动作开圣居，另用战争祭司一次附赠长剑；以后用攻击动作。仅挥砍翻倍，光耀神圣打击每轮一次。"
                    "首击若失手可花引导神力。",spend,"intervention")
                # Melee witness independent of DI. The BA is the class feature
                # and requires no Attack action or preliminary Light weapon hit.
                damaging=_leveled_action(level,rank,True)
                add("致伤术／战争祭司＋神圣打击",[[damaging,_war_weapon(level,True),_divine_strike(level)]]+
                    [list(fallback) for _ in range(n-1)],5,
                    f"主动作{rank}环致伤术，附赠用战争祭司挥剑；导引救一次未中的武器，神圣打击只在这把剑命中时结算。",spend)
            # Pre-existing concentration on a slot-5+ summon, from the very
            # same retained pool. The independent spirit never enters a solo
            # one-turn burst, although it acts during each full sustained round.
            if sustained and rank>=5:
                pet=attack(dice(2,6),rank+2,pb+mod,count=rank//2,pet=True,damageType="radiant")
                vuln_pet=dict(pet,damageMultiplier=2)
                holy_actions=_matching(fallback,"radiant")
                seq=[[vuln_pet]]+[[*holy_actions,vuln_pet] for _ in range(1,n)]
                add("原专注保留／干预圣居＋天界魂灵",seq,5 if near else 60,
                    f"预警先付{rank}环天界召唤；另备500GP不消耗圣物。本人当轮用干预，复仇形态灵体在本人之后以自己的动作射光耀弓。",spend,"intervention",True,1)
                if war:
                    guide=_channel_pool(level,True)>=2
                    seq=[[spectral(2,guided=guide),vuln_pet]]+[[*holy_actions,spectral(2,tick=True),vuln_pet] for _ in range(1,n)]
                    add("原专注保留／干预圣居＋战神祝福＋天界魂灵",seq,5 if near else 60,
                      f"预先单独付{rank}环召唤，保持专注。干预选光耀易伤，附赠另付引导施二环免专注灵体武器，力场不翻倍。",spend,"intervention",True,1)
                if len(pool)>=2:
                    spell=pool[1]
                    action=_leveled_action(level,spell,near)
                    add("原专注保留／天界魂灵＋本人神术",[[action,pet]]+[[*fallback,pet] for _ in range(1,n)],5 if near else 60,
                        f"原{rank}环召唤仍在。关键回合另付{spell}环，本人和召唤物分别行动，不使用干预。",spend,conc=True,warn=1)
                    if spell>=2:
                        seq=[[spectral(spell,True,war)]]+[[*fallback,spectral(spell,True,tick=True)] for _ in range(1,n)]
                        add("改换原专注／干预圣居＋灵体武器",seq,5 if near else 60,
                            f"原召唤已经花{rank}环，改专注会失去魂灵后续行动；附赠只用剩下的{spell}环。",spend,"intervention",True,1)
    if level>=9 and near and (sustained or area):
        count=2 if area else 1
        for spend in (0,1):
            pool=budget(cls,level,True if sustained else not spend)
            if not pool or pool[0]<3:continue
            rank=pool[0]
            sg=save(dice(rank,8),dc,"wis",targets=count,castSpell="Spirit Guardians",
                    damageMultiplier=2,ongoingTick=True)
            # Standing site was paid and placed previously. One real slot now
            # funds guardians; mobile targets require a new deployment exposure.
            holy_actions=_matching(fallback,"radiant")
            turns=[[sg],[sg],[sg]] if area else [[sg],[sg,*holy_actions],[sg,*holy_actions]]
            add("既有圣居阵地／光耀灵体卫士",turns,15,
                f"既有固定阵地选光耀易伤。本人先付{rank}环并专注灵体卫士，按实际触及每敌每轮一次。"
                "范围分子只收光环。",spend,"hallow_site",True,occupied=1/3)
            if level>=10:
                warm=[list(t) for t in turns]
                if war and not area:
                    warm[0].extend([_war_weapon(level,True),_divine_strike(level,2)])
                add("预施灵体卫士／当轮干预圣居",warm,15,
                    f"预警先付{rank}环并专注灵体卫士；首轮干预开圣居后靠移动使区域进入敌人空间，三轮各一次。"
                    +(" 真实战争祭司与一次导引打击。" if war and not area else ""),spend,"intervention",True,1,2/3 if area else 1.)
                cold=[[],[sg],[sg]]
                if not area:cold[2].extend(holy_actions)
                if war and not area:cold[0].extend([_war_weapon(level,True),_divine_strike(level,2)])
                add("冷启动干预圣居／次轮灵体卫士",cold,15,
                    f"首轮动作开圣居；次轮付{rank}环施卫士，第二、三轮各跳一次光耀。两次主动作已支付。",
                    spend,"intervention",True,occupied=2/3 if area else 1.)
    if level>=9 and lane=="close_burst":
        for spend in (0,1):
            pool=budget(cls,level,not spend)
            if not pool or pool[0]<3:continue
            rank=pool[0]
            glow=save(dice(rank,8),dc,"wis",damageMultiplier=2,
                      castSpell="Spirit Guardians",damageType="radiant")
            row=[glow]
            if war:row.extend([_war_weapon(level,True),_divine_strike(level,2)])
            add("既有圣居阵地／光耀卫士首轮", [row],15,
                f"固定阵地已有光耀易伤；本人主动作付{rank}环施卫士，靠移动使发散范围进入目标空间。"
                "如有战争祭司，附赠挥剑的光耀神圣打击可翻倍，剑的挥砍照常。",spend,"hallow_site",True)
            if level>=10:
                warm=[dict(glow,ongoingTick=True)]
                if war:warm.extend([_war_weapon(level,True),_divine_strike(level,2)])
                add("预施灵体卫士／当轮干预圣居·移动触发", [warm],15,
                    f"预先付{rank}环，未提前给本次目标造成伤害；本回合动作干预圣居、用移动让光环进入敌人空间。"
                    "如有战争祭司还能付真正的附赠攻击。",spend,"intervention",True,1)
    if level>=10 and not near:
        count=3 if area else 1
        fire=save(dice(10,6),dc,"dex",targets=count,castSpell="Flame Strike")
        turns=[[fire]] if not sustained else [[fire],list(fallback),list(fallback)]
        add("神圣干预／免槽焰击术",turns,60,"消耗当天干预，动作施正常五环焰击术，无需提前准备或法术位。",tag="intervention")
    if level>=15 and not near and area:
        for spend in (0,1):
            pool=budget(cls,level,not spend)
            if not pool or pool[0]<8:continue
            solar=save(dice(12,6),dc,"con",targets=3,castSpell="Sunburst",damageType="radiant",damageMultiplier=2)
            add("既有圣居阵地／光耀阳炎爆",[[solar]],60,
                "同一固定场地选光耀易伤。三名敌人均在区内，八环主动作照常支付。",spend,"hallow_site")
    if level>=10:out.extend(_own_prayer(level,lane,war))
    return out


def _own_prayer(level,lane,war):
    """Same caster takes the prayer action. Their BA is still available."""
    if lane.endswith("aoe"):return []
    near=lane.startswith("close")
    n=3 if lane.endswith("sustained") else 1
    mod=primary(level)
    # This premise is depleted stock and an eligible recipient, not a new
    # free resource pool on every round. Channel Divinity recovers ONE use.
    fallback=_action(level,near)
    spark=save(dice(1+int(level>=7)+int(level>=13)+int(level>=18),8),
               8+mod+proficiency(level),"con",flat=mod,castSpellFeature="Divine Spark",damageType="radiant")
    out=[]
    def add(label,tr,reach,note):
        out.append(Route(label,tr,Access(spend=1),reach,
                   "本次干预用魔法动作施治疗祷言；牧师本人是30尺内至多五名受益者之一，今天尚未受益。"+note,
                   "神术",deploy="intervention"))
    if not near or n>1:
        pool=budget("Cleric",level,n>1)
        if pool and pool[0]>=2:
            rank=pool[0]
            rows=[[_spectral(level,rank)]]+[[*_action(level,near),_spectral(level,rank,tick=True)] for _ in range(n-1)]
            reach=5 if near else 60
            out.append(Route("自己治疗祷言／付位灵体武器",rows,Access(spend=1),reach,
                        f"主动作干预治疗祷言，不花法术位。另付{rank}环、附赠和本人专注施灵体武器；只算本人合法攻击，治疗及他人恢复另列。",
                        "神术",conc=True,deploy="intervention"))
    if not near and n>1:
        add("自己治疗祷言／神圣火花", [[],[spark],list(fallback)],30,
            "祷言后恢复一个已耗引导；下一魔法动作用神圣火花，不能在已用于祷言的动作中再用火花。")
    if not war:return out
    if near:
        swing=_war_weapon(level,guided=True)
        first=[swing,_divine_strike(level)]
        # Guided Strike spends the single replenished channel. Further BA
        # attacks use the replenished War Priest pool, not a second channel.
        extra=_war_weapon(level)
        later=[_leveled_action(level,1,True),extra,_divine_strike(level)]
        add("自己治疗祷言／当轮战争祭司", [first]+[list(later) for _ in range(n-1)],5,
            "恢复已耗尽的战争祭司（感知次）及一份引导；同轮附赠挥剑，并可用这一份导引改一次失手。后续各用一环致伤术和一份战争祭司。")
    else:
        # War God's Blessing consumes precisely the channel just recovered.
        e=_spectral(level,2)
        add("自己治疗祷言／战神祝福灵体武器",[[e]]+
            [[*_action(level,False),_spectral(level,2,tick=True)] for _ in range(n-1)],60,
            "恢复的一次引导用于当轮附赠的基础二环免专注灵体武器，无第二份导引可用。")
    return out


@dataclass
class PrayerResult:
    before: list
    after: list
    restocked: int
    extra_uses: int


def cleric_recovery(level,spent_channels,spent_war_priest=0,*,eligible=True):
    """The distinct short-rest recovery clauses. Neither pool can exceed its cap."""
    if not 0<=spent_channels<=_channel_pool(level,False):
        raise ValueError("spent channels exceed the cleric's pool")
    if not 0<=spent_war_priest<=primary(level):
        raise ValueError("spent War Priest charges exceed the Wisdom modifier")
    return (min(1,spent_channels),spent_war_priest) if eligible else (0,0)


def prayer_witness(cls,level,lane,*,spent=None,turns_left=3,already_blessed=False,
                   safe_minutes=0,ordinary_prepared=True,ordinary_slot=True,new_initiative=False,
                   class_recovery_ready=False):
    """Paired remaining turns, before/after ONE real receipt of the short-rest benefit.

    turns_left is the recipient's real turns after the cleric acts. This can be
    zero when the target already acted and the fight ends this round.
    """
    from ..model import slots
    if not 10<=level<=20:raise ValueError("same-tier intervention witness requires level 10–20")
    if not 0<=turns_left<=3:raise ValueError("turns_left must be between zero and three")
    near=lane.startswith("close");area=lane.endswith("aoe")
    if cls in ("Fighter","EldritchKnight"):capacity=1+int(level>=17)
    elif cls=="Monk":capacity=level
    elif cls=="Warlock":capacity=len(slots("Warlock",level))
    else:raise ValueError(cls)
    spent=capacity if spent is None else spent
    if not 0<=spent<=capacity:raise ValueError("spent must be inside the actual pool")
    available=capacity-spent
    if safe_minutes>=60 or (safe_minutes>=10 and ordinary_prepared and ordinary_slot and not already_blessed):
        available=capacity
    if cls=="Monk" and new_initiative:
        if class_recovery_ready:available=capacity
        elif level>=15:available=max(4,available)
    if cls=="Warlock" and safe_minutes>=1 and class_recovery_ready:
        available=min(capacity,available+(capacity if level>=20 else (capacity+1)//2))
    after=available if already_blessed else capacity
    mod,pb=primary(level),proficiency(level)
    def sequence(charge):
        if area and cls!="Warlock":return [[] for _ in range(max(1,turns_left))]
        turns=[]
        for i in range(turns_left):
            can=i<charge
            if cls in ("Fighter","EldritchKnight"):
                cnt=1+(level>=5)+(level>=11)+(level>=20)
                shot=attack(dice(1,10 if near else 8,3 if near else 1),mod+pb,
                         mod+pb+(0 if near else 2),weapon="main",studied=level>=13,
                         graze=mod if near else 0,count=cnt*(1+int(can)))
                tr=[shot]
            elif cls=="Monk":
                ability=mod+2*int(level==20)
                die=(6,8,10,12)[cantrip(level)-1]
                if near:
                    # Ordinary BA Unarmed Strike remains even with no Focus.
                    strikes=2+(3 if level>=10 else 2) if can else 3
                    tr=[attack(dice(1,die),ability,ability+pb,count=strikes,weapon="unarmed")]
                else:
                    tr=[attack(dice(1,6),ability,ability+pb,count=2,weapon="main")]
            elif can:
                if near:
                    tr=[save(dice(6,6),8+mod+pb,"str",targets=2 if area else 1,
                             castSpell="Arms of Hadar")]
                else:
                    tr=[save(dice(8,6),8+mod+pb,"int",targets=3 if area else 1,
                             castSpell="Synaptic Static")]
            elif area:
                tr=([save(dice(cantrip(level),6),8+mod+pb,"con",half=False,targets=2,
                          castSpell="Thunderclap")] if near else [])
            elif near:
                tr=[attack(dice(1,8),mod,mod+pb,count=1+int(level>=5)+int(level>=12),
                           weapon="main")]
            else:
                tr=[attack(dice(1,10),mod,mod+pb,count=cantrip(level),cantrip=True,
                           castSpell="Eldritch Blast")]
            turns.append(tr)
        return turns or [[]]
    extra=max(0,min(after,turns_left)-min(available,turns_left))
    if cls=="Monk" and not near or area and cls!="Warlock":extra=0
    return PrayerResult(sequence(available),sequence(after),after-available,extra)


def prayer_routes(cls,level,lane,spec):
    if level<10 or cls not in ("Fighter","EldritchKnight","Monk","Warlock"):return []
    near=lane.startswith("close");area=lane.endswith("aoe")
    if area and cls!="Warlock" or cls=="Monk" and not near:return []
    n=3 if lane.endswith("sustained") else 1
    result=prayer_witness(cls,level,lane,turns_left=n)
    reach=5 if near else 120 if cls=="Warlock" else 150
    if near and cls=="Warlock":reach=10
    kind={"Fighter":"如潮","EldritchKnight":"如潮","Monk":"疾风连击","Warlock":"五环契约位"}[cls]
    return [Route("队友干预治疗祷言／"+kind,result.after,Access(1,allies=1),reach,
        "资源已耗尽，在30尺内得到一天一次的祷言。此时没有十分钟安全窗口、正常短休或等效的个人恢复。"
        f"牧师付干预与自己的魔法动作；受益者尚有{n}个自己的回合，最多实际多用{result.extra_uses}次。"
        "战士每回合最多一次如潮。武僧普通附赠徒手仍属于基线。魔契师只恢复契约位，玄奥秘法不恢复。"
        "已满、已经受益或没有余下回合，额外资源带来的HP为零。","武器" if cls!="Warlock" else "施法",deploy="prayer")]
