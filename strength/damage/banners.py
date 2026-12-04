"""The four source-316 rods, retaining real hands, range, paid dice and turn boundaries."""
from collections import Counter
from dataclasses import dataclass,replace
from fractions import Fraction
from functools import cache
from itertools import product
from .store import LANES,legacy_imports
from dpr.resource_matrix.model import Access,Route,attack,auto,dice
from .cards import same_actions

@cache
def policy(identity,level,gear,related=False,weapon_kit="ranged",excluded=(),inventory=None):
    legacy_imports()
    from warlord_banner_profiles import dpr_choices
    return dpr_choices(identity,level,gear,related=related,weapon_kit=weapon_kit,excluded=excluded,inventory=inventory)


def range_ft(base,feature,action,flags,*,chieftain15=False,dreadlord15=False):
    defaults={"Warcry","Rallying Mark","Urgent Orders","Helpful Word"}
    if chieftain15 and feature in defaults:base*=2
    if dreadlord15 and feature in ("Make it Excruciating","Don't Touch That","Are You Sure?"):base*=2
    if base is not None and base>5 and "command" in flags and action in ("action","bonus","reaction"):base*=2
    return base


def dice_paths(pool,cap,turns,*,everlasting=True,count_first=0,rest_after=(),base_total=None,spends=None):
    """Exact probability of realized spends. Future d4 results never inform earlier decisions.

    count_first records actual earlier expenditure. A new battle does not refresh a
    short-rest pool without the explicitly supplied rest. Recheck after other costs
    only at the start of the next real owner turn.
    """
    if cap<0 or pool<0 or count_first<0 or count_first>pool:raise ValueError((pool,cap,count_first))
    total=pool if base_total is None else base_total
    states={(pool-count_first,(),()):Fraction(1)}
    for t in range(turns):
        result=Counter()
        for (remaining,schedule,starts),weight in states.items():
            if t in rest_after:remaining=total
            refresh=(1,2,3,4) if everlasting and remaining==0 else (0,)
            for number in refresh:
                now=remaining+number
                need=cap if spends is None else spends[t]
                amount=min(cap,need,now)
                result[now-amount,(*schedule,amount),(*starts,number)]+=weight/len(refresh)
        states=result
    if sum(states.values())!=1:raise ArithmeticError("refill path mass")
    return states


def grouped_schedules(pool,cap,*,everlasting,rest=False):
    # A regular resource must last two fights. Spend the actual available pool;
    # divide the opening stock over six rounds before relying on an item.
    stocks=dice_paths(pool,cap,6,everlasting=everlasting,rest_after=(3,) if rest else ())
    result=Counter()
    for (_,spend,_),p in stocks.items():
        result[spend[:3]]+=p/2;result[spend[3:]]+=p/2
    return result


def item_slots(route):
    if not route.access.gear:return 0
    nm=route.name
    if "八环微元素插件" in nm:return 3
    if "血怒刺青" in nm:return 2
    return int(any(x in nm for x in ("龙怒","斩首","职业法器","储法戒指","附法法杖","焰舌")))


def gear_gate(choice,gear):
    """One ordinary tactical item, or a three-attunement extreme package.

    Function items retained on the chosen stock still occupy attunement. A held
    banner does not refund its rarity or attunement when the bearer puts it away.
    """
    def qualifies(r):
        if gear==1 and r.access.gear:return False
        return r.access.gear<=gear and item_slots(r)<=3-choice.attunements
    return qualifies


def state_summary(sheet,choice):
    return {"flags":choice.flags,"displaced":choice.displaced,"occupied_attunements":choice.attunements,
            "held_hands":choice.hands,"weapon_mode":choice.weapon_mode,"source":316,
            "leadership_pool":sheet.data.get("lead",0),"per_turn_cap":sheet.data.get("leadTurn",0),"lead_die":sheet.data.get("leadDie",0),
            "base_restore":"short or long rest","zero_start":"roll count 1d4 on the bearer's actual start only",
            "level20_substitution":["Rallying Mark","Urgent Orders","Helpful Word","Prepare for Battle"] if sheet.lv==20 else []}


