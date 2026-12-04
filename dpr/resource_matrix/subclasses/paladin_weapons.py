"""Spell/action budgets on one actual 2024 Paladin weapon loadout."""
from dataclasses import replace
from functools import lru_cache
from math import ceil

from ..model import dice, proficiency, read, slots


@lru_cache(None)
def channel_uses(level):
    cls=next(c for c in read("class/class-paladin.json")["class"] if c["source"]=="XPHB")
    table=next(g for g in cls["classTableGroups"] if "Channel Divinity" in g.get("colLabels",[]))
    return table["rows"][level-1][table["colLabels"].index("Channel Divinity")]


def bare(r):
    """Only the underlying physical sequence; spell reservations are rebuilt below."""
    return (not any((r.conc,r.access.spend,r.access.build,r.access.gear,r.access.allies,r.access.special))
            and r.loadout in ("双持","长柄/重武器","单手盾","弓","弩","投掷")
            and not any(tag in r.name for tag in ("神恩","至圣斩","魂灵环绕","闪耀","微元素","猎人印记","神圣武器","事前","复仇","仇敌","火巨灵","土巨灵"))
            and all(e.get("weapon") and e["kind"]=="attack" and not e.get("pet") for t in r.turns for e in t))


def without_bonus(turn,route):
    """Nick still belongs to the Attack action. Remove only an actual bonus attack."""
    if any("actionEconomy" in e or "lightAttack" in e for e in turn):
        return [e for e in turn if e.get("actionEconomy")!="bonus"]
    # Compatibly read the original v2.1 weapon records.
    if route.loadout=="双持" and sum(e.get("weapon")=="off" for e in turn)>1:return turn[:-1]
    if route.loadout=="长柄/重武器" and turn and (turn[-1].get("whenCrit") or turn[-1]["dice"][0][1]==4):
        return turn[:-1]
    return list(turn)


def _take(stock,minimum,highest=False):
    eligible=[v for v in stock if v>=minimum]
    if not eligible:return 0
    rank=max(eligible) if highest else min(eligible)
    stock.remove(rank)
    return rank


def _melee_weapon(r):
    # A thrown handaxe is a Melee weapon, unlike an arrow or a crossbow bolt.
    return r.loadout not in ("弓","弩")


def _days(level,sustain,spend,one_fight,free_divine_smite=True):
    day=slots("Paladin",level)
    free=free_divine_smite and level>=2
    if one_fight or spend and not sustain:return [(list(day),free)]
    # Split actual slots, not damage. Each fight has a fresh target with its
    # own HP cap. The daily free level-1 Divine Smite is assigned to one fight.
    return [(list(day[::2]),free),(list(day[1::2]),False)]


def _mix(first,second):
    if first==second:return first
    return [[*(dict(e,tableKey="圣武士两战资源",tableSides=2,tableFace=1) for e in left),
             *(dict(e,tableKey="圣武士两战资源",tableSides=2,tableFace=2) for e in right)]
            for left,right in zip(first,second)]


def _normal_melee_throw(r):
    return r.loadout in ("双持","投掷","单手盾") and r.reach>15 and not any(
        e.get("returningWeapon") for t in r.turns for e in t)


@lru_cache(None)
def _ebon_grants():
    from .resources import hero_spells
    from ..spells import NAMES
    common={s.lower() for s in hero_spells("Death Knight")}
    translations={en.lower():cn for en,cn in NAMES.items()}
    grants={}
    table=read("class/class-deathknight.json")["subclass"][0]["additionalSpells"]
    for group in table:
        for row in group["prepared"].values():
            for entry in row:
                en=entry.split("|")[0].lower()
                if en not in common:grants.setdefault(en,set()).add(group["name"].lower())
    return tuple((en,translations.get(en),frozenset(allowed)) for en,allowed in grants.items())


def ebon_runes(route):
    """Rune-specific physical features; choose only one rune at a given level.

    The ordinary Death Knight spell list remains available in every rune. A
    same spell separately on that list isn't restricted just because one rune
    also grants it. A caller selecting a fixed rune can intersect this result.
    """
    all_runes=frozenset(("blood","frost","unholy"))
    name=route.name
    if any(s in name for s in ("冰霜轻武器符文","冰霜符文打击","冰霜符文掌控")):return frozenset(("frost",))
    if "邪恶重武器符文" in name:return frozenset(("unholy",))
    spells={e["castSpell"].lower() for t in route.turns for e in t if e.get("castSpell")}
    result=set(all_runes)
    for en,cn,allowed in _ebon_grants():
        if en in spells or en in name.lower() or cn and cn in name:
            result.intersection_update(allowed)
    return frozenset(result)


