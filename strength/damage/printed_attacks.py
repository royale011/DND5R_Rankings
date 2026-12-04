"""Subclass Attack actions outside the core martial baseline, including their actual cantrip exchange."""
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch
from dpr.resource_matrix.model import Access,Route,attack,cantrip,dice,targets

FORGE="Artificer/Forge Adept/ExploringEberron24"
SYMBIOSIS="Druid/Circle of Symbiosis/SGEHPP"
HEROIC="Sorcerer/Heroic Sorcery/ValdaPlayerPack2"
ENTROPY="Druid/Circle of Entropy/GrimHollowPG24"
WOSE="Druid/Circle of the Old Ways/CrookedMoon24"
CUISINE="Bard/College of Cuisine/HelianasGuidetoMonsterHunting"
BIOMANCY="Wizard/School of Biomancy/HelianasGuidetoMonsterHunting"
KEYS={FORGE:3,SYMBIOSIS:6,HEROIC:3,ENTROPY:3,WOSE:6,CUISINE:6,BIOMANCY:14}
OSTEOMANCY=frozenset(("Arm Cannon","Brittle Bone Throw","Calcified Memories","Displacing Maw","Dread Scarecrow","Forest of Dread",
                      "Fractured Shell","Maiden of Bones","Marrow Transplant","Osseous Impalement","Phalangeal Shot","Skeletal Tail"))

def spell_names(events):
    return {e.get("castSpell") for t in events for e in t if e.get("castSpell")}

def action_cantrip(s,name):
    src=s.spells.get(name,{})
    if src.get("level")!=0 or name not in s.cantrips:return False
    if s.key==HEROIC:
        from dpr.resource_matrix.model import spell_data
        if "Sorcerer" not in spell_data().get(name,({},()))[1]:return False
    return any(t.get("number")==1 and t.get("unit")=="action" for t in src.get("time",()))

def held_equipment(sheet,ports):
    if sheet.key!=CUISINE or sheet.printed_choice!="Slow Cooking":return ports
    two_hands={"shortbow","longbow","lightcrossbow","heavycrossbow","greatsword","maul","glaive","halberd","pike"}
    def free(r):
        return not any(e.get("kind")=="attack" and str(e.get("weaponType","")).replace(" ","").casefold() in two_hands and
                       not e.get("pet") and not e.get("simulacrumActor") for tr in r.turns for e in tr)
    return {lane:[r for r in rows if free(r)] for lane,rows in ports.items()}

