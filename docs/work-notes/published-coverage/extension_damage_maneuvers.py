"""Valda's published Risk reserve and the restricted additional bonus action at level 18."""
from dataclasses import replace
from dpr.resource_matrix.model import Access
from extension_damage_contracts import owner_hit
from books import assets


def additional(s,lane,prior):
    if s.cls!="Gunslinger" or s.lv<2:return prior
    near=lane.startswith("close");n=3 if lane.endswith("sustained") else 1
    pool,face=s.data["risk"];arms=assets("ValdaGunslinger","baseitem")
    ranged={name.casefold() for name,v in arms.items() if v.get("range")}
    out=[]
    if s.lv>=18 and s.has("Deft Maneuver") and s.has("Fan the Hammer [Maneuver]") and s.arm=="pistol" and not lane.endswith("aoe"):
        for r in prior:
            if r.access.gear or r.access.spend or r.loadout!="弓" or "Automatic" in r.name:continue
            first=next((e for e in r.turns[0] if owner_hit(e) and e.get("weaponType") in ("pistol","revolver","handgun")),None)
            if not first:continue
            weapon=next((a for a,v in arms.items() if a.casefold()==first["weaponType"]),None)
            item=arms.get(weapon,{});clip=item.get("reload") or 1000;available=clip;seq=[]
            if not isinstance(clip,int):continue
            for i,tr in enumerate(r.turns):
                main=[e for e in tr if e.get("actionEconomy")!="bonus"]
                shots=sum(e.get("count",1) for e in main if owner_hit(e))
                if available<shots+2:available=clip
                if available<shots:break
                extra=min(2,available-shots)
                paid=dict(first,count=extra,actionEconomy="bonus",disadv=True,noAdv=True)
                seq.append([*main,*([paid] if extra else [])]);available-=shots+extra
            if len(seq)==n:out.append(r.variant(name="Deft Maneuver／专用附赠Fan the Hammer＋普通装填／"+r.name,turns=seq,
                       access=replace(r.access,spend=1),ledger="用实际非双手手枪并保持另一手空闲。每回合Risk只买一次范宁，两发始终劣势；需装填时收费到普通附赠。"))
    for r in list(prior)+out[:]:
        if "License to Kill" in r.name or "Headshot／保留额外" in r.name:continue
        reserved=n if any(tag in r.name for tag in ("Fan the Hammer","Ricochet","Liar's Dice","Lay Down the Law")) else 0
        if "Magic Bullet" in r.name or "Showdown" in r.name:reserved+=1
        budget=max(0,pool-reserved)
        if not budget:continue
        seq=[];changed=False
        for tr in r.turns:
            turn=[]
            for e in tr:
                fired=owner_hit(e) and e.get("weaponType","") in ranged and not e.get("markOnly")
                if fired:
                    e=dict(e,extGrazingBudget=budget,extGrazingDie=face,extGrazingMod=s.stat("dex"));changed=True
                turn.append(e)
            seq.append(turn)
        if changed:out.append(r.variant(name="Grazing Shot／"+r.name,turns=seq,
                 ledger=r.ledger+" 只有最终确实失手时，才花剩余Risk一次；每回合至多一次，仅Risk骰与敏捷。"))
    return [*prior,*out]
