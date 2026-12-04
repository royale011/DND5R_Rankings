"""Monk subclass packages. Every sustained focus schedule fits two encounters."""
from ..model import attack, auto, cantrip, dice, primary, proficiency, save
from .martial_common import attacks, aoe_targets, key_route, mface, route, transform, variant, with_rider, without_ba

AUDIT={
 "Mercy":"伤害之手限每轮一次徒手命中，武艺骰加感知；功力要与疾风／震慑共池。11级疾风内免费次数按感知长休池平分。",
 "Mystic Brews":"肉桂龙饮用需1分钟；休后饮用并花1功力延长至8小时可维持两场。11级蹒跚武僧酒让坚强防御紧随疾风；另付1功力才有醉拳步法一拳。17级醉拳连击同敌每回合只一次。",
 "Shadow":"黑暗术先付魔法动作及1功力，后续才享看穿黑暗的攻击优势；预警另列。真视/盲视的具体首领须另核。",
 "Elements":"元素爆发120尺、2功力、3枚武艺骰的敏捷半伤。17级踏风替代附赠、每敌一次自动伤害；强化打击每回合一次徒手命中。",
 "Mystic Arts":"按术士三分之一法位、感知DC；6级一徒手换戏法，11级震慑命中使其本人法术豁免劣势，17级疾风中的两拳可改一/二环法术。计入两次交换和功力。",
 "Open Hand":"疾风命中后可以敏捷豁免击倒。17级渗透劲用4功力在徒手命中后布置，再交动作或攻击动作里的一击引爆，10d12体质半伤。",
 "Ascendant Dragon":"吐息一换单击，20尺锥或30尺线；11级3枚武艺骰，17级再花1功力可4枚、射程90尺。龙威启动的3d10爆裂限10尺。",
 "Astral Self":"星我手臂附赠消耗功力且初现10尺敏捷豁免造成双武艺骰。11级形体须同时召臂和面具；17级觉醒用5功力，三次主攻均须星我臂。",
 "Kensei":"远程剑圣射击占附赠，长弓为僧武器。6级锐击一次、11级磨砺占附赠且武器不能已有数值加值，17级失手一轮一重掷。",
 "Long Death":"前16级保命、恐惧均无自身直接伤害。17级永亡之触交动作并消耗最多10功力，每点2d10体质半伤，持续以两战总池支付。",
 "Sun Soul":"30尺光弹用敏捷与武艺骰，1功力附赠只给两发。炽热弧击用附赠、火焰之手耗点上限半等级；日轮爆裂150尺，最多8d6体质成功无伤。",
}

def unit(lv, **kw):
    mod=primary(lv)+2*(lv==20)
    return attack(dice(1,mface(lv)),mod,mod+proficiency(lv),weapon="unarmed",**kw)


def focus_used(turn):
    return int(sum(e.get("weapon")=="unarmed" for e in turn)>1)+int(any(e.get("stun") for e in turn))


