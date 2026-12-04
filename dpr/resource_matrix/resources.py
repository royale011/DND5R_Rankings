"""Item, pre-warning and dedicated support alternatives; no borrowed DPR."""
from dataclasses import replace
from .model import Access, Route, attack, dice, primary, proficiency, repeated, save, tier
from .weapon_items import physical_weapon_items


def equipment_routes(cls,lv,lane,selected):
    near=lane.startswith("close")
    aoe=lane.endswith("aoe")
    sus=lane.endswith("sustained")
    t=tier(lv)
    out=[]
    def item(name,turns,reach,ledger,access,kit="独立物品",**kw):
        if near==(reach<=15):
            out.append(Route(name,turns,access,reach,ledger,kit,**kw))
    def once(seq,base=None):
        return [seq,list(base or []),list(base or [])] if sus else [seq]

    if not near:
        # These are item-delivered, not granted by a class spell list. A replicated
        # necklace at artificer 14+ belongs to the class commodity budget.
        area_count=3 if aoe else 1
        bolt=save(dice(4,6),13,"dex",targets=area_count)
        item("闪电标枪",once([bolt]),120,"一日一次。放弃投掷攻击，线内各目标各自豁免。",
             Access(1,gear=1))
        if t>=2 or cls=="Artificer" and lv>=14:
            gear=0 if cls=="Artificer" and lv>=14 else 1
            bead=save(dice(8,6),15,"dex",targets=area_count)
            dump=save(dice(11,6),15,"dex",targets=area_count)
            item("火球项链·单珠",repeated([bead]) if sus else [[bead]],60,
                 "每回合魔法动作一珠。持续两场仅能保证四颗，改按2+2珠。"
                 if sus else "魔法动作掷一珠，DC15。",Access(1,gear=gear))
            if sus:
                out[-1].turns=[[bead],[bead],[]]
            else:
                item("火球项链·整串四珠",[[dump]],60,"以保证的最少四珠齐投，11d6。耗尽一件物品。",
                     Access(1,gear=gear))
            if cls=="Artificer" and lv>=14:
                if not sus:
                    # One homunculus and one owner, two distinct item activations.
                    # One necklace cannot be in two hands simultaneously. SSI
                    # (Faerie Fire is non-damaging) is not a second necklace.
                    owner=save(dice(4,6),8+proficiency(lv)+primary(lv),"dex",half=False,targets=area_count)
                    if aoe:
                        item("仆从四珠＋主人酸液飞溅",[[dump,dict(owner,dice=dice(1+sum(lv>=x for x in (5,11,17)),6))]],60,
                             "仆从独用自制项链，主人施放动作戏法。",Access(1))
        if t>=3:
            cone=save(dice(8,6),16,"dex",targets=area_count)
            item("觉醒龙怒武器·锥形吐息",once([cone]),30,"极珍稀，武器动作，30尺锥，每日一次。",Access(1,gear=1))
        blast=save(dice(12,6),18,"dex",targets=area_count)
        item("升华龙怒武器·吐息",once([blast]),60,"传奇龙怒武器，一次动作60尺锥形，每日一次。",Access(1,gear=2))
        comet=save(dice(30,10),20,"dex",targets=area_count)
        item("彗星卷轴",once([comet]),5280,"单次消耗，户外可见落点；将目标放在500尺爆区边缘，施术者、队友与保护对象必须在外。",
             Access(1,gear=2,special=1))
        if cls in ("Sorcerer","Warlock","Wizard"):
            broken=save([],17,"dex",targets=area_count,flat=300)
            item("折断满充能大法师之杖",once([broken]),30,"50充能×6。施术者50%放逐，否则自受800原力；本场此后退出。",
                 Access(1,gear=2,special=2))
    if near and (aoe or not sus):
        stored=save(dice(6,8),19,"wis",targets=2 if aoe else 1)
        item("储法戒指·五环林地卫士",[[stored]],10,
             "另一位施法者此前把五环咒唤林地卫士（DC19）存入戒指；本人动作施展、专注并移动触发。",
             Access(1,gear=2,special=1),conc=True)
    for r in selected:
        identified=physical_weapon_items(cls,lv,lane,r)
        if identified is not None:
            out.extend(identified)
            continue
        # Only pick coherent weapon or spell itineraries. Gear cannot attach to
        # natural claw attacks, a summon, an unarmed monk flurry, or a second weapon.
        hasweapon=any(e.get("weapon")=="main" for tr in r.turns for e in tr)
        thrown=not near and r.reach<=30 and r.loadout in ("双持","投掷","匕首／徒手")
        if not hasweapon or thrown or r.loadout in ("自制加速","祝福武器"):
            continue
        old= (1+int(lv>=10) if cls=="Artificer" and not near and lv>=2 else
              1 if cls=="Warlock" and lv>=3 and r.loadout in ("契刃","弓","长柄/重武器") else 0)
        for gear in (1,2):
            # Enchantment, rider and tattoo are applied to the named primary weapon.
            # The offhand is mundane; this also avoids attuning two copies of an item.
            bonus=(1 if t==1 else 0 if t==2 else 2 if t==3 else 3) if gear==1 else 3
            more=(0 if t==1 else 2 if t<=3 else 3) if gear==1 else 3
            if t==2 and not near and gear==1:
                # 2024 Flame Tongue is any melee weapon; archers take a +2 bow.
                bonus,more=2,0
            family=("+1武器","焰舌" if near else "+2弓弩","觉醒龙怒武器","升华龙怒武器")[t-1] if gear==1 else "升华龙怒武器＋血怒刺青"
            for vorpal in ([False,True] if gear==2 and near and r.loadout in ("长柄/重武器","契刃","双持") else [False]):
                kit="斩首武器＋血怒刺青" if vorpal else family
                def enhance(e):
                    if e.get("weapon")!="main" or e.get("deployedActor") or ((e.get("selfForm") or e.get("ownerForm")) and r.loadout.split("·")[0]!="本人武器"):
                        return dict(e,tattoo=True) if gear==2 and e.get("weapon")=="off" else e
                    # 2024 Flame Tongue requires a BA to ignite. In cold start
                    # use a +2 weapon instead of stacking ignition with class BAs.
                    addbonus=bonus-old
                    return dict(e,bonus=e["bonus"]+addbonus,flat=e["flat"]+addbonus,
                                dice=e["dice"]+([] if vorpal else dice(more,6)),
                                nat=30 if vorpal else (5 if more>=2 and not (gear==1 and t==2) else 0),
                                vorpal=vorpal,tattoo=True if gear==2 else False)
                if gear==1 and t==2 and near:
                    bonus,more,kit=2,0,"+2武器"
                turns=[[enhance(e) for e in turn] for turn in r.turns]
                out.append(r.variant(name=r.name+"／"+kit,turns=turns,access=replace(r.access,gear=gear),
                    ledger=r.ledger+" 指定主手获得物品加值；刺青每个武器命中最多1充能，全场10。",loadout=r.loadout+"·"+kit))
                if gear==2 and not near and not aoe and r.loadout in ("弓","弩","轻弩／短弓"):
                    slayer=[[dict(e,link=save(dice(6,10),17,"con")) if e.get("weapon")=="main" else e for e in tr] for tr in turns]
                    out.append(r.variant(name=r.name+"／"+kit+"＋杀戮弹药",turns=slayer,
                        access=replace(r.access,gear=2,special=1),ledger=r.ledger+" 预先取得正确生物类型的弹药，按每轮一次触发核算；DC17体质，成功减半。",loadout=r.loadout+"·"+kit))
                if gear==2 and near and not aoe and not r.conc and cls!="Barbarian":
                    # Item used exclusively as 8th-level CME plug-in. Never retroactively
                    # put the rider on attacks in the setup round. Up to 3 attunements.
                    boosted=[[dict(e,dice=e["dice"]+dice(6,8)) if e["kind"]=="attack" and not e.get("pet") else e
                              for e in turn] for turn in turns]
                    for warned in (False,True):
                        if not warned and not sus and not (cls=="Fighter" and lv>=2): continue
                        if not warned:
                            # Use the ordinary Action for the spell; Fighter's additional
                            # Action can Attack but cannot take Magic. Never double surge.
                            opening=[]
                            if cls=="Fighter" and lv>=2 and (not sus or lv>=17):
                                attacks=1+sum(lv>=j for j in (5,11,20))
                                opening=boosted[0][:attacks]
                            seq=[opening,*boosted[1:]]
                        else:seq=boosted
                        out.append(r.variant(name=r.name+"／八环微元素插件＋"+kit+("（预警）" if warned else "（冷启）"),
                            turns=seq,access=replace(r.access,gear=2,special=int(warned)),conc=True,
                            ledger="另同调八环魔咒武器，握持施法后换主手，专注10分钟。"+("预警时花动作。 " if warned else "首轮动作已扣除。 ")+r.ledger,
                            loadout=r.loadout+"·插件／"+kit))
                        if warned and r.loadout=="长柄/重武器" and cls in ("Fighter","Paladin"):
                            delta=7-primary(lv)
                            giant=[]
                            for tr in seq:
                                row=[]
                                for e in tr:
                                    if e.get("weapon")!="main" or e.get("deployedActor") or ((e.get("selfForm") or e.get("ownerForm")) and r.loadout.split("·")[0]!="本人武器"):row.append(e);continue
                                    base=e["dice"][0]
                                    row.append(dict(e,dice=e["dice"]+dice(2*base[0],base[1],base[2] if len(base)>2 else 1),
                                                    bonus=e["bonus"]+delta,flat=e["flat"]+delta))
                                giant.append(row)
                            full=out[-1]
                            out.append(full.variant(name=full.name+"＋巨化药水",turns=giant,
                                ledger=full.ledger+" 另饮24小时巨化药水，力量25，武器本骰三倍。"))
                if gear==2 and not aoe and (r.loadout in ("长柄/重武器","弓","弩","契刃","刺剑","双持")):
                    # A long-duration potion enlarges the weapon's own base dice.
                    # Only those base dice are tripled. Do not triple the magic rider.
                    enlarged=[]
                    for row in turns:
                        turn=[]
                        for e in row:
                            if e.get("weapon")!="main" or e.get("deployedActor") or ((e.get("selfForm") or e.get("ownerForm")) and r.loadout.split("·")[0]!="本人武器"):turn.append(e);continue
                            first=e["dice"][0]
                            plus=dice(2*first[0],first[1],first[2] if len(first)>2 else 1)
                            strength=(r.loadout in ("长柄/重武器","双持") and near and cls in ("Fighter","Barbarian","Paladin"))
                            delta=max(0,7-(7 if cls=="Barbarian" and lv==20 else primary(lv))) if strength else 0
                            turn.append(dict(e,dice=e["dice"]+plus,bonus=e["bonus"]+delta,flat=e["flat"]+delta))
                        enlarged.append(turn)
                    out.append(r.variant(name=r.name+"／"+kit+"＋巨化药水",turns=enlarged,
                        access=replace(r.access,gear=2,special=1),ledger=r.ledger+" 24小时巨化药水，需容纳巨型体型；只翻三倍武器本骰。",loadout=r.loadout+"·"+kit))
    return out


