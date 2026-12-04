"""Barbarian optional attacks, rage activations, and effective reach."""
from ..model import attack, auto, dice, primary, proficiency, save
from .martial_common import actual_extra_attack, attacks, key_route, one_rider, route, transform, variant, weapon, with_rider, without_ba


AUDIT = {
 "Elements":"狂暴启动同时投掷元素，后续再用须交附赠。14级闪电弹跳到第二名敌人；6级另核风墙术。单目标循环不预设队友补足另一种伤害。",
 "Spiritual Guardian":"狂暴中每次命中可选精魂打击 1d4。14级限攻击动作的同一件近战武器掷出18–20才追加一击，每轮一次。Nick触发时使用实际副手；普通投掷后武器已离手。",
 "Wild Magic":"狂暴时八面随机涌动按事件掷骰。14级按二选一与对子任选计算。振奋魔法的1d3用命中骰，预备与战斗内付动作分列；受击后的反复重掷取决于敌方。",
 "Battlerager":"钉刺甲须矮人、着甲并狂暴，首轮开启狂暴占附赠；后续甲刺替换既有附赠。反伤须敌人在5尺内实际命中，不进本方首回合。",
 "Beast":"爪形每回合一次追加爪击，计一只空手；额外攻击解锁后可保留一把重武器攻击。10级狂怒之染在天生武器命中后再作感知豁免并消耗次数。",
 "Berserker":"狂怒按狂暴加值个d6，只在自己回合首次力量命中。10级报偿是敌方近身伤害触发，不计本人首回合；持续另算反应条件。",
 "Giant":"粉碎投掷按原文额外增加狂暴伤害，仅力量投掷。6/14级一件武器逐击增1/2d6并即时返回。20尺有效射程独立于60尺；伟力推动另计体型、豁免、落差。",
 "Storm Herald":"沙漠给10尺所有其他生物定值，自身狂暴时发动；海洋是单目标敏捷豁免。两个环境为不同固定选择，后续发动占附赠。",
 "Wild Heart":"熊、狼、鹰及高阶移动/护卫不直接造成伤害；14级公羊命中后击倒受体型限制，鲁莽已经提供优势。",
 "World Tree":"10级重型/两用武器在本人回合增加10尺触及，使长柄能打20尺的目标；60尺仍须换备用武器。14级传送改变位置，未当远程攻击。",
 "Zealot":"每回合首次狂暴命中增加1d6及半等级定值；全队战吼只改善其他生物，神形复生归其他维度。",
}