def weapon_object(event):
    """The physical item being swung, independent of the hand currently holding it."""
    if event.get("weaponObject"):return event["weaponObject"]
    if event.get("weapon")=="main":return "main"
    if event.get("weapon")!="off":return ""
    if event.get("lightAttack")=="nick":return "nick"
    first=event.get("dice",())
    if event.get("actionEconomy")=="bonus" and first and first[0][:2]==[1,8]:return "rapier"
    if event.get("actionEconomy")=="bonus" and event.get("mastery")=="vex":return "off_vex"
    return "nick"


def object_label(obj):
    if obj.startswith("throw:"):
        fields=obj.split(":")[1:]
        return "投掷实物"+"-".join(fields)
    return {"main":"主武器","nick":"迅击武器","rapier":"另换刺剑","off_vex":"另换轻武器"}.get(obj,obj)


def _physical_route(route):
    if not _normal_melee_throw(route):return route
    if all(e.get("weaponObject") for t in route.turns for e in t if e.get("weapon")):return route
    turns=[]
    for round_no,turn in enumerate(route.turns,1):
        tr=[]
        for e in turn:
            if not e.get("weapon"):
                tr.append(e);continue
            for _ in range(e.get("count",1)):
                tr.append(dict(e,count=1,weaponObject=f"throw:{round_no}:{len(tr)+1}"))
        turns.append(tr)
    return route.variant(turns=turns)


def holy_targets(route):
    shots=[e for tr in route.turns for e in tr if e.get("weapon") in ("main","off")
           and not any(e.get(k) for k in ("pet","deployedActor","simulacrumActor","classCompanion"))]
    if _normal_melee_throw(route):
        # A projectile available in the opening loadout; further projectiles
        # are physically different. Do not branch once per item in the belt.
        return tuple(dict.fromkeys(next((weapon_object(e) for e in shots if e["weapon"]==hand),"")
                     for hand in ("main","off") if any(e["weapon"]==hand for e in shots)))
    return tuple(dict.fromkeys(weapon_object(e) for e in shots))


