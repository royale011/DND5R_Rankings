"""Rogue subclass routes; turn-limited Sneak Attack and target identity matter."""
from functools import lru_cache
from statistics import median

from ..model import Access, attack, auto, cantrip, dice, primary, proficiency, save
from .martial_common import aoe_targets, attacks, key_route, route, transform, variant, with_rider

AUDIT={
 "Arcane Trickster":"三分之一法师法表；隐形施法才触发诡术伏击，准备分支单列。13级法师之手的绊摔、17级偷法不凭空增加常规目标。",
 "Assassin":"首轮偷袭附上游荡者等级，无须目标尚未行动；优先先攻只影响优势。17级死亡打击由目标体质豁免决定倍伤。独立的毒伤须先牺牲偷袭骰。",
 "Inquisitive":"洞察战斗附赠对抗欺瞒取得独立偷袭，17级在获胜才增3d6；与稳定瞄准的附赠冲突，即使判定失败仍可凭其他合法条件偷袭。",
 "Mastermind":"附赠协助的优势属于盟友；转嫁攻击、身份和社交能力均不直接改变本人对基准目标造成的伤害。",
 "Phantom":"RHW哀嚎须自己的回合真正造成偷袭，并指定第二个目标。9级饰品可替次数，17级同一份哀嚎可伤两敌；纯单体无第二目标。",
 "Scion of the Three":"嗜血限当前已浴血且存活的目标、30尺、个人反应；自己回合触发不会再得一次偷袭。13级光环须先有浴血触发，17级偷袭骰1、2视同3。",
 "Scout":"17级瞬息打击另占附赠，攻击动作才触发，同目标不重复偷袭。双目标逐个核准偷袭资格，异目标第二次偷袭须该目标独立满足条件。",
 "Soulknife":"念刃在60尺内攻击；附赠第二把需要另一只空手并占用自己的附赠。9级寻的骰只在挽回失手时消耗，不能把两把都当稳定瞄准。",
 "Swashbuckler":"WoW版独斗5尺满足偷袭，与稳定瞄准竞争的自由附赠可用于第二武器。17级大师决斗者在该次偷袭后追加一次普通攻击，无额外偷袭。",
 "Thief":"快手把物品的魔法动作移到附赠；职业归因仅计该动作压缩带来的可部署收益。17级首轮两个独立回合，第二回合可再偷袭；单回合爆发只取第一个。",
}