def routes(spec, lv, lane, base):
    name=spec.short
    near=lane.startswith("close")
    group=lane.endswith("aoe")
    sus=lane.endswith("sustained")
    pb=proficiency(lv); rage=2+(lv>=9)+(lv>=16)
    strmod=7 if lv==20 else primary(lv)
    con=5 if lv==20 else 3
    save_dc=8+pb+con
    rounds=3 if sus else 1
    num=1+int(lv>=5)
    count=2 if near else 3
    out=[]

    if name in ("Berserker","Zealot") and not group:
        out+=one_rider(base, "狂怒" if name=="Berserker" else "神力狂怒",dice(rage if name=="Berserker" else 1,6),
                       flat=lv//2 if name=="Zealot" else 0,accepts=lambda r:key_route(r) and r.loadout!="基本武器")
    if name in ("Berserker","Battlerager") and near and sus and lv>=(10 if name=="Berserker" else 14):
        # Only rounds after the opener can carry the prior enemy's melee hit.
        # This is a conditional support contact branch; no trigger on demand.
        def retaliation(tr,i,r):
            if not i:return tr
            hit=(actual_extra_attack(tr,"reaction",triggerChance=.5) if name=="Berserker" else
                 dict(auto([],flat=3),triggerChance=.5))
            return [*tr,hit] if hit else tr
        out+=transform(base,"贴身敌方命中后的反伤",retaliation,setup=True,
                       note="以已有近战接敌警示分支、两后续敌方回合各50%有可用触发做条件敏感值。")
    if name=="Battlerager" and near and sus:
        spike=attack(dice(1,4),strmod+rage,pb+strmod,weapon="armor",edge=True)
        out+=transform(base,"钉刺甲",lambda tr,i,r: [*without_ba(tr,i,r,lv,"Barbarian"),spike] if i else tr)
    if name=="Spiritual Guardian" and not group:
        def spirit(tr,i,r):
            active=attacks(tr,lambda e:dict(e,dice=e["dice"]+dice(1,4)))
            if lv<14 or not near or not active:return active
            # A thrown axe no longer in hand cannot be attacked with again.
            # Normal Attack-action hits and Nick precede this selected extra;
            # a bonus-action weapon roll never supplies the 18–20.
            normal=without_ba(list(tr),i,r,lv,"Barbarian")
            lead={};tracked=[]
            for raw,event in zip(normal,active):
                hand=raw.get("weapon")
                if hand not in ("main","off"):
                    tracked.append(event);continue
                tracked.append(dict(event,spiritTrack=hand))
                if hand in lead:continue
                extra=dict(raw,count=1,spiritGate=hand)
                extra.pop("lightAttack",None)
                if extra.pop("noAdv",False):
                    # The separately paid Brutal Strike is once per turn.
                    extra["dice"]=list(extra["dice"][:-1])
                    extra["edge"]=True
                if hand=="off":
                    # Fury grants an ordinary attack with the actual Nick weapon.
                    # Its damage gets STR even without Two-Weapon Fighting.
                    extra["flat"]=raw["bonus"]-pb+rage
                    extra["usesAbilityDamage"]=True
                extra["dice"]=extra["dice"]+dice(1,4)
                lead[hand]=extra
            return [*tracked,*lead.values(),*active[len(normal):]]
        out+=transform(base,"精魂打击",spirit,accepts=lambda r:key_route(r) and r.loadout!="基本武器")
    if name=="Beast" and near and not group:
        claw=attack(dice(1,6),strmod+rage,pb+strmod,weapon="claw",edge=True)
        for fury in [False,True] if lv>=10 else [False]:
            turns=[]
            for i in range(rounds):
                c=(with_rider(claw,key="狂怒之染",dice=dice(2,12),dc=save_dc,stat="wis",crit=False,
                              eachHit=True,charges=pb//2 if sus else pb) if fury else claw)
                # A free hand releases the heavy polearm for claws and grips it for its single attack.
                heavy=attack(dice(1,10),strmod+rage+(pb if lv>=4 else 0),pb+strmod,edge=True,
                             graze=strmod,weapon="main")
                turns.append([c,c]+([heavy] if num==2 else []))
            out.append(route("兽爪二连"+("＋狂怒之染" if fury else ""),turns,5,"攻击动作中至少一爪，追加一爪，每次实际命中才消耗狂怒之染。",spend=fury))
        if lv>=5:
            # One heavy weapon hit remains. Release one hand for the claws.
            # The optional Hew from a claw's crit must use that same claw;
            # omit the conditional BA here instead of turning it into a greatsword hit.
            for r in base:
                if r.loadout!="长柄/重武器":continue
                for fury in ((False,True) if lv>=10 else (False,)):
                    turns=[]
                    for tr in r.turns:
                        core=[e for e in tr if not e.get("whenCrit")]
                        j=next((j for j,e in enumerate(core) if e.get("weapon")=="main" and
                                not e.get("noAdv") and e.get("actionEconomy")!="bonus"),None)
                        if j is None:break
                        ability=core[j]["bonus"]-pb
                        c=attack(dice(1,6),ability+rage,ability+pb,weapon="claw",edge=True,
                                 attackAbility="str",weaponAbilityMod=ability,usesAbilityDamage=True)
                        if fury:c=with_rider(c,key="狂怒之染",dice=dice(2,12),dc=save_dc,stat="wis",
                                             crit=False,eachHit=True,charges=pb//2 if sus else pb)
                        turns.append([*core[:j],c,c,*core[j+1:]])
                    if len(turns)==len(r.turns):
                        out.append(variant(r,"兽爪双击"+("＋狂怒之染" if fury else ""),turns,spend=fury,reach=5,
                                   note="松一手双爪，再双手重武器一击；附赠柄击以该次合格长柄攻击解锁。"))
            # One normal Light attack qualifies a different Nick weapon, while
            # the other normal attack is a claw and grants its additional claw.
            # Stow the first weapon, use a free claw, and draw B for its Nick.
            for r in base:
                if r.loadout!="双持" or not all(any(e.get("lightAttack")=="nick" for e in turn) for turn in r.turns):continue
                for fury in ((False,True) if lv>=10 else (False,)):
                    turns=[]
                    for tr in r.turns:
                        mains=[j for j,e in enumerate(tr) if e.get("weapon")=="main" and e.get("actionEconomy")!="bonus"]
                        if len(mains)!=2:break
                        j=mains[-1];main=tr[j]
                        ability=main["bonus"]-pb  # the actual feat progression of this fixed weapon set
                        claw_hit=attack(dice(1,6),ability+rage,ability+pb,weapon="claw",edge=True)
                        if fury:claw_hit=with_rider(claw_hit,key="狂怒之染",dice=dice(2,12),dc=save_dc,stat="wis",
                                                   crit=False,eachHit=True,charges=pb//2 if sus else pb)
                        first=claw_hit
                        if main.get("noAdv"):first=dict(first,noAdv=True,dice=first["dice"]+dice(1+int(lv>=17),10))
                        turns.append([*tr[:j],first,claw_hit,*tr[j+1:]])
                    if len(turns)==len(r.turns):
                        out.append(variant(r,"兽爪与迅击"+("＋狂怒之染" if fury else ""),turns,
                                spend=fury,note="持轻武器A，首次轻击后收起，以空手完成两爪，再拔不同轻武器B作每回合一次Nick。狂暴与附赠远离重复。"))
    if name=="Giant" and not group:
        def giant(tr,i,r):
            def weapon_mod(e):
                elemental=(1+int(lv>=14)) if lv>=6 and e.get("weapon")=="main" else 0
                thrown=not near and e.get("attackAbility","str")=="str"
                marked=dict(e,dice=e["dice"]+dice(elemental,6),flat=e["flat"]+(rage if thrown else 0))
                if thrown and elemental:marked.update(weaponObject="main",returningWeapon=True)
                return marked
            return attacks(tr,weapon_mod)
        out+=transform(base,"巨人灌注",giant,accepts=lambda r:key_route(r) and r.loadout!="基本武器")
        if not near and lv>=6:
            from .martial_loadouts import throw_endpoints
            for title,typ,pool in (("长柄","glaive",dice(1,10)),("巨剑","greatsword",dice(2,6))):
                thrown=attack(pool+dice(1+int(lv>=14),6),strmod+2*rage+pb,
                              pb+strmod,weapon="main",edge=True,graze=strmod,count=num,gwmBonus=pb,
                              weaponType=typ,weaponObject="main",attackAbility="str",returningWeapon=True,
                              weaponAbilityMod=strmod,usesAbilityDamage=True)
                back=route("回旋巨人"+title,[[thrown] for _ in range(rounds)],20,
                           "同一件灌注重武器投掷后即时回手。20尺正常，60尺长投；逐击附元素骰，力量投掷另加狂暴伤害。",kit="投掷")
                out.extend(throw_endpoints([back],lv))
        if near and lv>=10 and sus:
            fall=save(dice(3,6),8+pb+strmod,"str",half=False)
            out+=transform(base,"伟力抛掷",lambda tr,i,r:[*without_ba(tr,i,r,lv,"Barbarian"),fall] if i else tr,
                           setup=True,note="须空旷垂直30尺且敌人体型合格；计条件场。")
    if name=="World Tree" and not near and not group and lv>=10:
        from ..martial import weapon_routes
        for r in weapon_routes("Barbarian",lv,lane.replace("ranged","close")):
            if r.loadout=="长柄/重武器" and r.reach==10:
                out.append(variant(r,"根须20尺触及",r.turns,reach=20))
    if name=="Wild Heart" and lv>=14 and near and not group:
        out+=transform(base,"公羊击倒",lambda tr,i,r:attacks(tr,lambda e:dict(e,topple=True,proneAdv=True)),
                       accepts=lambda r:key_route(r) and r.loadout!="基本武器",
                       note="本路线适用于大型及以下；鲁莽与倒地优势不叠。")
    if name in ("Storm Herald","Elements"):
        if name=="Storm Herald" and not near:return [*base,*out]
        total=([auto([],flat=2+lv//5,targets=count if group else 1)] if name=="Storm Herald" else
               [save(dice(rage,6),save_dc,"dex",targets=2 if group and lv>=14 else 1)])
        if group:
            if name=="Storm Herald" or lv>=14:
                out.append(route("沙漠风暴" if name=="Storm Herald" else "元素过载·连锁闪电",[total],
                                 10 if near else 30,"开启狂暴的同一附赠动作，主动作仍在；只计群体效果。",occupied=0))
        else:
            alternatives=[total]
            if name=="Storm Herald":alternatives.append([save(dice(1+sum(lv>=a for a in (10,15,20)),6),save_dc,"dex")])
            else:alternatives.append([attack(dice(rage,8),0,pb+con)])
            for idx,part in enumerate(alternatives):
                for r in base:
                    if key_route(r) and r.loadout!="基本武器":
                        seq=[[*without_ba(list(tr),i,r,lv,"Barbarian"),*part] for i,tr in enumerate(r.turns)]
                        out.append(variant(r,("沙漠","海洋")[idx] if name=="Storm Herald" else ("闪电","冰霜")[idx],
                                           seq,reach=min(r.reach,10 if name=="Storm Herald" else 30)))
        if name=="Elements" and not near and lv>=6:
            wind=save(dice(3,8),8+pb+2,"str",targets=count if group else 1)
            if group or not sus:
                out.append(route("风墙术",[[wind]],120,"消耗一次狂暴，以动作施法，按初现墙体伤害。",spend=True,conc=True))
    if name=="Wild Magic":
        # One outcome is rolled at activation; never offer best-of-eight on demand.
        if not near or not group:
            dc=save_dc
            bits=[save(dice(1,12),dc,"con",half=False,targets=count if group else 1,choiceFace=1),
                  save(dice(1,6),dc,"dex",half=False,targets=count if group else 1,choiceFace=3)]
            if not group:bits.append(save(dice(1,6),dc,"con",half=False,choiceFace=8))
            bits=[dict(e,choiceOrder=[1,3,8] if lv>=14 else []) for e in bits]
            if group:
                out.append(route("野性涌动的区域结果",[bits],30,"首次狂暴掷八面骰，14级二选一，对子任选；没有范围结果时零。",occupied=0))
            else:
                for r in base:
                    if not key_route(r) or r.loadout=="基本武器":continue
                    tr=[(list(t)+bits) if i==0 else list(t) for i,t in enumerate(r.turns)]
                    out.append(variant(r,"狂暴随机涌动",tr,reach=min(30,r.reach)))
        if lv>=6 and not group:
            out+=transform(base,"振奋魔法预施",lambda tr,i,r:attacks(tr,lambda e:dict(e,attackRollDie=3)),
                           setup=True,note="进战前花动作，持续10分钟；实际命中逐掷d3。")
    return [*base,*out]
