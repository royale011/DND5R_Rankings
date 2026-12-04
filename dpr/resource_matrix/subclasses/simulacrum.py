"""One finite simulacrum acting during its maker's turn (XPHB)."""
import json
from dataclasses import replace
from functools import lru_cache
from math import ceil

from dpr.simulacrum_funding import (SpellUse, arcana_allows, arcana_signature, funded_pair,
                                    funding_tag, route_spells, source_weights)
from ..model import Access, Route, attack, dice, proficiency, read, save, spell_data, targets
from .simulacrum_features import subclass_spell_plans
from .simulacrum_sources import methods, sim_boon_weight, sim_deployment_weight
from .simulacrum_copy import (CHOICES, CopyPlan, as_copy, combine_requirements, evaluation,
                               free_plans, limited_plans, requirements)


CN={"spell":"七环原生拟像术","boon":"学派宗师之恩惠","wish":"祈愿复制","intervention":"高等神圣干预·祈愿","scroll":"盗贼使用拟像卷轴","wish_scroll":"盗贼使用祈愿卷轴"}


def _rank(plan,target):
    return sum(evaluation(t,target) for t in plan.turns)/len(plan.turns)


def _best(plans,target,near):
    """Retain each independent distance endpoint, limiting incidental duplicates."""
    chosen=[]
    for condition in dict.fromkeys(requirements(p) for p in plans):
        for endpoint in ((0,) if near else (0,60)):
            candidates=[p for p in plans if p.reach>=endpoint and requirements(p)==condition]
            if candidates:
                p=max(candidates,key=lambda p:_rank(p,target))
                if all(p is not x for x in chosen):chosen.append(p)
    return chosen


def _owners(base,target,lane,sheet_key=None):
    from dpr.area_routing import alternative_group
    allowed=[r for r in base if not r.deploy and not r.portable_area and r.loadout not in ("形态","独立物品")]
    groups={}
    for r in allowed:
        # The replica is combined before equipment/support expansion. Keep one
        # real owner schedule at each budget, duration and distance endpoint.
        sheet=sheet_key(r) if sheet_key is not None else ()
        if sheet is None:continue
        condition=requirements(r)
        budget=(r.access,) if condition else (r.access.spend,bool(r.access.gear or r.access.allies or r.access.special))
        key=alternative_group((budget,len(r.turns),r.reach>=60,sheet,condition),r)
        score=_rank(r,target)
        if key not in groups or score>groups[key][0]:groups[key]=(score,r)
    seeds=[r for _,r in groups.values()]
    if lane.endswith("aoe"):
        # The owner may retain its normal weapon action when only the copy
        # operates an AoE. No independent owner weapon damage is scored here.
        seeds.append(Route("本体保留主动作",[[]],reach=5 if lane.startswith("close") else 120,
                           loadout="本体保留",occupied=0))
    return seeds


@lru_cache(None)
def _die_pool(pool,critical=False):
    pmf={0:1.}
    for n,s,floor in pool:
        for _ in range(n*(2 if critical else 1)):
            following={}
            for x,p in pmf.items():
                for v in range(1,s+1):
                    y=x+max(v,floor);following[y]=following.get(y,0.)+p/s
            pmf=following
    return pmf


def _pmf(events,target):
    """Exact effective HP from a mundane alternative on one member of the group."""
    hp=target["hp"];cap=ceil(hp);dmg={0:1.}
    for e in events:
        pool=tuple(tuple((list(row)+[1])[:3]) for row in e.get("dice",[]))
        flat=e.get("flat",0)
        if e["kind"]=="attack":
            for r in ([e["onceBonus"]] if isinstance(e.get("onceBonus"),dict) else e.get("onceBonus",[])):
                if not r.get("requiresAdvantage") or e.get("edge"):
                    pool+=tuple(tuple((list(row)+[1])[:3]) for row in r.get("dice",[]))
                    flat+=r.get("flat",0)
            chance=max(.05,min(.95,(21+e["bonus"]-target["ac"])/20))
            rolls=3 if e.get("edge") and e.get("elf") else 2 if e.get("edge") else 1
            hit=1-(1-chance)**rolls;crit=1-.95**rolls
            outcome={0:1-hit}
            for iscrit,pr in ((False,hit-crit),(True,crit)):
                for v,p in _die_pool(pool,iscrit).items():
                    v+=flat;outcome[v]=outcome.get(v,0.)+p*pr
        else:
            fail=1. if e["kind"]=="auto" else max(0.,min(1.,(e["dc"]-target["saves"][e["stat"]]-1)/20))
            outcome={}
            for v,p in _die_pool(pool).items():
                full=v+flat;part=full//2 if e.get("half") else 0
                outcome[full]=outcome.get(full,0.)+p*fail
                outcome[part]=outcome.get(part,0.)+p*(1-fail)
        for _ in range(e.get("count",1)):
            nxt={}
            for a,pa in dmg.items():
                for b,pb in outcome.items():
                    k=min(cap,a+b);nxt[k]=nxt.get(k,0.)+pa*pb
            dmg=nxt
    return sum(min(hp,x)*p for x,p in dmg.items())


