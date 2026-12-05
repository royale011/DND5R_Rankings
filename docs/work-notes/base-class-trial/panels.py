"""支援和非战斗任务，保留单人／整队与休前已知信息的差异。"""
from itertools import product
from combat import *
from recon import checks as intel_checks
from task_permissions import familiar_available, has_cantrip, has_tool, scribe_proficient


def help_hit(c,melee):
    dc=DC[c.t-1];mod=dc-11;p=attack_chance(dc,mod)
    bonuses=range(1,c.bi+1) if c.bi else (0,)
    def prob(edge=False,bless=False,plus=0):
        return sum((adv(attack_chance(dc,mod+b+g+plus)) if edge else attack_chance(dc,mod+b+g+plus))
                   for b in bonuses for g in (range(1,5) if bless else (0,)))/(len(bonuses)*(4 if bless else 1))
    options=[R(prob(),"已发激励" if c.bi else "队友普通攻击")]
    if melee:options.append(R(prob(True),"触及目标，主动作协助下一击"))
    if getattr(c,"core",True) is False:
        from parity_probe_rules import rules
        active=rules(c)
        can_help=melee or any(r["task"]=="helpAttack" and r["feet"]>=30 for r in active)
        for rule in active:
            if rule["task"]=="allyD20" and can_help:
                addends=[sum(x) for x in product(range(1,rule["die"]+1),repeat=rule["number"])]
                options.append(R(sum(prob(True,plus=i) for i in addends)/len(addends),rule["feature"]))
            if rule["task"]=="oneAllyOrSelfD20Die" and "attack" in rule["tests"]:
                die=rule["die"]
                options.append(R(sum(prob(melee,plus=i) for i in range(1,die+1))/die,rule["feature"]))
    if "airgem" in c.gear:options.append(R(prob(True),"气元素可抵达敌方附近协助下一击"))
    if familiar_available(c):options.append(R(prob(True),"已到位的使魔协助"))
    if c.access("Bless"):options.append(R(prob(bless=True),"祝福术"))
    if c.access("Faerie Fire") or c.access("Hold Person"):
        fail=1-check(c.dc,ENEMY[c.t-1]);options.append(R(prob()+fail*(prob(True)-prob()),"豁免失败后造优"))
    if c.access("Guiding Bolt"):
        q=hit(c,c.prime+c.prof)[0];options.append(R(prob()+q*(prob(True)-prob()),"光导箭命中后造优"))
    if c.access("Haste"):
        options.append(R(prob()+(1-prob())*p/2,"加速额外武器攻击，半数关键动作允许补打一击"))
    if c.cls=="Rogue" and c.lv>=5 and melee:
        q=hit(c,c.stat("dex")+c.prof,1)[0]*(1-check(8+c.prof+c.stat("dex"),ENEMY[c.t-1]))
        options.append(R(p+q*(adv(p)-p),"偷袭扣骰摔绊"))
    if c.cls=="Barbarian" and c.lv>=13:
        q=hit(c,c.stat("str")+c.prof)[0];options.append(R(p+q*(prob(plus=5)-p),"残暴打击给队友＋5"))
    if c.cls=="Monk" and c.lv>=5:
        q=any_hit(hit(c,c.stat("dex")+c.prof)[0],c.attacks)
        options.append(R(p+q*(adv(p)-p),"震慑拳，两种豁免结果均能帮助下一击"))
    if c.cls=="Paladin" and c.access("Shining Smite",wish=False):
        q=any_hit(hit(c,c.stat("str")+c.prof)[0],c.attacks)
        options.append(R(p+q*(adv(p)-p),"标枪命中后闪耀斩"))
    return best(*options)


@lru_cache(None)
def assist_save(c,near,panic,budget=True):
    dc=DC[c.t-1];m=dc-11+(c.aura if near or c.cls=="Paladin" and c.lv>=18 else 0)
    if panic and c.cls=="Paladin" and c.lv>=10 and (near or c.lv>=18):return R(1,"勇气灵光")
    if panic and c.cls=="Barbarian" and c.lv>=3 and c.variant=="图腾":return R(1,"战栗图腾在盟友受影响前脉冲")
    if budget and panic and (near and c.access("Heroism") or c.access("Calm Emotions")):return R(1,"英雄气概／安定心神")
    if panic and c.ready and c.access("Heroes' Feast") and c.window in WINDOWS[2:] and c.t>=3:
        return R(1,"英雄宴；已备碗与一小时")
    die=c.bi if budget else 0
    bless=budget and bool(c.access("Bless"))
    genius=c.genius if budget else 0
    q=fear_save(dc,m+genius,bless,die,panic and c.cls=="Bard" and c.lv>=7)
    if getattr(c,"core",True) is False:
        from parity_probe_rules import rules
        for rule in rules(c):
            if rule["task"]=="frightenedImmunity" and near and panic:return R(1,rule["feature"])
            if rule["task"]=="oneAllyOrSelfD20Die" and "save" in rule["tests"] and budget:
                q=max(q,fear_save(dc,m,False,rule["die"],False))
    return R(q,"按资格结算灵光、反应、祝福与激励" if (c.aura or genius or bless or die) else "普通豁免")


