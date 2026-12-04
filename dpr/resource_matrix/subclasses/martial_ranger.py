"""Ranger companion, marked-prey, and official WoW hero-chassis routes."""
from dataclasses import replace

from ..model import Access, attack, auto, budget, dice, primary, proficiency, save, targets
from .martial_common import actual_extra_attack, aoe_targets, attacks, key_route, one_rider, route, transform, variant, with_rider, without_ba

AUDIT={
 "Beast Master":"原初伙伴按感知命中；附赠下令或攻击动作牺牲一击，绝不同时指挥两次。11级伙伴两击且每轮首次命中印记目标增伤；冲锋仅在可直跑20尺时另计。",
 "Demon Hunter":"WoW英雄底盘保留印记、额外攻击及法位，采用英雄法表。以灵魂碎片一换10尺顺劈；7级印记混沌一击；11级飞刃附赠。变形术无专注但与印记首轮抢附赠。三条专精分列，不跨分支组合。",
 "Drakewarden":"常驻幼龙自主反应给一次武器附伤，撕咬需主人花附赠，在幼龙自己的下一回合发生；本人首回合只计龙在主人命中时给的灌注。7/15级牙伤升级，11级喷吐用主人动作，可从龙处投射。",
 "Fey Wanderer":"恐怖打击按每目标每回合一次，11级升d6。11级妖精援军免专注的法术仍用动作，另行对印记与召唤物共同攻击核算。",
 "Gloom Stalker":"畏惧伏击2d6／11级2d8，长休次数按感知，续航平分；11级骤然打击须异目标且限首敌5尺内。完全黑暗的优势单列环境。",
 "Hollow Warden":"狂野之怒用附赠与宿敌次数。近5尺敌人伤及本人或友方才触发反应；15级凶兆打击限定恐慌，在本人光环感知豁免失败时按每一命中计。高阶另核钢风斩。",
 "Horizon Walker":"位面战士每回合附赠标30尺，不能同回合上猎人印记。11级远距打击须先攻两名不同敌人再打第三名。9级加速术占动作及专注。",
 "Hunter":"巨像屠夫只对已经受伤的目标送一次d8；破敌如潮必须攻击邻接的另一敌人。11级高等猎物把一次猎人印记的附伤溅射到第二个目标。",
 "Monster Slayer":"杀手猎物另用附赠指定60尺内敌人、每轮一次d6，不能与猎人印记同时起手。15级杀手反制须被该指定目标要求掷豁免。",
 "Swarmkeeper":"集群每回合一次命中后独立造成d6／11级d8，非武器重击骰。推离加击倒为另一选项；17级虫群疫病纳入新法术路线。",
 "Winter Walker":"极地打击每轮d4／11级d6；冰刃爆炸、冰风暴与寒冰锥按实际法位。15级随印记变身，启用及往后每轮15尺光环自动2d4，限长休或四环补用。",
}

def pet_routes(lv,lane,base,drake):
    near=lane.startswith("close"); sus=lane.endswith("sustained")
    if lane.endswith("aoe"):
        if not drake or lv<11:return []
        damage=save(dice(8+2*int(lv>=15),6),8+proficiency(lv)+3,"dex",targets=aoe_targets(lane))
        return [route("龙兽吐息",[[damage]],15 if near else 60,
                      "主人交主动作，从自己或已经就位的龙兽处喷30尺锥。",spend=True)]
    out=[];pb=proficiency(lv)
    for r in base:
        if not key_route(r):continue
        marked="印记" in r.name
        for mode in ("附赠","换一击"):
            if drake and (mode=="换一击" or lane.endswith("burst")):continue
            turns=[]
            for i,tr in enumerate(r.turns):
                part=list(tr)
                can=True
                if not drake and mode=="换一击":
                    if not part:continue
                    part=part[1:]
                elif not (i==0 and marked):part=without_ba(part,i,r,lv,"Ranger")
                else:can=False
                if drake:
                    part=attacks(part,lambda e:with_rider(e,key="龙之灌注",dice=dice(1,6),deployedActor=True))
                    pet=attack(dice(1+int(lv>=7)+int(lv>=15),6),pb,pb+3,pet=True)
                else:
                    pet=attack(dice(1,8),5,pb+3,pet=True,ownTurn=True)
                    if marked and lv>=11:pet=with_rider(pet,key="伙伴印记",dice=dice(1,10 if lv==20 else 6),crit=False)
                if can:
                    # The beast can only charge if it actually starts 20 ft away.
                    first=dict(pet,dice=pet["dice"]+dice(1,6)) if not drake and i==0 and not near else pet
                    part.append(first)
                    if not drake and lv>=11:part.append(pet)
                turns.append(part)
            out.append(variant(r,("幼龙" if drake else "原初伙伴")+mode,turns,reach=min(r.reach,40) if not near else r.reach))
            if not drake and not near:
                sky_turns=[]
                for t in turns:
                    sky_turns.append([dict(e,dice=dice(1,4),flat=6) if e.get("pet") and e.get("ownTurn") else e for e in t])
                out.append(variant(r,"天空伙伴"+mode,sky_turns,reach=min(r.reach,60),
                                   note="天空伙伴飞速60尺，打击1d4+3+感知；没有陆地伙伴的冲锋骰。"))
            # Its reaction is independently available when a commanded Drake
            # stayed within 30 feet of the archer; the target may be far away.
        if drake:
            tr=[attacks(t,lambda e:with_rider(e,key="龙之灌注",dice=dice(1,6),deployedActor=True)) for t in r.turns]
            out.append(variant(r,"幼龙在主人旁灌注",tr))
    return out