@lru_cache(maxsize=4096)
def _opportunity(level,lane,shape):
    target=targets()[level,lane]
    return max((_pmf(seq,target) for seq in json.loads(shape)),default=0.)


def copy_action_cost(cls,level,lane,spec,option):
    if not lane.endswith("aoe"):return 0.
    free=free_plans(cls,level,lane.replace("aoe","burst"),spec,option)
    seqs=[]
    for p in free:
        tr=p.turns[0]
        if p.name in ("徒手武艺","先攻完美专注·疾风"):tr=[dict(tr[0],count=2)]  # only two main-action punches are displaced
        seqs.append(tr)
    return _opportunity(level,lane,json.dumps(seqs,separators=(",",":"),sort_keys=True))


@lru_cache(None)
def _veteran():
    return next(x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["name"]=="Warrior Veteran")


def _donor_plan(level,lane):
    # An optional physically present *named stat block*, not an unrestricted
    # menu of imaginary high-level NPCs. The living veteran's own turn is absent.
    if lane.endswith("aoe"):return None
    m=_veteran()
    if m["type"]!="humanoid":raise ValueError("实名供体类型不合法")
    close=lane.startswith("close");n=3 if lane.endswith("sustained") else 1
    e=as_copy(attack(dice(2,6 if close else 10),3 if close else 1,5 if close else 3,
                     count=2,weapon="copyWeapon"))
    return CopyPlan("XMM历战武者",[[e] for _ in range(n)],5 if close else 100,"donor",
                    note="实在场的Warrior Veteran（CR3、65HP，复制体32HP），另配普通巨剑或重弩；不计本人的攻击。")


def _caster_donor(level,lane):
    if not lane.endswith("aoe"):return None
    near=lane.startswith("close")
    name="Druid" if near else "Mage"
    m=next(x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["name"]==name)
    form=m["type"];typ=form if isinstance(form,str) else form["type"]
    if typ!="humanoid":raise ValueError("实名施法供体类型错误")
    if near:
        aoe=save(dice(2,8),13,"con",targets=2,castSpell="Thunderwave")
        solo=attack(dice(1,8)+dice(1,4),3,5,count=2)
    else:
        aoe=save(dice(9,6),14,"dex",targets=3,castSpell="Fireball")
        solo=attack(dice(3,8),3,6,count=3)
    cost=_pmf([solo],targets()[level,lane])
    return CopyPlan("实名德鲁伊／雷鸣波" if near else "实名法师／四环火球术",
                    [[as_copy(aoe)]],15 if near else 150,"donor_caster",
                    note=f"实际在场的XMM {name}，真身{m['hp']['average']}HP。假定快照的该法术2/日未花，每场至多用1次供连续两场。"
                         "XMM的X/日需要长休刷新；活体供方的伤害不入表。",
                    unit_override=cost)


def _spellset(r):
    return {e.get("castSpell") for tr in r.turns for e in tr if e.get("castSpell")}


def _align(copy,rounds,free):
    if len(copy.turns)==rounds:return list(copy.turns),rounds
    if len(copy.turns)!=1:raise ValueError("拟像与主人测量窗口不能对齐")
    if copy.stage in ("empty","donor"):return [list(copy.turns[0]) for _ in range(rounds)],rounds
    if copy.stage=="donor_caster":return [copy.turns[0]]+[[] for _ in range(rounds-1)],1
    # A one-turn area slot cannot be spent three times from one entry. A
    # persistent aura may tick on later rounds, plus an independently paid free
    # area action if the duplicate actually knows one.
    t=list(copy.turns[0]);later=(t if copy.concentration else [])+(free.turns[0] if free else [])
    return [t]+[later for _ in range(rounds-1)],(rounds if free else 1)