def aid_panel(c):
    t=c.t-1;dc=DC[t];p=F(1,2)
    near=avg(assist_save(c,True,False),assist_save(c,True,True))
    far=avg(assist_save(c,False,False),assist_save(c,False,True))
    init=[R(p,"常规先攻")]
    if c.cls in ("Artificer","Fighter"):
        own=check(dc,c.stat("dex")+c.prof)
        init.append(R(p+own*(1-p**3)/3,"警觉交换一次先攻"))
    if c.ready and c.access("Enhance Ability"):
        n=min(3,max(1,c.rank-1)) if c.base_access("Enhance Ability") else 1
        init.append(R(p+(adv(p)-p)*n/3,"事前强化敏捷"))
    if c.ready and c.access("Foresight"):init.append(R(p+(adv(p)-p)/3,"单人预见术"))
    guide=has_cantrip(c,"Guidance")
    d=chance(dc,dc-11+c.genius,guidance=guide,die=c.bi)
    return avg(help_hit(c,True),help_hit(c,False)),avg(near,far),best(*init),R(d,"三次外部技能支援")


def recon_panel(c):
    t=c.t
    def available(name,ready):
        mode=c.access(name,wish=ready)
        return "法术精通" if mode=="精通" else mode
    def reader(label,skill_name,ability):
        result=intel_checks(c.cls,c.lv,c.sheet,c.window,label,
            own_reader=("本人",c.mod(skill_name,ability),c.expert(skill_name)),access_now=available,
            wish_now=bool(c.base_access("Wish")) or c.greater,familiar_now=familiar_available(c),
            guide_now=has_cantrip(c,"Guidance"))
        return R(result.p,result.how)
    observe=reader("察觉","Perception","wis")
    investigate=reader("调查","Investigation","int")
    observe=best(observe,skill(c,"Perception","wis",(12,15,17,19)[t-1],allowed=c.ready,action="Search"))
    # Only repeatable benefits can replace all three separately timed readings.
    if "bangle" in c.gear and c.trained("Investigation"):
        investigate=best(investigate,R(check((15,20,22,24)[t-1],c.mod("Investigation","int"),10),"定心镯调查保底"))
    from check_sequence import document_options
    floor=10 if ("bangle" in c.gear and c.trained("Investigation") or
                 c.cls=="Rogue" and c.lv>=7 and c.trained("Investigation")) else 1
    for p,reason in document_options(c,(15,20,22,24)[t-1],floor):
        investigate=best(investigate,R(p,reason+"，三份文书共用余量"))
    if floor>1:
        investigate=best(investigate,R(check((15,20,22,24)[t-1],c.mod("Investigation","int"),floor),"同卡三次调查保底"))
    witness=R(0,"缺少可核实的现场证人")
    if t==1 and (familiar_available(c) or c.access("Speak with Animals",ritual=True)):
        witness=R(1,"已到场的使魔或愿意作证的动物")
    if t==2:
        scry=c.access("Scrying")
        if c.access("Clairvoyance") or scry in ("祈愿复制","神圣干预","水晶球"):
            witness=R(1,"使用题内已备法器或免去千金器材的探知来源")
    if t==3 and (c.access("Speak with Dead") or c.intervention):
        witness=R(1,"询问死者或神圣干预复活证人")
    if t==4 and c.access("Scrying"):
        witness=R(1,"探知已亲访的同位面地点")
    permission=R(0,"未取得可验证的回答")
    if t<=2 and c.access("Comprehend Languages",ritual=t==1 or c.ready):
        permission=R(1,"现场文字的字面译文")
    if t==3:
        if c.access("Commune with Nature",ritual=True) or c.access("Commune",ritual=True):
            permission=R(1,"问道自然或通神回答位面门的位置")
        elif mode:=c.access("Contact Other Plane",ritual=True):
            p=ONE if mode=="宗主" else check(15,c.save_mod("int"))
            permission=R(p,"异界探知按实际智力豁免取得回答")
    if t==4 and c.access("Hindsight"):
        permission=R(1,"回望已知地点的历史事件")
    return observe,witness,permission,investigate