@lru_cache(None)
def opponent_deception(cr):
    from ..model import read
    bonuses=[]
    for mon in read("bestiary/bestiary-xmm.json")["monster"]:
        if mon["source"]!="XMM":continue
        rating=mon["cr"]
        if (rating.get("cr") if isinstance(rating,dict) else rating)!=cr:continue
        bonuses.append(int(mon.get("skill",{}).get("deception",(mon["cha"]-10)//2)))
    return median(bonuses)


def rogue_attack(lv, near, *, edge=False, lone=False):
    mod=primary(lv)
    return attack(dice(1,6 if not near else 8),mod,mod+proficiency(lv),weapon="main",
                  mastery="vex",edge=edge,elf=lv>=4,first=dice((lv+1)//2,6),sneakAdv=not lone)


def routes(spec, lv, lane, base):
    name=spec.short; near=lane.startswith("close"); area=lane.endswith("aoe"); sus=lane.endswith("sustained")
    rounds=3 if sus else 1; pb=proficiency(lv); mod=primary(lv); sneak=(lv+1)//2
    reach=5 if near else 80; mental=2+sum(lv>=x for x in (10,12,16))
    labels=("刺剑","轻弩／短弓")
    actual=lambda r:r.loadout in labels
    out=[]
    if name=="Assassin" and not area:
        def opening(tr,i,r):
            if i:return tr
            return [with_rider(dict(e,deathStrike=8+pb+mod if lv>=17 else 0),key="突袭",flat=lv,sneak=True)
                    if e.get("first") else e for e in tr]
        out+=transform(base,"刺杀首轮",opening,accepts=actual)
        if lv>=13:
            for r in [*filter(actual,base),*out]:
                turns=[]
                for i,t in enumerate(r.turns):
                    seq=[]
                    for e in t:
                        if not e.get("first"):seq.append(e);continue
                        e=dict(e,first=dice(sneak-1,6))
                        seq.append(with_rider(e,key="浸毒武器",dice=dice(2,6),crit=False,sneak=True,afterAttack=True,
                                              dc=8+pb+mod,stat="con"))
                    turns.append(seq)
                out.append(variant(r,"诡诈打击·毒",turns))
    if name=="Inquisitive" and not area:
        # The target's Deception check is not an ability save. Use the monster
        # sample's CHA modifier and the rogue's Insight expertise (WIS 14).
        from ..model import targets
        cha=opponent_deception(targets()[lv,lane]["cr"])
        win=sum(i+2+2*pb>j+cha for i in range(1,21) for j in range(1,21))/400
        for r in filter(actual,base):
            seq=[]
            for i,t in enumerate(r.turns):
                tr=[]
                for e in t:
                    if not e.get("first"):tr.append(e);continue
                    # An opposed victory lasts a minute; only at later turns can
                    # Steady Aim be added. Conditional rider shares the same check.
                    a=dict(e,edge=False if i==0 else e.get("edge",False),insightChance=win)
                    if lv>=17:a["insightDice"]=dice(3,6)
                    tr.append(a)
                seq.append(tr)
            out.append(variant(r,"洞察战斗",seq))
    if name=="Phantom" and area:
        e=rogue_attack(lv,near,edge=True)
        e["link"]={"kind":"splash","dice":dice((sneak+1)//2,6),"requiresSneak":True}
        if lv>=17:e=with_rider(e,key="死亡之友",dice=dice((sneak+1)//2,6),sneak=True,crit=False)
        out.append(route("稳定瞄准＋亡者哀嚎",[[e]],reach,"用附赠瞄准，真正偷袭后再伤第二人；只按两个目标封顶。",occupied=0))
    if name=="Scion of the Three":
        improved=lambda e:dict(e,first=dice(sneak,6,3)) if lv>=17 and e.get("first") else e
        if not area:
            for r in filter(actual,base):
                tr=[]
                for i,t in enumerate(r.turns):
                    seq=[improved(e) for e in t]
                    if i<max(1,mental//(2 if sus else 1)):
                        seq.append(attack(dice(1,8),mod,pb+mod,weapon="main",ifBloodied=True,onAttempt="嗜血"))
                        if lv>=13:seq.append(auto([],flat=mental,ifChanceFlag="嗜血"))
                    tr.append(seq)
                out.append(variant(r,"嗜血反应",tr,reach=min(30,r.reach)))
                if lv>=17 and not near:
                    out.append(variant(r,"杀意",[[improved(e) for e in t] for t in r.turns]))
        elif lv>=13:
            e=rogue_attack(lv,near,edge=True)
            e["markOnly"]=True
            # An earlier source must actually leave the triggering enemy bloodied.
            # This branch models self-trigger; don't assume a teammate can do it on R1.
            out.append(route("嗜血·恶意灵光",[[improved(e),auto([],flat=mental,targets=aoe_targets(lane),ifBloodied=True)]],
                             5 if near else 30,"满血开局，自己先打到浴血才启动；全额首击只作前置。",occupied=0))
    if name=="Scout" and lv>=17:
        if area:
            a=rogue_attack(lv,near)
            # Without a qualifying source a second target gets only its base hit.
            second=dict(a,target=1,independentFirst=True)
            out.append(route("瞬息打击·两名敌人",[[a,second]],reach,"同一攻击动作及附赠，第二目标独立判定偷袭。",occupied=0))
            aided=route("瞬息打击·各有邻接盟友",[[dict(a,sneakAdv=False),dict(second,sneakAdv=False)]],reach,
                        "两个目标各贴一名友方或同一盟友同时贴两个，独立偷袭。",occupied=0)
            out.append(aided.variant(access=Access(allies=1)))
        else:
            a=rogue_attack(lv,near)
            out.append(route("瞬息打击·同敌",[[a,dict(a,first=a["first"])] for _ in range(rounds)],reach,
                             "攻击动作后额外一击，连续命中不重复偷袭；首刀Vex只给下次。"))
    if name=="Soulknife" and not area:
        f=6+2*sum(lv>=a for a in (5,11,17))
        for aim in (False,True):
            e=rogue_attack(lv,near,edge=aim)
            e=dict(e,dice=dice(1,6),weapon="psychic",boostMissDie=f if lv>=9 else 0,boostMissUses=pb if sus else 2*pb)
            off=dict(e,dice=dice(1,4),edge=False)
            tr=[[e] if aim else [e,off] for _ in range(rounds)]
            out.append(route("念刃瞄准" if aim else "双念刃",tr,5 if near else 60,"持两空手，瞄准与副刃二选一。"))
    if name=="Swashbuckler" and near and not area:
        a=rogue_attack(lv,True,lone=True)
        light=dict(a,dice=dice(1,6))
        turns=[]
        for i in range(rounds):
            seq=[light,dict(light,flat=0,weapon="off",mastery="")]
            if lv>=17:seq.append(attack(dice(1,6),mod,pb+mod,weapon="main",ifSneak=True))
            turns.append(seq)
        out.append(route("独斗／两把轻武器",turns,5,"单一目标，双方5尺内无其他生物，不花附赠瞄准。"))
        if lv>=17:
            for r in filter(actual,base):
                seq=[[*t,attack(dice(1,8),mod,pb+mod,weapon="main",ifSneak=True)] for t in r.turns]
                out.append(variant(r,"大师决斗者",seq))
    if name=="Thief":
        if sus and lv>=17:
            for r in filter(actual,base):
                first=list(r.turns[0])
                second=[dict(first[0],newOwnerTurn=True),*first[1:]]
                out.append(variant(r,"窃盗本能",[[*first,*second],*r.turns[1:]],note="第二回合出现在首轮先攻−10；按回合重置偷袭。"))
        if lv>=5 and not near:
            bead=save(dice(8,6),15,"dex",targets=aoe_targets(lane) if area else 1)
            if area:
                # Necklace's Utilize/Magic action type varies by item. The
                # classic bead is a Magic action in the 2024 DMG.
                out.append(route("快手·火球项链",[[bead]],60,"以附赠使用火球项链；仍保留本职攻击动作。",occupied=0,gear=1))
            else:
                shot=rogue_attack(lv,False)
                seq=[[shot,bead]]+[[rogue_attack(lv,False,edge=True)] for _ in range(rounds-1)]
                out.append(route("快手火珠＋攻击",seq,60,"投珠占附赠，不能同回合稳定瞄准；一枝箭视Vex独立判偷袭。",gear=1))
        if lv>=13 and not near:
            # Reliable Talent + Arcana expertise gives a known success floor
            # for a thief that has personally bought a 9th-level spell scroll.
            check_floor=10+mental+2*pb
            chance=1. if check_floor>=19 else sum(max(d,10)+mental+2*pb>=19 for d in range(1,21))/20
            meteor=save(dice(40,6),19,"dex",targets=aoe_targets(lane) if area else 1,triggerChance=chance)
            if not sus:
                out.append(route("快手·九环流星爆卷轴",[[meteor]],5280,"传奇消耗品；魔法物品专家用智力奥秘检定，专精加可靠才能。",gear=2,spend=True,occupied=0))
    if name=="Arcane Trickster":
        from .shared import expanded_spells
        from ..model import spell_data
        names={n for n,(_,owners) in spell_data().items() if "Wizard" in owners}
        expanded=expanded_spells("Rogue",lv,lane,names,casting=mental,slot_class="EldritchKnight")
        out+=expanded
        if lv>=9:
            for r in expanded:
                if not any(e["kind"]=="save" for e in r.turns[0]):continue
                tr=[[dict(e,saveDisadv=True) if e["kind"]=="save" else e for e in r.turns[0]],*r.turns[1:]]
                out.append(variant(r,"诡术伏击／已隐匿",tr,setup=True))
    return [*base,*out]