def grant_and_help(sheet,lane,held):
    from extension_damage_tactics import allied_weapon
    from extension_damage_weapons import attack_event
    near=lane.startswith("close");sus=lane.endswith("sustained")
    if lane.endswith("aoe") or not sus or sheet.lv<2:return []
    owner=attack_event(sheet,near)
    # A legal regular ally has one real otherwise-unadvantaged weapon attack.
    # The shared paired D20 resolver credits only the difference that Help caused.
    mod=3+int(sheet.lv>=4)+int(sheet.lv>=8)
    bonus=sheet.pb+mod
    extra=auto(dice(1,8),mod,extHelpDelta=bonus,extHelpMod=mod,extHelpDie=8,offTurn=True,
               sourceGrantedActor=True,pet=True,deployedActor=True)
    flags=held.flags;cha=sheet.stat("cha")
    help_reach=range_ft(30,"Helpful Word","bonus",flags,chieftain15=sheet.has("Booming Shout"))
    count=sheet.person.attacks
    def weapon_at(distance):
        if held.weapon_mode in ("two-flags","flag-shield"):
            if distance>5:return None
            strength=sheet.stat("str")
            return attack([],max(1,1+strength),sheet.pb+strength,count=count,actionEconomy="attack")
        if held.flags and not near and owner and owner[0]=="Light Crossbow":
            e=attack(dice(1,4),sheet.stat("dex"),sheet.pb+sheet.stat("dex"),count=count,
                     weapon="main",weaponObject="thrown-dagger",weaponType="dagger",actionEconomy="attack")
            return dict(e,disadv=distance>20)
        if owner is None:return None
        return dict(owner[2],count=count)
    routes=[];pool=sheet.data.get("lead",0)
    for distance in ((5,) if near else (20,60)):
        if help_reach<distance:continue
        e=weapon_at(distance)
        # In steady damage a routine pooled use is limited to genuinely paid turns.
        # Tier 1 has no banner stock. From T2 on the native pool supports the route;
        # at 20 the named d4 substitute is explicit.
        turns=[]
        for i in range(3):
            paid=pool>=2*(i+1) or sheet.lv==20
            turns.append(([e] if e else [])+([extra] if paid else []))
        reach=5 if near else distance
        tag="旗中协调 · Helpful Word"+("［长投］" if not near and distance==60 else "［近投］" if not near else "")
        routes.append(Route(tag,turns,Access(allies=1),reach,"本人付出附赠及领导骰。盟友下一武器攻击只计取得优势的净增。",
                            loadout="军阀旗 · 协调"))
        if sheet.has("Demoralization Dice"):
            far=range_ft(30,"Make it Excruciating","reaction",flags,dreadlord15=sheet.has("Expanded Dominion"))
            if distance<=far:
                # One real Leadership Die was paid, producing one, not cap-many,
                # Demoralization Die. The later reaction consumes that die on a hit.
                from extension_damage_weapons import rider
                hit=allied_weapon(sheet,near)
                h=sheet.data["leadDie"]
                seq=[]
                for tr in turns:
                    if len(tr)<=int(e is not None):
                        seq.append(tr);continue
                    # Replace one owner's actual attack with Battlefield Presence. The
                    # recipient is the same ally whose attack is helped. A continued
                    # hit and its dark rider consume one jointly executed d20, once.
                    own=[] if not e or count<=1 else [dict(e,count=count-1)]
                    granted=dict(hit,edge=True,offTurn=True)
                    granted=rider(granted,"Make it Excruciating",dice(1,h),crit=False)
                    seq.append([*own,granted])
                routes.append(Route(tag+"／Make it Excruciating",seq,Access(allies=1),reach,
                                    "一枚真正花掉的领导骰换一枚威吓骰；盟友命中以后本人只付一次反应。",loadout="军阀旗 · 反应"))
    return routes


def __target(lv,lane):
    from dpr.resource_matrix.model import targets
    return targets()[lv,lane]


def compatible_owner(route,sheet,choice,lane):
    # A carried but stowed rod can always fund an ordinary legal tactic, subject
    # to its acquisition opportunity. The held branch itself cannot shoot a
    # two-handed crossbow, carry a shield plus weapon plus rod or attack with a rod as a sword.
    return not choice.flags or not any(e.get("weapon") and not e.get("pet") for tr in route.turns for e in tr) or (
        choice.weapon_mode=="flag-weapon" and (lane.startswith("close") or "dagger" in {e.get("weaponType") for tr in route.turns for e in tr})
    )


def opportunity_value(evidence,scopes,lv,lane,gear,variant="base",local_scope_weights=None,*,target=None):
    from dpr.resource_matrix.subclasses.party_model import party_states
    from dpr.resource_matrix.subclasses.deployment import scope_name
    from dpr.resource_matrix.model import targets
    from dataclasses import astuple
    from math import fsum
    states=[(s,w) for s,w in party_states(lv,lane,variant) if s.gear==gear and w]
    mass=fsum(w for _,w in states)
    if not mass:return (0.,0.)
    which=variant if variant in ("scarce","rich") else "base"
    distance=.35 if lane.startswith("ranged") else 0.
    lookup={(tuple(tag),tuple(st),d,v):(a,b) for tag,st,d,v,a,b in evidence}
    opponent=target if target is not None else targets()[lv,lane]
    denom=opponent["hp"]*opponent["count"]
    local=local_scope_weights if local_scope_weights is not None else scopes[variant]
    acc=[0.,0.]
    for scope,in_scope in local.items():
        wanted=tuple(sorted(scope))
        for state,weight in states:
            result=lookup[wanted,astuple(state),distance,which]
            for i in (0,1):acc[i]+=in_scope*weight*result[i]*100/denom
    return tuple(acc)