def routes(spec, lv, lane, base):
    name=spec.short; near=lane.startswith("close"); area=lane.endswith("aoe"); sus=lane.endswith("sustained")
    rounds=3 if sus else 1; limit=lv//2 if sus else lv
    face=mface(lv); num=1+int(lv>=5); pb=proficiency(lv); wis=5 if lv==20 else 3
    dc=8+pb+wis; mod=primary(lv)+2*(lv==20); reach=5 if near else 30
    targets=aoe_targets(lane) if area else 1
    out=[]
    monk=lambda r:r.loadout=="匕首／徒手"
    if name=="Mercy" and near and not area:
        for r in filter(monk,base):
            remain=limit-sum(map(focus_used,r.turns)); free=(wis//2 if sus else wis) if lv>=11 else 0; turns=[]
            for tr in r.turns:
                flurry=sum(e.get("weapon")=="unarmed" for e in tr)>1
                if remain>0 or flurry and free:
                    if flurry and free:free-=1
                    else:remain-=1
                    tr=[with_rider(e,key="伤害之手",dice=dice(1,face),flat=wis)
                        if e.get("weapon")=="unarmed" else e for e in tr]
                turns.append(tr)
            if turns!=r.turns:out.append(variant(r,"伤害之手",turns))
    if name=="Mystic Brews":
        if lv>=6 and not near:
            brew=save(dice(4,face),dc,"dex",targets=targets)
            out.append(route("肉桂龙酒·火焰吐息",[[brew] for _ in range(rounds)],30,
                             "休后喝1分钟，1功力把效果延至8小时，两场内均能用动作反复吐息。"))
        if lv>=11 and near:
            if area and lv>=17:
                strikes=[unit(lv,target=t) for t in range(targets)]
                out.append(route("醉拳连击·游走双敌",[strikes],5,"踏入每个目标5尺限一击，蹒跚酒在另一附赠后接坚强防御。",occupied=0))
            if not area:
                for r in filter(monk,base):
                    for pay in (False,True):
                        remain=limit-sum(map(focus_used,r.turns));turns=[]
                        for tr in r.turns:
                            # Stumbling Monk follows another Bonus Action such as
                            # Flurry. Paying 1 for Patient Defense adds Drunken
                            # Technique even before Intoxicated Frenzy unlocks.
                            additions=[]
                            if pay and remain>0:additions.append(unit(lv));remain-=1
                            if lv>=17:additions.append(unit(lv))
                            turns.append([*tr,*additions])
                        if turns!=r.turns:
                            out.append(variant(r,"蹒跚酒＋醉拳步法"+("／再付功力" if pay else ""),turns,
                                note="11级蹒跚酒让坚强防御紧随疾风；付1额外功力才触发醉拳步法那一拳。17级另有实际游走时每目标一次。"))
    if name=="Shadow" and not area:
        for r in filter(monk,base):
            affordable=limit>sum(map(focus_used,r.turns))
            if not affordable:continue
            edged=[attacks(tr,lambda e:dict(e,edge=True)) for tr in r.turns]
            # Darkness occupies only the Magic action; 2024 monk can still
            # make unarmed bonus attacks that turn with no Attack prerequisite.
            if sus:
                ba=[e for e in edged[0] if e.get("weapon")=="unarmed"]
                out.append(variant(r,"黑暗术冷启动",[ba,*edged[1:]],conc=True))
            out.append(variant(r,"预施黑暗术",edged,setup=True,conc=True))
    if name=="Elements":
        if lv>=6 and not near:
            burst=save(dice(3,face),dc,"dex",targets=targets)
            turns=[[burst] if i<limit//2 else [attack(dice(1,6),mod,pb+mod)] for i in range(rounds)]
            out.append(route("元素爆发",turns,120,"每次2功力；法术不用专注，成功减半。"))
        if near and lv>=17:
            if area:
                out.append(route("踏风步·毁灭步伐",[[auto(dice(1,face),targets=targets)]],5,
                                 "实际进入每名敌人5尺；放弃同一附赠的疾风攻击。",occupied=0.5))
            else:
                out+=transform(base,"元素调谐·强化打击",lambda tr,i,r:[with_rider(e,key="强化打击",dice=dice(1,face))
                           if e.get("weapon")=="unarmed" else e for e in tr],accepts=monk)
    if name=="Open Hand" and near and not area:
        def topple(tr,i,r):
            if sum(e.get("weapon")=="unarmed" for e in tr)<2:return tr
            punches=[dict(e,topple=dc,toppleStat="dex",proneAdv=True) for e in tr if e.get("weapon")=="unarmed"]
            return [*punches,*[dict(e,proneAdv=True) for e in tr if e.get("weapon")!="unarmed"]]
        out+=transform(base,"疾风击倒后主攻",topple,accepts=monk)
        if lv>=17:
            for flurry in (False,True):
                remain=limit; turns=[]
                for i in range(rounds):
                    use=remain>=4
                    if use:remain-=4
                    fist=unit(lv); palm=save(dice(10,12),dc,"con",ifHit=True)
                    main=[fist,palm,dict(fist,ifMiss=True)] if use else [fist]*num
                    # Once started with an unarmed strike, substitute the next
                    # attack (same Attack action) to end the vibrations.
                    bonus=3 if flurry and remain>0 else 1
                    if bonus>1:remain-=1
                    turns.append(main+[fist]*bonus)
                out.append(route("渗透劲"+("＋疾风" if flurry else ""),turns,5,"命中徒手后换掉一击引爆；失手正常打第二击。",spend=True))
    if name=="Ascendant Dragon":
        n=2+int(lv>=11); dist=30
        if lv>=17:n=4;dist=90
        b=save(dice(n,face),dc,"dex",targets=targets)
        if area:
            out.append(route("一换龙之吐息",[[b]],15 if near else dist,
                             "替换一次攻击，按锥/线摆位；增强吐息另1功力。"))
            if lv>=17 and near:
                out.append(route("一换吐息＋龙威爆发",[[b,save(dice(3,10),dc,"dex",half=False,targets=targets)]],
                                 10,"一击及附赠共同支付，一次免费龙威，用尽再花3功力。",spend=True))
        elif not near:
            other=attack(dice(1,6),mod,pb+mod,weapon="main")
            turns=[[b]+[other]*(num-1) if i<pb//(2 if sus else 1) else [other]*num for i in range(rounds)]
            out.append(route("吐息＋短弓",turns,dist,"短弓主攻仅保留未被吐息替换的攻击次。"))
    if name=="Astral Self" and near:
        wave=save(dice(2,face),dc,"dex",half=False,targets=targets)
        if area:
            out.append(route("星我手臂初现",[[wave]],10,"1功力附赠召唤，每敌独立敏捷豁免，成功零。",occupied=.5))
        else:
            for awake in (False,True) if lv>=17 else (False,):
                cost=5 if awake else 1+int(lv>=11); remain=limit-cost
                if remain<0:continue
                f=unit(lv)
                if lv>=11:f=with_rider(f,key="星我强化",dice=dice(1,face))
                turns=[]
                for i in range(rounds):
                    seq=[f]*(3 if awake else num)
                    if i==0:seq=[wave,*seq]
                    elif remain:seq.extend([f]*(2+int(lv>=10)));remain-=1
                    else:seq.append(f)
                    turns.append(seq)
                out.append(route("觉醒星我" if awake else "星我手臂",turns,10,"首轮附赠显现，后续才可使用疾风。"))
    if name=="Kensei" and not area:
        for sharp in (0,3) if lv>=11 else (0,):
            remain=limit-sharp; tr=[]
            if remain<0:continue
            for i in range(rounds):
                ranged_bonus=not near and (not sharp or i>0)
                die=max(face,8 if not near else 10)
                e=attack(dice(1,die)+(dice(1,4) if ranged_bonus else []),mod+sharp,pb+mod+sharp,
                         weapon="main",rerollFirstMiss=lv>=17)
                if lv>=6 and remain:
                    e=with_rider(e,key="锐击",dice=dice(1,face));remain-=1
                turn=[e]*num
                if near and (not sharp or i):
                    flurry=remain>0
                    turn.extend([unit(lv)]*(2+int(lv>=10) if flurry else 1))
                    remain-=int(flurry)
                tr.append(turn)
            out.append(route("剑圣长剑" if near else "剑圣长弓",tr,5 if near else 150,
                             "长剑双手/长弓择合法骰；磨砺不叠武器+值。",kit="磨砺武器" if sharp else "剑圣武器"))
    if name=="Long Death" and lv>=17 and near and not area:
        remain=limit;turns=[]
        for i in range(rounds):
            k=min(10,remain);remain-=k
            tr=([save(dice(2*k,10),dc,"con")] if k else [unit(lv)]*num)
            tr.append(unit(lv))
            turns.append(tr)
        out.append(route("永亡之触",turns,5,"每功力2d10、每次至多10点；2024武艺附赠仍可用。",spend=True))
    if name=="Sun Soul":
        if not near and not area:
            bolt=attack(dice(1,face),mod,pb+mod)
            out.append(route("辉日弹",[[bolt]*(num+2) if i<limit else [bolt]*num for i in range(rounds)],30,
                             "攻击动作使用光弹后1功力发动附赠两发。"))
        if lv>=6 and near:
            if area:
                flame=save(dice(lv//2+1,6),dc,"dex",targets=targets)
                out.append(route("炽热弧击·燃烧之手",[[flame]],15,"攻击动作后再用附赠，环位为花费功力减一。",spend=True,occupied=.5))
            else:
                tr=[];remain=limit
                for _ in range(rounds):
                    k=min(lv//2,remain)
                    if k>=2:
                        tr.append([unit(lv)]*num+[save(dice(k+1,6),dc,"dex")]);remain-=k
                    else:tr.append([unit(lv)]*(num+1))
                out.append(route("炽热弧击",tr,15,"首击后附赠施放；有功力才可再次付费。",spend=True))
        if lv>=11 and not near:
            for size in (2,8):
                orb=save(dice(size,6),dc,"con",half=False,targets=targets)
                seq=[[orb if size==2 or i<limit//3 else save(dice(2,6),dc,"con",half=False,targets=targets)] for i in range(rounds)]
                out.append(route("日轮爆裂",seq,150,"0或3功力：2d6或8d6，成功无伤。",spend=size==8))
    if name=="Mystic Arts":
        from .shared import expanded_spells
        from ..model import spell_data
        names={key for key,(_,owners) in spell_data().items() if "Sorcerer" in owners}
        extra=expanded_spells("Monk",lv,lane,names,casting=wis,slot_class="EldritchKnight")
        out+=extra
        if lv>=6 and area:
            spell=save(dice(cantrip(lv),6),dc,"dex" if not near else "con",half=False,targets=targets,spell=True)
            out.append(route("一换术士范围戏法",[[spell]],5 if near else 60,"攻击动作一徒手换术士戏法，余下独立单体伤害不入范围。"))
            if lv>=17:
                low=save(dice(4 if near else 3,6 if near else 8),dc,"dex" if near else "con",targets=targets,spell=True)
                out.append(route("一换戏法＋疾风两拳换法术",[[spell,low]],15 if near else 60,
                                 "一换酸液/雷霆，另付疾风1功力及2环位，两拳换燃烧之手/粉碎音波。",spend=True))
                if near:
                    mark=dict(unit(lv),stun=dc,markSpellTurn=True,markOnly=True)
                    out.append(route("震慑＋一换戏法＋疾风换二环",[[mark,spell,low]],5,
                                     "先以本人一拳命中并发动震慑；只该受击者对本轮后续法术豁免劣势，首拳不记群伤。",spend=True))
        if lv>=6 and not area:
            for r in filter(monk,base):
                turns=[]
                for tr in r.turns:
                    c=dict(tr[0],dice=tr[0]["dice"]+dice(cantrip(lv)-1,8)) if near else attack(dice(cantrip(lv),10),0,pb+wis)
                    turns.append([c,*tr[1:]])
                out.append(variant(r,"一拳换术士戏法",turns,note="近距轰雷剑只计初击，远程火焰箭。"))
            if lv>=17:
                from ..model import budget
                pool=[s for s in budget("EldritchKnight",lv,sus) if s>=2]
                cap=min(len(pool),rounds)
                for r in filter(monk,base):
                    if "疾风" not in r.name and near:continue
                    remaining=limit; turns=[]
                    for i,t in enumerate(r.turns):
                        if i>=cap or remaining<1:
                            # If not paying for Flurry, only its single regular
                            # unarmed BA is affordable here.
                            if near and remaining==0:
                                retained=without_ba(list(t),i,r,lv,"Monk")+[unit(lv)]
                            else:
                                retained=list(t);remaining=max(0,remaining-focus_used(retained))
                            turns.append(retained);continue
                        remaining-=1
                        if near:
                            # Attack-action unarmed hit may trigger Stunning
                            # Strike. Replace its other attack with Booming Blade
                            # and two of the three Flurry punches with Shatter.
                            first=unit(lv)
                            if remaining:
                                remaining-=1;first=dict(first,stun=dc,markSpellTurn=True)
                            blade=attack(dice(1,face)+dice(cantrip(lv)-1,8),mod,pb+mod,weapon="main",cantrip=True)
                            blast=save(dice(3,8),dc,"con",spell=True)
                            # When Nick is legal, the cantrip weapon attack is
                            # a spell's attack: it cannot activate the Light
                            # property as an attack of the Attack action.
                            turns.append([first,blade,blast,unit(lv)])
                        else:
                            # Declare Flurry, replace two unarmed strikes with
                            # Scorching Ray; its third fist cannot reach the
                            # remote foe. Main action fires a Sorcerer cantrip
                            # and a shortbow attack, neither requiring Nick.
                            bolt=attack(dice(cantrip(lv),10),0,pb+wis)
                            bow=attack(dice(1,6),mod,pb+mod,weapon="main")
                            ray=attack(dice(2,6),0,pb+wis,count=3)
                            turns.append([bow,bolt,ray])
                    out.append(variant(r,"疾风两拳换二环",turns,spend=True,reach=5 if near else 80,
                                       note="1功力发动疾风，三拳中两拳改施二环；每个这样的回合只花1个法术位。"))
    return [*base,*out]
