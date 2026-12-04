"""Named source attacks, their actual trigger, and shared hit/damage windows on inherited classes."""
from dataclasses import replace
from dpr.resource_matrix.model import Access,Route,attack,save,dice,targets
from .cards import same_actions


def source_routes(sheet,lane,root):
    from extension_damage_weapons import attack_event,rider
    from extension_damage_spells import fallback
    named={r["name"]:r for r in sheet.effects if r.get("kind") in ("damage","rider","bonusAttack","attackAdv")}
    if not named:return []
    close=lane.startswith("close");aoe=lane.endswith("aoe");sust=lane.endswith("sustained");nr=3 if sust else 1
    lv=sheet.lv;pb=sheet.pb;cnt=targets()[lv,lane]["count"];out=[]
    def put(n,tr,rng,ex=Access(),kit="职业特性",note="",conc=False):
        if close!=(rng<=15) or not tr:return
        out.append(Route(n,tr,ex,rng,note or n,kit,conc=conc))
    if "Unarmed Expert" in named and close and not aoe:
        mod=sheet.stat("str");number=1+sum(lv>=s for s in (5,11,20))
        for hand in (6,8):
            for surge in (0,1):
                e=attack(dice(1,hand),mod,pb+mod,attackAbility="str",actionEconomy="attack")
                put("Unarmed Expert／"+("双手空" if hand==8 else "持盾或武器"),[[dict(e,count=number*(1+int(surge and not i)))] for i in range(nr)],
                    5,Access(surge),"徒手","两手均未持盾或武器才由d6变d8。动作如潮另付一次，徒手不继承武器附魔。")
    if "Brute Force" in named and not aoe:
        f=10 if lv>=20 else 8 if lv>=16 else 6 if lv>=10 else 4
        for row in root:
            seq=[];changed=False
            for turn in row.turns:
                tr=[]
                for e in turn:
                    if e.get("kind")=="attack" and e.get("weapon") in ("main","off") and not any(e.get(t) for t in ("pet","deployedActor","simulacrumActor")):
                        # Proficiency is a prerequisite. Use the registered weapon's
                        # damage roll so the additional die doubles on the same crit.
                        e=dict(e,dice=e["dice"]+dice(1,f));changed=True
                        if "Devastating Critical" in named and e.get("crit",20)==20:
                            e["nat"]=e.get("nat",0)+lv
                    tr.append(e)
                seq.append(tr)
            if changed:out.append(row.variant(name=row.name+"／Brute Force",turns=seq))
    if "Poison Strike" in named and not aoe:
        strike=attack_event(sheet,close)
        if strike:
            _,reach,e=strike
            # Both effects share a key and one charge. The advantage-qualified
            # maximum is tried first; a single hit cannot receive them both.
            key="Poison Strike／same one piece"
            e=rider(e,key,[],flat=20+lv,crit=False,eachHit=False,charges=1,requiresAdvantage=True,afterAttack=True)
            e=rider(e,key,dice(2,10),flat=lv,crit=False,charges=1,afterAttack=True)
            put("Poison Strike／武器命中后的独立毒伤",[[dict(e,count=sheet.person.attacks)] for _ in range(nr)],reach,
                Access(1),note="先付附赠与一次引导，限此把武器或一发弹药10轮内的下一命中。毒伤在攻击之后，不跟随重击翻倍。")
    if "Ride the Rails" in named and not close:
        face=12 if lv>=15 else 10 if lv>=10 else 8 if lv>=5 else 6
        amount=save(dice(3,face),sheet.dc,"wis",half=False,targets=min(cnt,2),castFeature="Ride the Rails")
        back,_=fallback(sheet,lane)
        for pay in (0,1):
            legal=1+sum(slot>=3 for slot in sheet.budget(sust or not pay))
            if not pay and not sheet.pool:legal=0
            if legal:put("Ride the Rails／120尺线内",[[amount] if n<legal else ([] if aoe else [back]) for n in range(nr)],120,
                         Access(pay),note="一次/长休；再用须花实际三环以上槽。按既有双目标直线几何，整组仍以三目标HP计。")
    if "Create Void" in named:
        if not close:
            e=save(dice(1,8),sheet.dc,"dex",half=True,targets=cnt,flat=lv,castFeature="Create Void")
            back,_=fallback(sheet,lane);pool=(1+int(lv>=6)+int(lv>=18)) if sheet.key.startswith("Wizard/Theurgy/") else 2+int(lv>=6)+int(lv>=18)
            for pay in (0,1):
                uses=pool if pay and not sust else pool//2
                if uses:put("Create Void／一次附赠引导",[[e] if aoe and i<uses else [] if aoe else ([back,e] if i<uses else [back])
                              for i in range(nr)],60,Access(pay),kit="原文附赠范围" if aoe else "职业特性",note="消耗当次附赠和一次实际引导，15尺半径真实豁免，成功半伤。")
    if "Elemental Arrows" in named and not close and not aoe:
        for r in root:
            if not any(e.get("weaponType") in ("longbow","shortbow") for t in r.turns for e in t):continue
            seq=[]
            for i,t in enumerate(r.turns):
                tr=[]
                for e in t:
                    if not i and e.get("actionEconomy")=="bonus":continue
                    if e.get("weaponType") in ("longbow","shortbow") and not e.get("pet"):
                        e=dict(e,dice=e["dice"]+dice(1,6))
                    tr.append(e)
                seq.append(tr)
            out.append(r.variant(name=r.name+"／Elemental Arrows",turns=seq,ledger=r.ledger+" 第一个附赠动作给弓附能，持续一分钟。"))
    return out

STRICT_HANDLERS={"Unarmed Expert","Brute Force","Devastating Critical","Poison Strike","Ride the Rails","Create Void","Elemental Arrows",
                 "Ancient Companion","K.O.","Spellguard Strike","Technovirus","Gunfighter Form"}

def legitimate_rows(sheet,lane):
    from extension_damage_features import direct
    from .printed_combat import DIRECT
    raw=direct(sheet,lane);catalog={r["name"]:r for r in sheet.effects if r.get("kind")=="damage"}
    rows=[]
    for r in raw:
        e=catalog.get(r.name)
        if e is None:rows.append(r);continue
        if r.name in STRICT_HANDLERS or r.name in DIRECT:continue
        # A listed damage amount alone is neither an automatic hit nor proof of
        # the presence of a target/companion or a newly invented extra action.
        if e.get("on") in ("unarmedHit","weaponHit","rangedAttack","meleeSpellHit","spellAttack","allyFirstHit","creatureEndsTurn"):
            continue
        if e.get("condition") and e.get("condition") not in ("",None):continue
        if e.get("save") or e.get("on") in ("automaticDamage","noSave"):
            rows.append(r)
    return rows