def startup_controls():
    checks={}
    for lv,pool,cap in ((5,5,1),(11,11,3),(17,17,4),(20,20,4)):
        a=grouped_schedules(pool,cap,everlasting=False);b=grouped_schedules(pool,cap,everlasting=True)
        checks[str(lv)]={"without_mean_six_round_spend":float(2*sum(p*sum(x) for x,p in a.items())),
                         "with_mean_six_round_spend":float(2*sum(p*sum(x) for x,p in b.items()))}
    assert set(v[2][0] for v in dice_paths(0,4,1))=={1,2,3,4}
    assert set(v[2][0] for v in dice_paths(1,4,1))=={0}
    assert range_ft(None,"Battlefield Presence","action",("command",)) is None
    assert range_ft(5,"On Your Feet!","bonus",("command",))==5
    assert range_ft(30,"Helpful Word","bonus",("command",))==60
    assert range_ft(30,"Inspired Zeal","passive",("command",))==30
    return checks


def schedule_route(sheet,lane,choice,everlasting):
    """Two consecutive three-round encounters with no intervening rest and one upfront policy."""
    if not lane.endswith("sustained"):return []
    from extension_damage_weapons import attack_event,rider
    from extension_damage_tactics import allied_weapon
    near=lane.startswith("close");face=sheet.data.get("leadDie",0);cap=sheet.data.get("leadTurn",0);pool=sheet.data.get("lead",0)
    if not cap or not face:return []
    hand=attack_event(sheet,near);count=sheet.person.attacks
    if not hand:return []
    reach=hand[1];weapon=hand[2]
    if choice.weapon_mode not in ("ordinary","flag-weapon"):weapon=None
    if not near and weapon and weapon.get("weaponType")=="light crossbow" and choice.flags:
        reach=20;mod=sheet.stat("dex")
        weapon=attack(dice(1,4),mod,sheet.pb+mod,weapon="main",weaponObject="thrown-dagger",weaponType="dagger",
                      weaponAbilityMod=mod,actionEconomy="attack")
    pool+=sum(sheet.lv>=t for t in (3,9,15)) if sheet.has("Destined Leader") and pool==sheet.lv else 0
    patterns=grouped_schedules(pool,cap,everlasting=everlasting)
    from math import lcm
    den=lcm(*(p.denominator for p in patterns.values()))
    policies=[]
    if sheet.has("Heroic Strike") and near and weapon:policies.append("Heroic Strike")
    if sheet.lv>=2:policies.append("Battlefield Presence + Rallying Mark")
    if sheet.has("Imperative Order"):policies.append("Imperative Order")
    if sheet.has("Whirling Thorns") and near and not weapon:pass
    schedules=[]
    for policy in policies:
        attacks=[[] for _ in range(3)];index=0
        for amounts,prob in sorted(patterns.items()):
            for _ in range(int(den*prob)):
                index+=1
                for i,spent in enumerate(amounts):
                    e=dict(weapon,count=count) if weapon else None
                    parts=[]
                    if policy=="Heroic Strike":
                        if e:parts=[rider(e,policy,dice(spent,face),charges=3) if spent else e]
                    elif policy=="Imperative Order":
                        if e:parts=[e]
                        if spent>=2 or sheet.lv==20:
                            # Substitute d4s apply to Urgent Orders; if the RAW condition
                            # requires two actual dice, substitute dice do not purchase this added benefit.
                            if spent>=2:parts.append(dict(allied_weapon(sheet,near,"allyReaction"),ownerTurnReaction=True))
                    else:
                        if e and count>1:parts=[dict(e,count=count-1)]
                        granted=dict(allied_weapon(sheet,near),offTurn=True)
                        if sheet.has("Furious Tempo"):granted["flat"]+=sheet.stat("cha")
                        if spent:granted=rider(granted,"Rallying Mark",dice(spent,face),crit=False)
                        elif sheet.lv==20:granted=rider(granted,"Tireless Leader: Rallying Mark",dice(cap,4),crit=False)
                        parts.append(granted)
                    flags=dict(tableKey="warlord-banners:two-fight-consumption",tableFace=index,tableSides=den) if den>1 else {}
                    attacks[i].extend(dict(v,**flags) for v in parts)
        r=Route(policy+"／两战领导骰"+("与恒久旗" if everlasting else "原池"),attacks,
                Access(allies=int(policy!="Heroic Strike")),reach if weapon else 5 if near else 60,
                "两场没有短休，每回合只花已持有的骰子。领袖骰只加给真实命中的同一击，激励或反应不重复占本人攻击。",
                loadout="军阀旗 · 同一资源池")
        schedules.append(r)
    return schedules