def paths(s,lane,root):
    if s.key not in KEYS or s.lv<KEYS[s.key]:return []
    from extension_damage_weapons import attack_event,rider
    from extension_damage_spells import cantrip_events
    lv=s.lv;close=lane.startswith("close");area=lane.endswith("aoe");sust=lane.endswith("sustained");rounds=3 if sust else 1
    mod=s.stat;w=attack_event(s,close)
    if w is None:return []
    name,reach,hit=w;out=[]
    def offer(title,tr,distance,access=Access(),note="",kit="职业特性"):
        if (distance<=15)!=close:return
        out.append(Route(title,tr,access,distance,note or title,kit))
    if s.key==FORGE:
        if area:return []
        magic=1+int(lv>=9)+int(lv>=15)
        damage=dice(1,8)+(dice(1,6) if lv>=15 else [])
        base=attack(damage,mod("int")+magic,s.pb+mod("int")+magic,weapon="main",weaponType="longsword",weaponObject="main",
                 weaponAbilityMod=mod("int"),attackAbility="int",usesAbilityDamage=True,actionEconomy="attack",
                 printedMagicBaseline=magic,returningWeapon=True,weaponSheet="Ghaal'Shaarat")
        number=1+int(lv>=5)
        for long in ([False] if close else [False,True]):
            e=dict(base,count=number)
            if long:e["longThrowDisadv"]=True
            label="Ghaal'Shaarat／"+("单手近战" if close else "回返投掷［长投］" if long else "回返投掷［近投］")
            distance=5 if close else 120 if long else 30
            offer(label,[[e] for _ in range(rounds)],distance,note="已用铁匠工具与一次魔法动作永久灌注一把近战武器。智力攻击和伤害，投出后立即回返；固有魔法加值与所持武器只取较高。")
            if lv>=9 and sust:
                enhanced=dict(e,dice=[*e["dice"],*dice(1,4)])
                offer(label+"／Aura of War",[[],[enhanced],[enhanced]],distance,note="本场首个魔法动作用于展开一分钟战斗符文。后续每次实际武器命中加1d4，放弃的首轮额外攻击已扣掉。")
                from extension_damage_tactics import allied_weapon
                for peers in (1,2):
                    ally=allied_weapon(s,close)
                    extra=attack(dice(1,4),0,ally["bonus"],count=1+int(lv>=5),pet=True,deployedActor=True,sourceGrantedActor=True,
                                 offTurn=True,castFeature="Aura of War: allied hits")
                    parts=[extra]*peers
                    offer(label+f"／Aura of War／{peers}名武器队友",[parts,[enhanced,*parts],[enhanced,*parts]],distance,
                          Access(allies=peers),note="核实一至两位30尺内的武器盟友，其本来就会进行的普通攻击不记给奇械师，仅在真实命中时计1d4符文伤害。")
        return out
    if s.key in (SYMBIOSIS,HEROIC):
        if s.key==HEROIC:
            if lv<6 and area:return []
            hit=dict(hit,flat=mod("cha"),bonus=s.pb+mod("cha"),attackAbility="cha",weaponAbilityMod=mod("cha"))
        n=1+int(lv>=6)
        if not area:
            offer("武器攻击／"+name,[[dict(hit,count=n)] for _ in range(rounds)],reach,
                  note="实际已取得的攻击次数。英雄术法使用魅力须先用附赠启动固有术法。")
            if s.key==HEROIC and lv>=18 and sustain_pool(s):
                for nm,dist,spell in cantrip_events(s,close):
                    if not action_cantrip(s,nm):continue
                    haste=dict(hit,count=1,actionEconomy="haste grant: one weapon attack")
                    for spend in (0,1):
                        if not any(rank>=3 for rank in s.budget(sust or not spend)):continue
                        seq=[[haste] if not i else [spell,hit,haste] for i in range(rounds)]
                        offer("Heroic Haste／本职无专注加速／"+nm,seq,min(reach,dist),Access(spend),
                              note="自己先花主动作与真实三环以上位对自己放Haste。英雄加速释放专注，额外动作仍只给一击；第一回合没有额外赠送主动作。")
            if s.key==SYMBIOSIS and close:
                # The two different hands count as two Light clubs. At 14,
                # Nick moves that one extra attack into Attack; no second copy.
                step=cantrip(lv);die=dice(2,6) if step==4 else dice(1,(8,10,12)[step-1]);wis=mod("wis")
                main=attack(die,wis,s.pb+wis,weapon="main",weaponType="club",weaponObject="right arm",actionEconomy="attack")
                off=attack(die,min(0,wis),s.pb+wis,weapon="off",weaponType="club",weaponObject="left arm",
                         actionEconomy="attack" if lv>=14 else "bonus",lightAttack="nick" if lv>=14 else "bonus")
                seq=[[dict(main,count=n),*([off] if i or lv>=14 else [])] for i in range(rounds)]
                offer("Wickerbone Behemoth／双臂橡棍",seq,5,Access(build=1),
                      note="卸甲卸盾，附赠与荒野形态启动。两臂是受橡棍术影响的两把轻木棒，14级可迅击，不另加一次同源轻武器攻击。")
        if s.key==SYMBIOSIS and lv>=14:
            from .bonus_price import AFTER_ATTACK
            for r in root:
                spells=spell_names(r.turns)
                valid={spell for spell in spells&OSTEOMANCY&s.known if any(
                    time.get("unit")=="action" and time.get("number",1)==1 for time in s.spells[spell].get("time",()))}
                if not valid or r.deploy or r.access.allies or r.access.gear or not spells<=valid:continue
                seq=[list(t) if area else [dict(hit,count=2),*t] for t in r.turns]
                offer("Briarheart／攻击后附赠施放／"+r.name,seq,r.reach if area else min(reach,r.reach),r.access,
                     note="先做攻击动作，附赠施放实际已备的一动作骨术；有环级的只花这一道的真实法术位。范围栏只记骨术，另核保留攻击动作与让出的附赠。",
                     kit=AFTER_ATTACK if area else "职业特性")
        if lv<6:return out
        if area:
            for r in root:
                if r.access.gear or r.access.allies or r.deploy or r.conc:continue
                names=spell_names(r.turns) or {r.name}
                if len(names)!=1 or not action_cantrip(s,next(iter(names))):continue
                if not any(e.get("targets",1)>1 or e.get("link") for t in r.turns for e in t):continue
                out.append(r.variant(name="额外攻击·一换／"+r.name,portable_area=False,
                       ledger=r.ledger+" 在攻击动作中换一击，单击机会实测。未换的另一击归单体栏。"))
        else:
            for nm,dist,spell in cantrip_events(s,close):
                if not action_cantrip(s,nm):continue
                offer("额外攻击·一换／"+nm,[[spell,hit] for _ in range(rounds)],min(dist,reach),
                      note="同一攻击动作中，一次本人已选的一动作戏法替代一击，另一击使用实际所持武器。")
        return out
    if area and s.key==BIOMANCY and s.printed_choice=="Swift":
        from .bonus_price import KIND
        from .printed_choices import CAPSULE,BANKED
        cantrips=[r for r in root if not r.deploy and not r.conc and r.access==Access()
                  and len(spell_names(r.turns) or {r.name})==1 and action_cantrip(s,next(iter(spell_names(r.turns) or {r.name})))
                  and any(e.get("targets",1)>1 or e.get("link") for t in r.turns for e in t)]
        for quick in cantrips:
            for paid,tag in ((0,CAPSULE),(1,BANKED)):
                extra=[dict(e,actionEconomy="bonus") for e in quick.turns[0]]
                out.append(quick.variant(name=quick.name+"／Swift附赠已启动",turns=[extra],deploy=tag,
                     access=Access(paid,special=1),loadout=KIND,ledger="胶囊已在此前的真实附赠启动，本回合附赠施放已知的一动作范围戏法。主动作仍保留。"))
                for r in root:
                    names=spell_names(r.turns) or {r.name}
                    if not names<=s.known or r.deploy or r.access.gear or r.access.allies or not r.turns:continue
                    if not all(n in s.spells and any(t.get("unit")=="action" and t.get("number",1)==1 for t in s.spells[n].get("time",())) for n in names):continue
                    out.append(r.variant(name=r.name+"／Swift附赠"+quick.name,turns=[[*r.turns[0],*extra]],deploy=tag,
                          reach=min(r.reach,quick.reach),access=replace(r.access,spend=max(paid,r.access.spend),special=max(1,r.access.special)),
                          ledger=r.ledger+" 真实先前已启动Swift；本回合除主动作之外仅多一道已知戏法。"))
        return out
    if area:return []
    if s.key in (WOSE,ENTROPY):
        # The Wild Shape and Shillelagh can share a bonus only for Wood Wose.
        # Cold-start Ruin Incarnate instead starts the cantrip on turn two.
        weapons=[]
        if close and "Shillelagh" in s.known:
            step=cantrip(lv);pool=dice(2,6) if step==4 else dice(1,(8,10,12)[step-1])
            staff=attack(pool,mod("wis"),s.pb+mod("wis"),weapon="main",weaponObject="main",weaponType="quarterstaff",
                         usesAbilityDamage=True,attackAbility="wis",weaponAbilityMod=mod("wis"),actionEconomy="attack")
            weapons.append(("Shillelagh",staff))
        weapons.append((name,hit))
        for label,w in weapons:
            if s.key==WOSE and close:w=rider(w,"Gnarled Thorns",dice(1,6),crit=True)
            if s.key==ENTROPY:
                # This rule is already in the fixed extended simulator: only
                # attacks against an actually bloodied target have advantage.
                w=dict(w,sourceEdgeAtHalfHp=True)
            seq=[[dict(dict(hit,sourceEdgeAtHalfHp=True) if s.key==ENTROPY and label=="Shillelagh" and i==0 else w,count=2)] for i in range(rounds)]
            offer(("Wood Wose" if s.key==WOSE else "Ruin Incarnate")+"／"+label,seq,reach,
                  note="真实附赠与一次荒野形态，十分钟。旧道可与施放橡棍术共用启动；熵环冷启动时两项附赠不在同一轮。")
    if s.key==CUISINE:
        if s.printed_choice=="Fast Food":
            dex=mod("dex");kind="dagger" if close else "shortbow";reach=5 if close else 80
            e=attack(dice(1,4 if close else 6),dex,s.pb+dex,weapon="main",weaponObject="main",weaponType=kind,
                     usesAbilityDamage=True,attackAbility="dex",weaponAbilityMod=dex,actionEconomy="attack")
            offer("Fast Food／"+kind,[[dict(e,count=2)] for _ in range(rounds)],reach,note="快餐实际替代另外两项。匕首或短弓没有装填属性；两次真实攻击。")
        if s.printed_choice=="Slow Cooking":
            stat=max(mod("dex"),mod("str"));kind="rapier" if close else "dagger";reach=5 if close else 20
            e=attack(dice(1,8 if close else 4),stat,s.pb+stat,weapon="main",weaponObject="main",weaponType=kind,actionEconomy="attack")
            offer("Slow Cooking／持盾单手／"+kind,[[e] for _ in range(rounds)],reach,note="在同一套已持盾中甲内使用单手的刺剑或投匕首，不能同时使用双手弓弩。")
            if not close:
                offer("Slow Cooking／持盾投匕首［长投］",[[dict(e,longThrowDisadv=True)] for _ in range(rounds)],60,
                      note="真实20/60尺匕首。远距端在劣势下攻击，又须有足够随身匕首。")
    if s.key==BIOMANCY and s.printed_choice=="Brutish" and close:
        value=max(mod("str"),mod("int"))
        organ=attack(dice(2,10),value,s.pb+value,count=2,weapon="main",actionEconomy="attack",biomancyAppendage=True)
        offer("Endocrine Overload／Brutish",[[organ] for _ in range(rounds)],5,Access(1,special=1),
              note="此前有一小时完成Brutish胶囊。本人首次附赠消耗该胶囊，只持续一分钟；不能同时获得Swift，结束后获得一级力竭。")
    if s.key==BIOMANCY and s.printed_choice=="Swift":
        swift=dict(hit,count=1,actionEconomy="haste grant: one weapon attack")
        actual=s.printed_weapons[close].get("weaponAbility")
        if actual=="dex":
            change=max(0,mod("int")-mod("dex"));swift=dict(swift,bonus=swift["bonus"]+change,flat=swift.get("flat",0)+change)
        legal=[(n,d,e) for n,d,e in cantrip_events(s,close) if action_cantrip(s,n)]
        for name,dist,can in legal:
            for started in (False,True):
                seq=[[can,swift,*([dict(can,actionEconomy="bonus")] if started or i else [])] for i in range(rounds)]
                offer("Endocrine Overload／Swift／"+name+("／已启动" if started else "／本轮启动"),seq,min(dist,reach),Access(1,special=2 if started else 1),
                    note="一小时配制Swift胶囊。启动占附赠；其后每轮附赠可施一道一动作戏法，加速动作只能打一击。与Brutish互斥，结束接受力竭。")
        from dpr.resource_matrix.subclasses.full_helpers import ba_free
        for r in root:
            spell=spell_names(r.turns)
            if not spell or not spell<=s.known or r.deploy or r.access.gear or r.access.allies or not r.turns:continue
            if any(e.get("kind")=="attack" and e.get("weapon") and not e.get("cantrip") for t in r.turns for e in t):continue
            for nm,dist,can in legal:
                for before in (False,True):
                    seq=[[*turn,swift,*([dict(can,actionEconomy="bonus")] if (before or i) and ba_free(r,i) else [])] for i,turn in enumerate(r.turns)]
                    offer("Endocrine Overload／Swift／"+r.name+"＋"+nm+("／已启动" if before else "／本轮启动"),seq,min(r.reach,dist,reach),
                          Access(max(1,r.access.spend),r.access.build,0,0,2 if before else 1),
                          note="此前一小时制作Swift。普通主动作仍按原法术位和专注支付；附赠加速的是实际已知戏法，独立加速动作只作一击。")
    if s.key==BIOMANCY:
        from .printed_choices import CAPSULE,BANKED
        out=[r.variant(name=r.name+suf,deploy=tag,access=replace(r.access,spend=pay,special=warn),
                       ledger=r.ledger+" 此场需有实际存货，连打两场不补制。")
             for r in out for tag,pay,suf in ((CAPSULE,0,"／本场已有"),(BANKED,1,"／为关键场保留"))
             for warn in [int("／已启动" in r.name)]]
    return out

@contextmanager
def forge_equipment(cls,raw):
    if cls!="Artificer" or not any(e.get("printedMagicBaseline") for r in raw for tr in r.turns for e in tr):
        yield;return
    from dpr.resource_matrix import resources,weapon_items
    from extension_damage_spells import bind
    original=resources.physical_weapon_items
    def strict_enchant(e,items,tattoo):
        newer=weapon_items.enchant(e,items,tattoo)
        prop=items.get(e.get("weaponObject"))
        if not prop or not e.get("printedMagicBaseline") or newer is e:return newer
        overlap=min(prop.bonus,e["printedMagicBaseline"])
        return dict(newer,bonus=newer["bonus"]-overlap,flat=newer["flat"]-overlap)
    specific=bind(weapon_items.physical_weapon_items,AUDITED=weapon_items.AUDITED|{"Artificer"},enchant=strict_enchant)
    def apply(c,lv,lane,r):
        if any(e.get("printedMagicBaseline") for tr in r.turns for e in tr):return specific(c,lv,lane,r)
        return original(c,lv,lane,r)
    with patch.object(resources,"physical_weapon_items",apply):yield

def sustain_pool(sheet):
    return "Haste" in sheet.known and any(rank>=3 for rank in sheet.pool)