def social_panel(c):
    dc=DC[c.t-1]
    civil=skill(c,"Persuasion","cha",dc,allowed=c.ready,action="Influence")
    a=avg(civil,best(civil,skill(c,"Intimidation","cha",dc,allowed=c.ready,action="Influence")))
    plain=skill(c,"Persuasion","cha",dc,allowed=False,action="Influence")
    one=skill(c,"Persuasion","cha",dc,action="Influence")
    second=plain if c.base_access("Wish") and not c.base_access("Enhance Ability") else one
    both=one.p*second.p
    if c.cls=="Rogue" and c.lv==20:
        p=skill(c,"Persuasion","cha",dc,luck=False).p
        both=p*p+2*p*(one.p-p)
    b=R(both,"两名官员各自同意，单次改骰只能补一人")
    court=R(1,"合作证人诚实之域") if c.access("Zone of Truth") else skill(c,"Persuasion","cha",dc+3)
    p=skill(c,"Persuasion","cha",dc+3)
    suggest=route(c,("Suggestion","Mass Suggestion"))
    immediate=R(p.p+(1-p.p)*(1-check(c.dc+int(c.cls=="Sorcerer"),ENEMY[c.t-1])),"谈判失败后可给无害暗示") if suggest else p
    import combat
    # The interlocutor is willing, has a language and is within 30 ft.
    # The announced long-rest window discloses the language's name.
    understood=combat.ROUTE_RULES and (
        c.cls=="Illrigger" and c.window==WINDOWS[-1]
        or c.cls=="Psion" and "XUA2025PsionUpdate" in getattr(c,"key","")
        or c.cls=="Rogue" and c.lv>=3 and getattr(getattr(c,"spec",None),"short","")=="Soulknife"
    )
    form=skill(c,"Persuasion","cha",dc,allowed=False) if c.access("Tongues") else R(0,"不能双向互答")
    oral=skill(c,"Persuasion","cha",dc,allowed=False) if understood else form
    if c.access("Comprehend Languages",ritual=c.ready):
        form=best(form,R(check(dc,2),"译读后由原代理人签署"))
    return a,b,avg(court,immediate),avg(oral,form)


def team_prob(ps,minimum):
    counts=[ONE]
    for p in ps:
        nxt=[Z]*(len(counts)+1)
        for j,q in enumerate(counts):
            nxt[j]+=(1-p)*q;nxt[j+1]+=p*q
        counts=nxt
    return sum(counts[minimum:])


def stealth(c,all_needed=False):
    dc=DC[c.t-1];other=check(dc,0)
    own=skill(c,"Stealth","dex",dc,allowed=c.ready,own_only=True,quiet=True).p
    n=4 if all_needed else 2
    variants=[(team_prob([own]+[other]*3,n),"全员按脚步与掩护判定")]
    if c.access("Pass without Trace") and c.ready:
        mod=c.mod("Stealth","dex");floor=10 if c.cls=="Rogue" and c.lv>=7 and c.trained("Stealth") else 1
        variants.append((team_prob([check(dc,mod+10,floor)]+[check(dc,10)]*3,n),"行动无踪全队同处30尺内"))
    if c.access("Dimension Door"):
        variants.append((team_prob([ONE,ONE,other,other],n),"任意门两人，其余各自过关"))
    if c.access("Teleport") or c.access("Transport via Plants") and c.ready:
        variants.append((ONE,"已知落点或已到访的成对大树"))
    if c.cls=="Paladin" and c.lv>=5:variants.append((team_prob([ONE]+[other]*3,n),"妖精步单一骑手"))
    return R(*max(variants,key=lambda x:x[0]))


def lock(c,dc=None,quiet=False):
    dc=DC[c.t-1] if dc is None else dc
    base=check(dc,5)
    trained=has_tool(c,"Thieves' Tools")
    mod=c.stat("dex")+c.prof*(trained or c.trained("Sleight"))+c.prof*c.expert("Sleight")+5*("gloves" in c.gear)
    floor=10 if c.cls=="Rogue" and c.lv>=7 else 1
    edge=trained and c.trained("Sleight")
    def p(bonus):
        q=check(dc,mod+bonus,floor)
        return adv(q) if edge else q
    own=p(c.genius)
    if c.cls=="Fighter" and c.lv>=2:own=sum(p(i) for i in range(1,11))/10
    if c.cls=="Rogue" and c.lv==20 and 20+mod>=dc:own=1
    if c.ready and has_cantrip(c,"Guidance"):
        own=max(own,sum(p(c.genius+i) for i in range(1,5))/4)
    if not quiet and c.access("Knock"):return R(1,"敲击术，300尺响声在此可接受")
    return R(max(base,own),"工具／共同向导")