def _merge(owner,copy,way,level,lane,free,action_cost):
    # Real NPC donors require no copy of their maker's eighth-level selection.
    donor=copy.stage in ("donor","donor_caster")
    cp_conditions=requirements(copy)
    if donor:cp_conditions="+".join(t for t in cp_conditions.split("+") if t not in CHOICES)
    combined=combine_requirements(requirements(owner),cp_conditions)
    if combined is None:return None
    if "Lightning Ring" in _spellset(owner) and ("Lightning Ring" in _spellset(copy) or copy.concentration=="Lightning Ring"):
        return None  # the same ongoing field on the same benchmark target never gives two copies
    if copy.concentration and copy.concentration not in ("Conjure Minor Elementals","Hunter\'s Mark") and copy.concentration in _spellset(owner):
        return None  # overlapping identical lasting spells do not stack on the same target
    if owner.loadout=="本体保留" and not any(copy.turns):return None
    ct,charged=_align(copy,len(owner.turns),free)
    turns=[[*a,*b] for a,b in zip(owner.turns,ct)]
    if not any(e.get("simulacrumActor") for tr in turns for e in tr):return None
    req=replace(owner.access,build=max(owner.access.build,copy.build),spend=max(owner.access.spend,int(copy.stage in ("used","fresh","donor_caster"))),
                gear=max(owner.access.gear,int(way=="scroll"),2 if way=="wish_scroll" or copy.stage in ("fresh","donor_caster") else 0),
                special=max(owner.access.special,int(copy.stage in ("fresh","donor_caster"))),
                allies=max(owner.access.allies,int(copy.stage in ("donor","donor_caster"))))
    price=("12小时、消耗1,500 GP红宝石粉" if way in ("spell","boon") else
           "消耗一卷7环卷轴、12小时及智力（奥秘）DC17" if way=="scroll" else
           "一次祈愿卷轴／智力（奥秘）DC19" if way=="wish_scroll" else "9环普通复制（魔契师用唯一相应秘奥）" if way=="wish" else "占用神圣干预，2d4次长休后恢复")
    note=(f" {CN[way]}（{price}）。同级可接触的类人自身快照，复制人同回合独立行动，"
          if copy.stage not in ("donor","donor_caster") else f" {CN[way]}，实际在场的类人供体。")
    note+=f"拟像施放位序列{list(copy.slots)}；"+(f"独自专注{copy.concentration}。" if copy.concentration else "")+copy.note
    if copy.stage=="used":note+=" 曾用最高一位，持续两场再按库存配对；不从休息恢复。"
    if copy.stage=="fresh":note+=" 资源充足并预警的新制副本，制造支出已从快照移除。"
    reach=copy.reach if owner.loadout=="本体保留" else min(owner.reach,copy.reach)
    unit=(action_cost if copy.unit_override is None else copy.unit_override)*charged/len(turns) if lane.endswith("aoe") else 0.
    return owner.variant(name=owner.name+"＋拟像·"+copy.name+"（"+CN[way]+"）",turns=turns,reach=reach,
                         access=req,deploy="simulacrum",unit_opportunity=unit,ledger=owner.ledger+note,
                         **({"conditions":combined} if combined else {}))



def _fixed_sheet(cls,level,spec,option,way,uses):
    """Return the special choices still compatible with this fixed maker."""
    if spec and spec.name=="Arcana Domain":
        if not arcana_allows(level,spec,option,way,owner_spells=uses):return None
        return arcana_signature(level,spec,option,uses)
    if cls=="Warlock":
        picks={9:"Wish"} if way=="wish" else {}
        for use in uses:
            u=SpellUse(use) if isinstance(use,str) else use
            if u.via!="class":continue
            level_of_spell=spell_data()[u.name][0]["level"]
            if level_of_spell<=5:continue
            if u.name=="Simulacrum" and "+simulacrum" in option:continue
            if level_of_spell in picks and picks[level_of_spell]!=u.name:return None
            picks[level_of_spell]=u.name
        return tuple(sorted(picks.items()))
    return ()


def _overlapping_spells(owner):
    personal={"Conjure Minor Elementals","Hunter's Mark"}
    data=spell_data()
    return frozenset(spell for spell in _spellset(owner) if spell not in personal and spell in data
                     and any(d.get("concentration") for d in data[spell][0].get("duration",())))