def _stance_turn(turn,kind,rank,favor,hand,route,thrown_used):
    out=[]
    for e in turn:
        h=dict(e);pack=list(h["dice"]);w=h.get("weapon")
        if favor:pack+=dice(1,4)
        if kind=="猎人印记":pack+=dice(1,6)
        if kind=="魂灵环绕":pack+=dice((rank-1)//2,8)
        if kind=="咒唤微元素群":pack+=dice(rank-2,8)
        if kind=="神圣武器" and weapon_object(h)==hand:
            # A nonreturning projectile leaves the hand after the first actual
            # throw, even on a miss. The next handaxe is a different object.
            if not _normal_melee_throw(route) or not thrown_used:
                if _normal_melee_throw(route) and h.get("count",1)>1:
                    first=dict(h,count=1,dice=pack+dice(2,8),ownHolyWeapon=True)
                    out.append(first);out.append(dict(h,count=h["count"]-1,dice=pack))
                    thrown_used=True;continue
                pack+=dice(2,8);h["ownHolyWeapon"]=True
                if _normal_melee_throw(route):thrown_used=True
        h["dice"]=pack;out.append(h)
    return out,thrown_used


MINIMUM={"神恩":1,"猎人印记":1,"魂灵环绕":3,"神圣武器":5,"咒唤微元素群":4}


def _fight(level,r,kind,follow,pre,hand,pool,free_smite):
    slot=0
    if kind in MINIMUM:
        slot=_take(pool,MINIMUM[kind],highest=kind in ("魂灵环绕","咒唤微元素群"))
    active=False;favor=False;used=False
    if pre and slot:
        if kind=="神恩":favor=True
        else:active=True
    turns=[]
    for i,orig in enumerate(r.turns):
        actions=list(orig);bonus_available=True
        if i==0 and slot and not pre:
            if kind=="咒唤微元素群":
                # The cast occupies the Attack action. Without an Attack action
                # there is no Nick, Hew, PAM or Dual Wielder BA attack.
                actions=[]
            else:
                actions=without_bonus(actions,r);bonus_available=False
            if kind=="神恩":favor=True
            else:active=True
        if follow=="神恩" and bonus_available and not favor and (i>0 or pre):
            if _take(pool,1):
                favor=True;bonus_available=False
                actions=without_bonus(actions,r)
        # A smite is cast *after* a hit. A d4 end or Dual Wielder strike already
        # paid with the BA cannot itself trigger the slotted BA spell that turn.
        smite=0
        if follow=="至圣斩" and actions and bonus_available and _melee_weapon(r):
            if pool and max(pool)>1:smite=_take(pool,1,highest=True)
            elif free_smite:smite=1;free_smite=False
            else:smite=_take(pool,1)
            if smite:actions=without_bonus(actions,r)
        tr,used=_stance_turn(actions,kind if active else "",slot,favor,hand,r,used)
        if smite:
            tr=[dict(e,first=e.get("first",[])+dice(smite+1,8),paladinSmiteRank=smite) for e in tr]
        if tr:tr[0]=dict(tr[0],paladinWeaponRound=True)
        elif actions==[] and orig:
            # The main action was spent casting CME. A Haste action supplied
            # independently may still make one real weapon attack this turn.
            template=next((e for e in orig if e.get("weapon")=="main"),orig[0])
            chosen,_=_stance_turn([template],kind if active else "",slot,favor,hand,r,used)
            tr=[dict(kind="auto",dice=[],flat=0,paladinWeaponRound=True,paladinHasteTemplate=chosen[0])]
        turns.append(tr)
    return turns,slot


def spell_weapons(level,lane,base,kinds,*,one_fight=False,free_divine_smite=True):
    if lane.endswith("aoe"):return []
    sustain=lane.endswith("sustained");near=lane.startswith("close")
    answer=[];seen=set()
    for r in base:
        if not bare(r):continue
        r=_physical_route(r)
        for kind in kinds:
            if kind=="魂灵环绕" and not near or kind=="咒唤微元素群" and not near:continue
            if not kind and not _melee_weapon(r):continue
            if kind in MINIMUM and max(slots("Paladin",level),default=0)<MINIMUM[kind]:continue
            # Buffs to different physical weapons are alternative builds. A
            # ranged handaxe route does not possess an endless supply of the
            # same enchanted axe, so it gets at most its actual first throw.
            hands=holy_targets(r) if kind=="神圣武器" else ("main",)
            followups=("至圣斩",) if not kind else (
                ("", "至圣斩") if kind=="神恩" else ("","神恩","至圣斩"))
            for follow in followups:
                if follow=="至圣斩" and not _melee_weapon(r):continue
                for pre in ((False,True) if kind else (False,)):
                    if not sustain and follow and not pre and kind:continue
                    for hand in hands:
                        for spend in (0,1):
                            if follow=="至圣斩" and not spend:
                                # Regular sustain may budget its standing buff;
                                # turning additional slots into repeated smites
                                # belongs to the native-spend comparison.
                                continue
                            days=_days(level,sustain,spend,one_fight,free_divine_smite)
                            results=[_fight(level,r,kind,follow,pre,hand,stock,free) for stock,free in days]
                            if kind and not any(rank for _,rank in results):continue
                            seq=results[0][0] if len(results)==1 else _mix(results[0][0],results[1][0])
                            tag="·".join(k for k in (kind,follow) if k)
                            if kind=="神圣武器":tag+="（"+object_label(hand)+"）"
                            # Directly marking a visible quarry before combat is
                            # a stronger setup than buffing yourself unseen.
                            special=2 if pre and kind=="猎人印记" else int(pre)
                            access=replace(r.access,spend=spend,special=special)
                            marker=(repr(seq),access,r.reach,r.loadout)
                            if marker in seen:continue
                            seen.add(marker)
                            ranks="/".join(str(rank) for _,rank in results)
                            label=tag+("（预施）" if pre else "（冷启）")+"／"+r.name
                            note=(f"固定{r.loadout}。两场情形逐场分配真实法术位；{kind or '至圣斩'}启动位 {ranks}。"
                                  "附赠用于施法的回合保留攻击动作与Nick，不能再用柄击／双持客／劈斩。"
                                  "神恩无需专注。神圣武器须触及一把武器并专注，只给该武器的命中加2d8。")
                            answer.append(r.variant(name=label,turns=seq,access=access,
                                conc=kind not in ("","神恩"),ledger=note+" "+r.ledger))
    return answer


def core_weapon_buffs(level,lane,base,*,one_fight=False,free_divine_smite=True):
    return spell_weapons(level,lane,base,("","神恩","魂灵环绕","神圣武器"),one_fight=one_fight,
                         free_divine_smite=free_divine_smite)


def _groups(turn):
    faces=sorted({e.get("tableFace",0) for e in turn})
    return [[e for e in turn if e.get("tableFace",0)==face] for face in faces]


def _first_weapon(turn):
    return next((e for e in turn if e.get("weapon")=="main" and e["kind"]=="attack"
                 and not e.get("pet") and e.get("actionEconomy","attack")=="attack"),None)


def reaction_attack(route,turn,level):
    """The vowed creature attacks between owner turns. Use the equipped weapon."""
    out=[]
    for group in _groups(turn):
        e=_first_weapon(group)
        if not e:continue
        hit=dict(e,count=1,edge=True,triggerChance=.65,actionEconomy="reaction")
        # Heavy Weapon Mastery applies to an Attack action on the owner's turn.
        gwm=hit.get("gwmBonus",0)
        if not gwm and route.loadout=="长柄/重武器" and level>=4 and hit["flat"]>=proficiency(level)+3:
            gwm=proficiency(level)
        hit["flat"]-=gwm
        for key in ("first","onceBonus","shiningDice","burn","link","whenCrit","hewDice","gwmBonus",
                    "paladinSmiteRank","paladinWeaponRound","paladinHasteTemplate","topple"):
            hit.pop(key,None)
        out.append(hit)
    return out


def vengeance_haste(level,lane,base):
    if level<9 or not lane.endswith("sustained"):return []
    ans=[]
    for r in base:
        if not bare(r):continue
        reach=min(r.reach,30)
        for favor in (False,True):
            days=[]
            for pool,_ in _days(level,True,0,False):
                haste=_take(pool,3);has_favor=bool(_take(pool,1)) if favor and haste else False
                seq=[]
                for i,turn in enumerate(r.turns):
                    if not haste:seq.append(list(turn));continue
                    first=_first_weapon(turn)
                    if not first:seq.append(list(turn));continue
                    swift=dict(first,count=1,selfHasted=True)
                    if not i:
                        # This is itself an Attack action, so the vow can start
                        # here. Never cast Divine Favor on this same slotted turn.
                        row=[swift]
                    else:
                        row=without_bonus(turn,r) if has_favor and i==1 else list(turn)
                        if has_favor:
                            row=[dict(e,dice=e["dice"]+dice(1,4)) for e in row]
                            swift=dict(swift,dice=swift["dice"]+dice(1,4))
                        row.append(swift)
                    seq.append([dict(e,edge=True) for e in row])
                if level>=15 and lane.startswith("close"):
                    seq=[tr+(reaction_attack(r,tr,level) if i<2 else []) for i,tr in enumerate(seq)]
                days.append(seq)
            ans.append(r.variant(name="仇敌誓言／自施加速术"+("＋次轮神恩" if favor else "")+"／"+r.name,
                reach=reach,turns=_mix(*days),access=replace(r.access,spend=1),conc=True,
                ledger="首轮动作自施加速，额外动作只打一击并随攻击动作发誓。其后每轮加速也只多一击。"
                +"神恩若使用在次轮以新的一环位与附赠施放，额外攻击动作不会恢复柄击或双持客的附赠。"))
    return ans


def _add_once(e,rider):
    old=e.get("onceBonus",[])
    return dict(e,onceBonus=[*(old if isinstance(old,list) else [old]),rider])


def genie_smites(level,lane,base):
    if level<3 or lane.endswith("aoe"):return []
    out=[];three=lane.endswith("sustained")
    # With two fights and no short rest the lower half of the daily Channel
    # Divinity pool is guaranteed in both. Other encounter shares are already
    # used for the underlying smite slots; never add a second elemental effect.
    guaranteed=max(1,channel_uses(level)//2) if three else channel_uses(level)
    for r in base:
        if "至圣斩" not in r.name or not r.turns:continue
        if not any(e.get("paladinSmiteRank") or e.get("first") or e.get("shiningFollowupSpell")=="Divine Smite"
                   for turn in r.turns for e in turn):continue
        fire=[];earth=[];left=guaranteed
        for tr in r.turns:
            strikes=[e for e in tr if e["kind"]=="attack" and e.get("weapon") and
                     (e.get("paladinSmiteRank") or e.get("first") or e.get("shiningFollowupSpell")=="Divine Smite")]
            if not left or not strikes:
                fire.append(list(tr));earth.append(list(tr));continue
            left-=1
            f=[];d=[]
            for e in tr:
                eligible=e in strikes
                f.append(_add_once(e,dict(key="火巨灵之狂怒",dice=dice(2,4),crit=False)) if eligible else e)
                # The resolver already has a first-hit flag that lasts for the
                # current turn. Here it models restraint's immediate advantage;
                # it does not grant prone, extra damage or an automatic escape.
                d.append(dict(e,topple=True,proneAdv=True,paladinRestrains=True) if eligible else
                         dict(e,proneAdv=True) if e["kind"]=="attack" and e.get("weapon") else e)
            fire.append(f);earth.append(d)
        out.append(r.variant(name="火巨灵之狂怒／"+r.name,turns=fire,
                  ledger=r.ledger+" 至圣斩施展后另付一次引导，主目标另受2d4火焰；此独立效应不随武器重击加倍。"))
        out.append(r.variant(name="土巨灵之碾压／"+r.name,turns=earth,
                  ledger=r.ledger+" 至圣斩后花引导，无初始豁免。只收首个命中后本回合其余攻击的束缚优势。"
                  +"持续样本不预支目标下一回合是否成功挣脱产生的增量；同一引导不能同时加上火巨灵的伤害。"))
    return out


def genie_area(level,lane):
    """The two actual victims of Efreeti's Fury; the ranged group still contains three."""
    if level<3 or not lane.endswith("aoe"):return []
    from ..martial import weapon_routes
    near=lane.startswith("close");ans=[]
    physical=[r for r in weapon_routes("Paladin",level,lane.replace("aoe","burst")) if bare(r) and _melee_weapon(r)]
    for r in physical:
        if not near and "［长投］" in r.name:continue
        for spend in (0,1):
            seq=[]
            for pool,free in _days(level,False,spend,False):
                sr=_take(pool,1,highest=True) or int(free)
                if not sr:seq.append([]);continue
                shots=[]
                for src in without_bonus(r.turns[0],r):
                    if not src.get("weapon"):continue
                    # Stop as soon as a hit can legitimately cast the smite.
                    e=dict(src,first=dice(sr+1,8),link={"kind":"splash","dice":dice(2,4),"flat":0},
                           triggerOnly=True,graze=0,paladinSmiteRank=sr)
                    e=_add_once(e,dict(key="火巨灵之狂怒",dice=dice(2,4),crit=False))
                    if shots:e["ifMiss"]=True
                    shots.append(e)
                seq.append(shots)
            rows=[seq[0]] if len(seq)==1 else _mix([seq[0]],[seq[1]])
            outname="至圣斩／火巨灵之狂怒·两目标／"+r.name.replace("［近投］","")
            note="同一攻击动作尝试到首次命中。用附赠与法术位施至圣斩，另付引导，首目标、30尺内第二目标各受一次2d4，后续纯单体攻击不计。"
            if near:
                ans.append(r.variant(name=outname,access=replace(r.access,spend=spend),turns=rows,ledger=note))
            else:
                ans.append(r.variant(name=outname+"［近投］",access=replace(r.access,spend=spend),turns=rows,ledger=note))
                long=[[dict(e,longThrowDisadv=True) for e in t] for t in rows]
                ans.append(r.variant(name=outname+"［长投］",access=replace(r.access,spend=spend),
                       reach=60,turns=long,ledger=note+" 配对60尺长投使用劣势，仍为原构筑的近战投掷武器。"))
    return ans


def noble_scion(level,lane,base):
    if level!=20 or lane.endswith("aoe"):return []
    from ..model import targets
    ac=ceil(targets()[level,lane]["ac"])
    out=[]
    for r in base:
        if not bare(r):continue
        for pre in (False,True):
            turns=[]
            for i,tr in enumerate(r.turns):
                row=list(tr) if i or pre else without_bonus(tr,r)
                used=False;result=[]
                for e in row:
                    if not used and e.get("weapon") and not e.get("whenCrit"):
                        # Reserve this round's reaction for the first physical
                        # attack only. A forced success is not a natural 20.
                        # This preserves the exact normal critical probability,
                        # including when that first roll would have been a 1.
                        floor=min(e.get("crit",20)-1,max(2,ac-e["bonus"]))
                        result.append(dict(e,count=1,rollFloor=floor,paladinReactionGuarantee=True,paladinWeaponRound=True))
                        if e.get("count",1)>1:result.append(dict(e,count=e["count"]-1))
                        used=True
                    else:result.append(e)
                turns.append(result)
            out.append(r.variant(name="巨灵贵胄·次等祈愿"+("（预启）" if pre else "（冷启）")+"／"+r.name,
               access=replace(r.access,spend=1,special=int(pre)),turns=turns,
               ledger="附赠开启10分钟贵胄，预启则在计分前支付。本人每轮为第一个武器攻击保留反应，失手直接改成功；"
               "若该击本来命中，本证人保留反应且不重复修正后来攻击。本路线不再收元素叱喝。两战可用每日一次及另付一枚五环位。"))
    return out
