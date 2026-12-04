"""D&D Beyond package 316 and the actual attack exchanged for Tactical Combatant."""
from dataclasses import replace
from dpr.resource_matrix.model import Access,auto,dice
from extension_damage_features import row
from extension_damage_tactics import allied_weapon
from extension_damage_weapons import attack_event
from warlord_pack import assets

def eligible(subject):
    return subject.cls=="Warlord" and subject.book=="KibblesWarlordPlayerPack"

def additional(s,lane,prior):
    if not eligible(s.subject) or s.lv<4 or lane not in ("close_burst","close_sustained") or getattr(s.person,"source_feat","")!="Tactical Combatant":return prior
    if "Tactical Combatant" not in assets("feat"):raise ValueError("来源316缺少Combat Help/Varied Tactics")
    hand=attack_event(s,True)
    if not hand:return prior
    n=3 if lane.endswith("sustained") else 1;remaining=max(0,s.person.attacks-1)
    e=hand[2];mod=3+int(s.lv>=4)+int(s.lv>=8);extra=[]
    ally=allied_weapon(s,True,"allyReaction")
    for participants in (1,2):
        scale=Access(allies=participants)
        delta=[auto(dice(1,8),mod,extHelpDelta=s.pb+mod,extHelpMod=mod,extHelpDie=8,offTurn=True,
                    sourceGrantedActor=True,pet=True,deployedActor=True) for _ in range(participants)]
        owner=[dict(e,count=remaining)] if remaining else []
        if n==3:
            extra.append(row("Tactical Combatant／"+str(participants)+"名同伴的普通一击净增",
                     [[*owner,*delta] for _ in range(n)],10,access=scale,
                     note="本人购买通用专长并换出一击。两名盟友必须各有一次本来未取得优势的实际攻击；逐对d20只归因优势净增。"))
            if remaining:
                own=[dict(e,count=remaining-1)] if remaining>1 else []
                seq=[*own,dict(allied_weapon(s,True),edge=True,offTurn=True),*delta[1:]]
                extra.append(row("Tactical Combatant＋Battlefield Presence／实给一击并协助", [seq for _ in range(n)],10,
                     access=scale,note="用两次不同的本职攻击分别发动协助与战地风姿。授予的一击已含优势，同一枚优势不会再加到盟友的普通攻击上。"))
        if s.has("Imperative Order") and s.data["leadTurn"]>=2:
            points=s.data["lead"];seq=[]
            for i in range(n):
                turn=list(owner)
                if 2*(i+1)<=points:
                    turn.append(dict(ally,edge=True,ownTurn=True,ownerTurnReaction=True))
                    if participants==2 and n==3:turn.append(delta[1])
                seq.append(turn)
            extra.append(row("Tactical Combatant＋Imperative Order／受助盟友即刻反应",seq,10,
                 access=replace(scale,spend=1),note="同一回合内另付附赠、两枚领袖骰及盟友反应，才能把受助实击记入军阀单回合爆发。"))
    return [*prior,*extra]