def _source_representatives(cls,level,lane,spec,option,way,base,free,chosen_free,own,target,near,restricted,split,choice_active=False):
    """Filter the source's fixed choices and actual snapshot before pruning."""
    owner_spells=route_spells(own) if restricted else frozenset()
    def candidate_sheet(picks):
        return _fixed_sheet(cls,level,spec,option,way,(*owner_spells,*picks))
    overlaps=_overlapping_spells(own) if split else frozenset()
    def copy_choice(picks):
        if not choice_active:return ""
        signature=_fixed_sheet(cls,level,spec,option,way,picks)
        if signature is None:return None
        eighth=dict(signature).get(8)
        if not eighth:return ""
        suffix="arcanum" if cls=="Warlock" else "mastery"
        return ("ring_" if eighth=="Lightning Ring" else "ring_other_")+suffix
    def can_choose(picks):
        charge=copy_choice(picks)
        if charge is None or combine_requirements(requirements(own),charge) is None:return False
        spells={p if isinstance(p,str) else p.name for p in picks}
        return not (spells & overlaps) and (not restricted or candidate_sheet(picks) is not None)
    accept=can_choose if restricted or overlaps else None
    def enroll(plans):
        if not choice_active:return plans
        result=[]
        for cp in plans:
            charge=copy_choice(route_spells(cp))
            if charge is None:continue
            tags=combine_requirements(requirements(cp),charge)
            if tags is None or combine_requirements(requirements(own),tags) is None:continue
            result.append(replace(cp,conditions=tags) if tags!=requirements(cp) else cp)
        return result
    signature=candidate_sheet if restricted else None
    def legal(cp):
        return funded_pair(cls,level,lane,spec,option,way,own,cp)
    plans=list(chosen_free)
    fresh=[]
    for stage in ("used","fresh"):
        limited=limited_plans(cls,level,lane,spec,option,way,stage,free,accept_spells=accept,signature=signature)
        broadened=subclass_spell_plans(cls,level,lane,spec,option,way,stage,base,free,target,
                                       accept_spells=accept,choice_for=copy_choice if choice_active else None)
        limited=enroll(limited);broadened=enroll(broadened)
        valid=[p for p in (*limited,*broadened) if legal(p) and p.concentration not in overlaps and
               (not restricted or candidate_sheet(route_spells(p)) is not None)]
        plans.extend(_best(valid,target,near))
        if stage=="fresh":
            # Immediate Wish never inherits an aura pre-cast by the new copy.
            # The old cold portfolio uses the underlying class-level list.
            fresh=[p for p in limited if not p.warning and legal(p) and p.concentration not in overlaps and
                   (not restricted or candidate_sheet(route_spells(p)) is not None)]
    return plans,fresh


def self_template_eligible(cls,spec):
    """The modeled PC is normally a Humanoid. WoW Death Coil replaces that type permanently."""
    return not (cls=="Paladin" and spec is not None and
                (getattr(spec,"file_class","")=="deathknight" or
                 (getattr(spec,"name","")=="Oath of the Ebon Blade" and getattr(spec,"source","")=="WoW")))