def demon(lv,lane,base):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    count=aoe_targets(lane) if area else 1;pb=proficiency(lv);wis=3;dc=8+pb+wis
    pool=budget("Ranger",lv,sus);rank=max(pool,default=0);out=[];rounds=3 if sus else 1
    if not area and lv>=7:
        out+=one_rider(base,"混沌一击",dice(1,8),accepts=lambda r:key_route(r) and "印记" in r.name)
    if near and area:
        cleave=save(dice(1+int(lv>=15),12),dc,"dex",half=False,flat=wis,targets=count)
        out.append(route("一换灵魂顺劈",[[cleave]],10,"消耗一片灵魂碎片，替一次攻击，失败者各受伤。"))
    if lv>=3 and rank:
        if not near:
            for i in range(1,rank+1):
                glaive=attack(dice(1+i,8),0,dc-8)
                ricochet=[glaive]+[dict(glaive,target=j,ifHit=True) for j in range(1,min(count,i+1))]
                if not sus:
                    out.append(route(f"投掷战刃（{i}环）",[ricochet],60,"初击命中才可弹射，伤害各掷；同一生物限一次。",spend=i>1))
            if lv>=11:
                e=attack(dice(2,8),0,dc-8)
                chain=[e,dict(e,target=1,ifHit=True)] if area else [e]
                if area:out.append(route("灵魂碎片·附赠投刃",[chain],60,"1碎片换附赠施放，余下普通攻击独立。",occupied=.35))
                else:
                    for r in base:
                        if not key_route(r):continue
                        turns=[]
                        for j,t in enumerate(r.turns):
                            use=j<(wis//2 if sus else wis) and not (j==0 and "印记" in r.name)
                            turns.append([*without_ba(list(t),j,r,lv,"Ranger"),*chain] if use else t)
                        out.append(variant(r,"附赠投刃",turns,reach=min(60,r.reach)))
            if rank>=2 and area:
                first=save(dice(rank,8),dc,"con")
                burn=save(dice(rank-1,8),dc,"con",half=False,targets=count)
                out.append(route("烈焰咒符",[[first,burn]],90,"初发只打一人；第二段在该敌回合开始，三敌紧靠才覆盖。",spend=True))
            if rank>=4 and area:
                out.append(route("坍缩之星·吞噬专精",[[save(dice(4,12),dc,"con",targets=count)]],60,"吞噬专精，动作，成功半伤。",spend=True))
        if near:
            if not sus:
                out.append(route("邪能冲撞·浩劫",[[save(dice(rank+1,6),dc,"dex",targets=count)]],5,"动作；移动进入各敌5尺，同敌一次。",spend=rank>1))
            if rank>=2:
                beam=save(dice(rank+1,6),dc,"dex",targets=count)
                out.append(route("眼棱·浩劫",[[beam] for _ in range(rounds)],15,"专注；后续每轮续放仍用魔法动作。",spend=rank>2,conc=True))
        if lv>=9 and not area:
            for r in base:
                if r.loadout not in ("长柄/重武器","双持","投掷"):continue
                for marked in (False,True):
                    if marked and "印记" not in r.name or not marked and r.conc:continue
                    turns=[]
                    for i,t in enumerate(r.turns):
                        start=1 if marked else 0
                        part=without_ba(list(t),i,r,lv,"Ranger") if i==start else list(t)
                        if i>=start:
                            part=attacks(part,lambda e:dict(e,dice=e["dice"]+dice(1,6)))
                        if marked:part=attacks(part,lambda e:with_rider(e,key="混沌一击",dice=dice(1,8)))
                        turns.append(part)
                    out.append(variant(r,"恶魔变身·浩劫",turns,spend=True))
    return out

def routes(spec,lv,lane,base):
    name=spec.short; near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    count=aoe_targets(lane) if area else 1;mod=primary(lv);pb=proficiency(lv);rounds=3 if sus else 1
    dc=8+pb+3;out=[]
    if name in ("Beast Master","Drakewarden"):
        out+=pet_routes(lv,lane,base,name=="Drakewarden")
    if name=="Demon Hunter":out+=demon(lv,lane,base)
    if not area:
        if name in ("Fey Wanderer","Winter Walker"):
            out+=one_rider(base,"恐怖打击" if name=="Fey Wanderer" else "极地打击",dice(1,6 if lv>=11 else 4))
        if name=="Swarmkeeper":out+=one_rider(base,"集群打击",dice(1,8 if lv>=11 else 6),crit=False)
        if name=="Gloom Stalker":
            out+=one_rider(base,"畏惧打击",dice(2,8 if lv>=11 else 6),charges=1 if sus else 3)
            out+=transform(base,"幽影视域",lambda t,i,r:attacks(t,lambda e:dict(e,edge=True)),
                           setup=True,note="目标完全依赖黑暗视觉，身处黑暗。")
        if name=="Hunter":
            from dpr.cleave import require
            out+=[require(r,"hunter_colossus") for r in one_rider(base,"巨像屠夫",dice(1,8),wounded=True)]
        if name=="Hollow Warden" and near:
            fail=max(0,min(1,(dc-targets()[lv,lane]["saves"]["wis"]-1)/20))
            for r in filter(key_route,base):
                if "印记" in r.name:continue
                tr=[]
                for i,t in enumerate(r.turns):
                    seq=without_ba(list(t),i,r,lv,"Ranger") if i==0 else list(t)
                    if lv>=15:seq=attacks(seq,lambda e:dict(e,frightenedDamage=3,frightenedChance=fail))
                    if i:
                        reaction=actual_extra_attack(seq,"reaction",triggerChance=.5)
                        if reaction:seq.append(reaction)
                    tr.append(seq)
                out.append(variant(r,"狂野之怒／伺机反击",tr,note="须在5尺；本方首回合无敌方触发。之后每轮邻敌伤害本人或盟友的敏感值取半。"))
        if name in ("Horizon Walker","Monster Slayer"):
            die=dice(1+int(name=="Horizon Walker" and lv>=11),8 if name=="Horizon Walker" else 6)
            for r in filter(key_route,base):
                marked="印记" in r.name
                start=int(marked)
                turns=[]
                for i,t in enumerate(r.turns):
                    if i<start:turns.append(t);continue
                    seq=without_ba(list(t),i,r,lv,"Ranger") if i==start or name=="Horizon Walker" else list(t)
                    seq=attacks(seq,lambda e:with_rider(e,key=name,dice=die))
                    turns.append(seq)
                out.append(variant(r,"位面战士" if name=="Horizon Walker" else "杀手猎物",turns,
                                   reach=min(r.reach,30 if name=="Horizon Walker" else 60)))
        if name=="Horizon Walker" and lv>=9 and sus:
            for r in filter(key_route,base):
                if r.conc:continue
                a=next((e for e in r.turns[0] if e.get("weapon")=="main"),None)
                if not a:continue
                h=dict(a,count=1)
                out.append(variant(r,"本人加速术",[[h],[*r.turns[1],h],[*r.turns[2],h]],conc=True,spend=True))
        if name=="Fey Wanderer" and lv>=11 and sus:
            spellrank=max(budget("Ranger",lv,sus),default=0)
            # At least a free level 3 cast, and any slot cast may waive concentration.
            for r in filter(key_route,base):
                f=attack(dice(2,6),3+max(3,spellrank),pb+3,count=max(3,spellrank)//2,pet=True)
                tr=[[f]]+[[f,*t] for t in r.turns[1:]]
                if "印记" in r.name:
                    tr=[tr[0]]+[attacks(t,lambda e:with_rider(e,key="恐怖打击",dice=dice(1,6))) for t in tr[1:]]
                out.append(variant(r,"妖精援军",tr,spend=spellrank>3,reach=min(r.reach,60)))
    if area and name in ("Hunter","Gloom Stalker","Horizon Walker"):
        style=2 if not near else 0
        e=attack(dice(1,6 if near else 8),mod+(pb if not near and lv>=4 else 0),pb+mod+style,
                 weapon="main",mastery="vex" if near else "")
        if name=="Hunter" or name=="Gloom Stalker" and lv>=11:
            first=dict(e)
            if name=="Gloom Stalker":first=with_rider(first,key="骤然打击",dice=dice(2,8))
            second=dict(e,target=1)
            if name=="Gloom Stalker":second["ifHit"]=True
            if name=="Hunter" and lv>=11:
                mark=dice(1,10 if lv==20 else 6)
                first=dict(first,dice=first["dice"]+mark,link=dict(kind="splash",dice=mark),edge=lv>=17)
                out.append(route("高等猎物／印记波及",[[dict(first,count=1+int(lv>=5),triggerOnly=True,markOnly=True)]],
                    5 if near else 150,"真实标记目标先被命中，另一可见敌人处于其三十尺内。此能力独立于上次休息选择。",occupied=0,conc=True))
            if name=="Hunter":first=dict(first,markOnly=True)
            added=route("破敌如潮" if name=="Hunter" else "骤然打击",[[first,second]],5 if near else 150,
                        "第二攻击必须打首敌5尺内另一目标。游侠仍正常完成攻击动作，破敌如潮的第一击另行记账。",occupied=0,
                        conc=name=="Hunter" and lv>=11)
            if name=="Hunter":
                from dpr.cleave import require
                added=require(added,"hunter_horde","cleave_pair5" if near else "hunter_ranged_pair")
            out.append(added)
        if name=="Horizon Walker" and lv>=11 and not near:
            out.append(route("远距打击",[[e,dict(e,target=1),dict(e,target=2)]],150,
                             "第三名敌人才触发额外攻击，两次主攻用于铺垫；三目标分别截断。"))
    if name=="Winter Walker" and near and lv>=15:
        wave=auto(dice(2,4),targets=count)
        if area:out.append(route("凛冬鬼影·光环",[[wave]],15,"随印记启动，每名敌人同一次启动只受一次伤害；下轮才继续。",occupied=0,spend=True))
        else:
            for r in base:
                if "印记" in r.name:
                    tr=[[wave,*attacks(t,lambda e:with_rider(e,key="极地打击",dice=dice(1,6)))] for t in r.turns]
                    out.append(variant(r,"凛冬鬼影",tr,spend=True))
    if name in ("Hollow Warden","Demon Hunter") and not near and lv>=17 and area:
        e=attack(dice(6,10),0,pb+3)
        out.append(route("钢风斩",[[dict(e,target=i) for i in range(count)]],30,"逐敌各作一次近战法术攻击；发动者可在30尺外侧，60尺不够。",spend=True))
    if name in ("Winter Walker","Swarmkeeper","Demon Hunter"):
        from .shared import expanded_spells
        spells={"Winter Walker":{"Ice Knife","Ice Storm","Cone of Cold"},
                "Swarmkeeper":{"Insect Plague"},"Demon Hunter":{"Destructive Wave"}}[name]
        out+=expanded_spells("Ranger",lv,lane,spells,casting=3)
        if name=="Winter Walker" and not near and lv>=3:
            pool=budget("Ranger",lv,sus)
            if pool:
                rank=pool[0]
                hit=attack(dice(1,10),0,pb+3)
                cold=save(dice(rank+1,6),dc,"dex",half=False,targets=count)
                if not sus:out.append(route("冰刃",[[hit,cold]],60,"投掷后无论命中与否均爆炸，同一5尺圈内敌人各自敏捷豁免。",spend=rank>1))
    return [*base,*out]