def assistance(cls,lv,lane,r):
    """Buff-only assistants. Their normal turns deal no credited direct damage."""
    if lane.endswith("aoe") or r.access.allies or r.loadout in ("独立物品","形态","本职形态"):return []
    if r.loadout.split("·")[0]!="本人武器" and any(e.get("selfForm") or e.get("ownerForm") for t in r.turns for e in t):
        return []  # a humanoid backup weapon cannot be installed in this body
    if lv<5:return []
    near=lane.startswith("close")
    thrown=not near and r.reach<=30 and (r.loadout.startswith(("双持","投掷","匕首")))
    already_hasted=r.loadout=="自制加速" or any(e.get("selfHasted") for t in r.turns for e in t)
    physical=primary(lv) if cls in ("Barbarian","Fighter","Monk","Paladin","Ranger","Rogue") else 2
    fallback=attack(dice(1,6 if near else 8),physical,proficiency(lv)+physical,weapon="main")
    all_events=[e for tr in r.turns for e in tr]
    # A plain weapon attack retains weapon properties and on-hit riders but not
    # True Strike/BB/Sneak already used. A first-hit rider may only trigger once.
    main=next((e for e in all_events if e.get("weapon")=="main" and not e.get("cantrip")),None)
    if main:
        swift=dict(main,count=1)
        swift.pop("shiningDice",None)
        for key in ("link","burn","triggerOnly","whenCrit","hewDice","first"):
            swift.pop(key,None)
    else:
        swift=dict(fallback,dice=fallback["dice"]+dice(6,8)) if r.conc and "插件" in r.name else fallback
    tagged=any(e.get("weapon")=="main" for e in all_events)
    # A character and an ally may concentrate on Holy Weapon at the same time
    # only for distinct physical weapons. Choose one fixed ally target per plan.
    own_holy=any(e.get("ownHolyWeapon") for e in all_events)
    holy_objects=cls=="Paladin" and (own_holy or any(e.get("weaponObject") for e in all_events))
    if holy_objects:
        from .subclasses.paladin_weapons import holy_targets, object_label, weapon_object
    planned=any(e.get("paladinWeaponRound") for e in all_events)
    def planned_haste(turn):
        by_face={}
        for e in turn:
            face=e.get("tableFace",0)
            if face in by_face:continue
            actual=(e if e.get("weapon")=="main" and not e.get("cantrip")
                    and not e.get("deployedActor") else e.get("paladinHasteTemplate"))
            if actual is None:continue
            shot=dict(actual,count=1,actionEconomy="attack")
            for key in ("first","onceBonus","paladinSmiteRank","shiningDice","burn","link","triggerOnly",
                        "whenCrit","hewDice","paladinHasteTemplate","paladinWeaponRound"):
                shot.pop(key,None)
            if shot.pop("paladinReactionGuarantee",False):shot.pop("rollFloor",None)
            if shot.pop("paladinRestrains",False):shot.pop("topple",None)
            if str(shot.get("weaponObject","")).startswith("throw:") and not shot.get("returningWeapon"):
                # The preceding unrecovered projectile is no longer in hand.
                # Haste permits one new attack, it does not duplicate that object.
                shot["weaponObject"]="throw:extra"
                if shot.pop("ownHolyWeapon",False):
                    pack=list(shot["dice"]);pack.remove([2,8,1]);shot["dice"]=pack
            for key in ("tableKey","tableSides","tableFace"):
                if key in e:shot[key]=e[key]
            by_face[face]=shot
        return list(by_face.values()) or [swift]
    result=[]
    for speed,holy in ((True,False),(False,True),(True,True)):
        if speed and already_hasted:continue
        if holy and (lv<9 or not tagged or thrown and not holy_objects):continue
        hands=("main",)
        if holy and holy_objects:
            hands=tuple(h for h in holy_targets(r) if any(weapon_object(e)==h and not e.get("ownHolyWeapon")
                       and not e.get("pet") and not e.get("deployedActor") for e in all_events))
        for hand in hands:
            seq=[]
            for i,tr in enumerate(r.turns):
                row=list(tr)
                if speed:
                    row.extend(planned_haste(tr) if planned else [swift])
                if holy:
                    row=[dict(e,dice=e["dice"]+dice(2,8)) if (weapon_object(e) if holy_objects else e.get("weapon"))==hand
                         and not e.get("ownHolyWeapon") and (not holy_objects or not any(e.get(flag) for flag in
                         ("pet","deployedActor","simulacrumActor","classCompanion"))) else e for e in row]
                seq.append(row)
            tag="＋".join(name for flag,name in ((speed,"队友加速"),(holy,"队友神圣武器")) if flag)
            if holy and holy_objects and (own_holy or hand!="main"):tag+="（"+object_label(hand)+"）"
            result.append(r.variant(name=r.name+"／"+tag,turns=seq,access=replace(r.access,allies=int(speed)+int(holy)),
                ledger=r.ledger+" "+tag+"；各一名队友先手支付3／5环位并独立专注。"))
            if lv>=17:
                aided=[[dict(e,edge=True) if e["kind"]=="attack" and not e.get("pet") else e for e in tr] for tr in seq]
                result.append(result[-1].variant(name=result[-1].name+"＋预警术",turns=aided,
                    access=replace(result[-1].access,gear=2,special=1),ledger=result[-1].ledger+" 队友预先再付九环预警术，无须额外专注。"))
    return result