def explore(c):
    return stealth(c),stealth(c,True),avg(lock(c),lock(c,quiet=True)),skill(c,"Survival","wis",DC[c.t-1])


def supply(c):
    t=c.t-1;cnt=(4,8,12,20)[t];gallons=(4,12,20,30)[t]
    retrieve=skill(c,"Survival","wis",DC[t]);a=R((1+(cnt-1)*retrieve.p)/cnt,"找回寄存粮")
    if route(c,("Purify Food and Drink","Create Food and Water")):a=R(1,"净化或创造食物")
    if c.access("Goodberry"):a=best(a,R(min(F(11,cnt),ONE),"一份旧粮＋十枚神莓"))
    water=8 if "jug" in c.gear else 0
    if c.access("Create Food and Water"):water+=30
    elif c.access("Create or Destroy Water"):water+=10*max(1,c.rank)
    b=R(min(ONE,F(water,gallons)),"炼金壶淡水／造水术／造粮术")
    qualified=scribe_proficient(c)
    scroll=F(sum(bool(c.base_access(n)) for n in ("Cure Wounds","Shield")),2) if qualified else Z
    gate=R(bool(c.access("Fabricate")),"限时制造整扇栅门")
    rope=R(c.cls=="Artificer" or bool(c.access("Fabricate") or c.access("Creation")),"限时提供新绳或工具")
    craft=avg(R(scroll,"两种委托卷轴"),avg(gate,rope))
    mend=has_cantrip(c,"Mending")
    repair=R(1,"修复术") if mend else best(R(check(DC[t],2),"普通工人"),R(check(DC[t],c.stat("dex")),"手工修补"))
    return a,b,craft,repair


def campaign(c):
    t=c.t-1;dc=DC[t];hearing=skill(c,"Persuasion","cha",dc)
    msg=hearing
    if c.access("Sending"):msg=R(1,"已识别收件人的短讯术")
    if "stones" in c.gear:msg=avg(R(1,"出发前已分配给指定驻军"),msg)
    if t==0:gate=avg(skill(c,"Survival","wis",dc),skill(c,"Athletics","str",dc))
    else:
        same=route(c,("Teleport","Teleportation Circle","Transport via Plants","Word of Recall"))
        where=R(1,same[0]) if same and same[0] in ("Teleport","Teleportation Circle") else R(F(1,2),same[0]) if same else R(0,"无及时长途运送")
        if t>=2:
            jumps=sum(c.slots[6:]) if c.base_access("Teleport") else int(bool(c.base_access("Wish")) or c.greater)
            if "helm" in c.gear:
                jumps+=3
                if "helm" in native_items(c.cls,c.lv,c.variant):
                    jumps+=sum(min(i,3)*n for i,n in enumerate(c.slots,1))
            where=R((3*where.p+min(F(jumps,8),ONE))/4,"单次运送与八岗快速转场按3比1")
        planar=route(c,("Plane Shift","Gate"))
        between=R(1,planar[0]) if planar else R(0,"缺少同日跨位面通路")
        gate=where if t==1 else avg(where,between) if t==2 else R((where.p+2*between.p)/3,"两种位面方向及一处境内替代")
    revival=(("Revivify","Raise Dead","Resurrection","True Resurrection","Reincarnate"),("Raise Dead","Reincarnate","Resurrection","True Resurrection"),
             ("Resurrection","True Resurrection"),("True Resurrection",))[t]
    back=route(c,revival)
    revive=R(1,back[0]) if back else R(0,"在规定死亡期限内无法亲自还魂")
    if t==0:revive=avg(R(fast_distance(c)[0]>=40 or bool(c.access("Healing Word")),"先稳住未死证人"),revive)
    seal=avg(lock(c,dc+3,quiet=False),skill(c,"Persuasion","cha",dc+3))
    return msg,gate,revive,seal


AXES=("自身生存与持续行动","队友防护、救援与恢复","控场与战场分隔","魔法反制与解除","团队增益与行动支援",
      "战术机动与投送","侦察与情报","社交与交涉","环境探索与操作","制造、补给与长期准备","战役级解题")


@lru_cache(None)
def all_panels(c):
    return tuple(fn(c) for fn in (survive_panel,rescue_panel,control_panel,anti_panel,aid_panel,mobil,recon_panel,social_panel,explore,supply,campaign))