def simulacrum_routes(cls,level,lane,spec,option,base):
    """One legal template per funding branch, with a shared owner's spell sheet."""
    eligible=methods(cls,level,spec,option)
    if not eligible:return []
    ways=tuple(source_weights(cls,level,spec,option))
    target=targets()[level,lane];near=lane.startswith("close")
    self_ok=self_template_eligible(cls,spec)
    free=free_plans(cls,level,lane,spec,option) if self_ok else []
    chosen_free=_best(free,target,near)
    cost=copy_action_cost(cls,level,lane,spec,option) if self_ok else 0.
    restricted=cls=="Warlock" or bool(spec and spec.name=="Arcana Domain")
    split=restricted or len(eligible)>1
    choice_active=restricted and any(CHOICES.intersection(requirements(r).split("+")) for r in base)
    out=[]
    for way in ways:
        tag=funding_tag(way,eligible)
        def sheet(r):
            sig=_fixed_sheet(cls,level,spec,option,way,route_spells(r)) if restricted else ()
            return None if sig is None else (sig,_overlapping_spells(r))
        owners=_owners(base,target,lane,sheet if split else None)
        groups={}
        for own in owners:
            sig=sheet(own) if split else ()
            if sig is not None:groups.setdefault((sig,requirements(own)),[]).append(own)
        seen=set()
        ally=_donor_plan(level,lane);caster=_caster_donor(level,lane)
        cold_signature=((_fixed_sheet(cls,level,spec,option,way,()),frozenset()) if split else (),"")
        usable_fresh=None
        for group_key,group in groups.items():
            representative=group[0]
            if self_ok:
                plans,fresh=_source_representatives(cls,level,lane,spec,option,way,base,free,
                                            chosen_free,representative,target,near,restricted,split,choice_active)
            else:
                plans,fresh=[],[]
            if group_key==cold_signature:usable_fresh=fresh
            # A real external template is funded by this source too. Its spells
            # do not occupy the maker's Magical Mastery or Mystic Arcanum picks.
            plans.extend(p for p in (ally,caster) if p is not None)
            for cp in plans:
                donor=cp.stage in ("donor","donor_caster")
                for own in group:
                    if restricted and not funded_pair(cls,level,lane,spec,option,way,own,cp):continue
                    if restricted and not donor and _fixed_sheet(cls,level,spec,option,way,(*route_spells(own),*route_spells(cp))) is None:continue
                    free_area=next((p for p in chosen_free if p.reach>=min(own.reach,cp.reach)),None)
                    merged=_merge(own,cp,way,level,lane,free_area,cost)
                    if merged is None:continue
                    if not self_ok:
                        merged=merged.variant(ledger=merged.ledger+" 黑锋死亡骑士本人为不死生物。此路线只复制在场的合格外来类人，制造时有等身冰雪、供体全程10尺、完整12小时及1,500 GP红宝石，且另给实际武器或法器。")
                    key=(own.name,merged.access,merged.reach,repr(merged.turns),merged.occupied,merged.unit_opportunity,requirements(merged))
                    if key in seen:continue
                    seen.add(key)
                    out.append(merged if tag=="simulacrum" else merged.variant(deploy=tag))
        if way not in ("wish","intervention","wish_scroll"):continue
        n=3 if lane.endswith("sustained") else 1
        # The owner paid the production action now. The only subsequent owner
        # actions are at-wills, so the manufacturing choice determines the
        # high-level picks available here. Validate cp at its *fresh* stage.
        cold_owner=Route("临战制作的本体",[[]],reach=5 if near else 120)
        if not self_ok:usable_fresh=[]
        if usable_fresh is None:
            _,usable_fresh=_source_representatives(cls,level,lane,spec,option,way,base,free,
                                  chosen_free,cold_owner,target,near,restricted,split,choice_active)
        cold_representatives=_best(usable_fresh or free,target,near)
        if caster:cold_representatives.append(caster)
        for cp in cold_representatives:
            if not funded_pair(cls,level,lane,spec,option,way,cold_owner,cp):continue
            living=[]
            for i in range(n):
                tr=[] if not i or not chosen_free else chosen_free[0].turns[0]
                living.append([{k:v for k,v in e.items() if k not in ("pet","ownTurn","simulacrumActor")} for e in tr])
            if way=="wish_scroll" and not lane.endswith("aoe"):
                mod=3+int(level>=4)+int(level>=8)
                hit=attack(dice(1,8 if near else 6),mod,proficiency(level)+mod,weapon="main",
                           mastery="vex",sneakAdv=True,first=dice((level+1)//2,6))
                living[0]=[hit]
            label="临战快手／附赠祈愿卷轴" if way=="wish_scroll" else "临战祈愿／本体首回合施法"
            own=Route(label,living,reach=cp.reach,boon=False,
                      ledger=("附赠发动一动作的祈愿卷轴，保留本职攻击。当回合没有稳定瞄准。" if way=="wish_scroll"
                              else "第一回合本体的主动作已用于复制，后续只列无位动作。"))
            cold_copy=replace(cp,stage="donor_caster" if cp.stage=="donor_caster" else "used",
                              note=cp.note+" 当场完成。本人支付的祈愿槽、秘奥、神圣干预或卷轴分列。")
            merged=_merge(own,cold_copy,way,level,lane,chosen_free[0] if chosen_free else None,cost)
            if merged:out.append(merged if tag=="simulacrum" else merged.variant(deploy=tag))
    return out

def turret_replacement_witness(level):
    """Unranked alternative: replace the fixed Bard13 Conjure Celestial pick.

    One pre-warned encounter. The 16-level bard has no 9th slot. Each actor
    independently concentrates, uses its own actual 8th-level CME and its own
    6th-level Scorching Ray. The self-copy was made with the 7th-level slot.
    """
    if level!=20:raise ValueError("仅校核已锁定20级的明确替代构筑")
    atk=proficiency(level)+5
    ray=attack(dice(2,6)+dice(6,8),0,atk,count=7,castSpell="Scorching Ray")
    return Route("对照·勇气诗人13换拟像准备／两名施法者各自CME",
                 [[ray,as_copy(ray)]],Access(spend=1,special=1),15,
                 "战士2／魔契师2／勇气诗人16；两人此前分别耗8环开自己的CME，当前分别6环灼热射线。"
                 "复制人快照已消耗制造用7环。此为额外准备选择的单战警示窗，不进入锁定炮台的正式等级。",
                 "构筑对照",boon=False,conc=True)