def paid_ports(card,lane,choice,gear):
    sheet=card.sheet
    physical={k:list(v) for k,v in card.ports.items()}
    # The player may choose at the start to carry the rod stowed, retaining an
    # ordinary legal attack but never its held benefit. All routes still pay for
    # the pre-selected inventory and still obey its remaining attunement slots.
    extra=[]
    real_everlasting="everlasting" in choice.flags
    extra.extend(grant_and_help(sheet,lane,choice))
    extra.extend(schedule_route(sheet,lane,choice,real_everlasting))
    physical[lane]=same_actions([*physical[lane],*extra])
    return replace(card,ports=physical,choices={**card.choices,"rod_inventory":state_summary(sheet,choice)}),gear_gate(choice,gear)


def share_within_gear(output,menu,result,lv,lane,gear,variant):
    from .actions import create_catalog
    from .store import unpack
    from dpr.resource_matrix.subclasses.deployment import scope_name
    db=create_catalog(output)
    try:
        row=db.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='post-pricing state selections'",(menu,)).fetchone()
        if row is None:raise ValueError(("no conditional source for banner opportunity",menu))
        states=unpack(row[0])
    finally:db.close()
    base=result.get("deployments",{})
    present={tuple(v[0]) for v in states}
    real={frozenset(k):(base[scope_name(frozenset(k))]["weights"][variant] if base else 1.) for k in present}
    return opportunity_value(states,None,lv,lane,gear,variant,real)


def weighted(output,who,shelf,card,lane,*,local_only=False,bans=(),sampler=None,release=True,inventory=None):
    """Compare fixed purchases inside a single gear state, then integrate its original prior once."""
    from .execute import calculate
    from .store import digest
    from dpr.resource_matrix.subclasses.party_model import party_states
    from math import fsum
    from warlord_banner_profiles import PRINT
    from warlord_banner_profiles import BannerChoice
    none=BannerChoice((),1.,(),0,0,"ordinary")
    nr=dict(card.ports);nr[lane]=same_actions([*nr[lane],*grant_and_help(card.sheet,lane,none),*schedule_route(card.sheet,lane,none,False)])
    paired_card=replace(card,ports=nr,choices={**card.choices,"banner_control":"same two-fight expenditure and legal Warlord abilities"})
    key,source,baseline=calculate(output,who,shelf,paired_card,lane,bans=bans,sampler=sampler,local_only=local_only,scenario="banner/source-control")
    lv=card.lv
    result=dict(baseline);denominators={}
    details=[]
    for gear in (1,2):
        candidates=policy(who,lv,gear,shelf=="related",card.sheet.person.kit,tuple(k for k,v in PRINT.items() if v in bans),inventory=inventory)
        for variant in ("base","scarce","rich"):
            denominators[gear,variant]=sum(w for s,w in party_states(lv,lane,variant) if s.gear==gear)
        if not any(c.flags for c in candidates) or not any(denominators[gear,v] for v in ("base","scarce","rich")):continue
        before={v:share_within_gear(output,key,baseline,lv,lane,gear,v) for v in ("base","scarce","rich")}
        for c in candidates:
            if not c.flags or any(PRINT[f] in bans for f in c.flags):continue
            fingerprint=digest((gear,c.flags,c.weapon_mode,c.attunements))
            tagged,gate=paid_ports(paired_card,lane,c,gear)
            mk,received,new=calculate(output,who,shelf,tagged,lane,bans=bans,sampler=sampler,local_only=local_only,
                                      gear_filter=gate,scenario="banner/"+fingerprint)
            values={v:share_within_gear(output,mk,new,lv,lane,gear,v) for v in ("base","scarce","rich")}
            for v in ("base","scarce","rich"):
                result[v]+=c.weight*(values[v][0]-before[v][0])
            result["unit"]+=c.weight*(values["base"][1]-before["base"][1])
            details.append(dict(gear=gear,flags=c.flags,holding=c.weapon_mode,attunements=c.attunements,displaced=c.displaced,
                                acquisition_weight_conditional=c.weight,menu=mk,physical=received,before=before,after=values,
                                gear_state_weight={v:denominators[gear,v] for v in ("base","scarce","rich")}))
    result["bannerOpportunity"]={"prior":key,"equipment":details,"own_funding":"N and own have gear=0; exact shared projection",
                                "one_d4_counts":startup_controls()}
    return key,digest((key,result)),result
