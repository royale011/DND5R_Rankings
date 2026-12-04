"""Price a displaced single-target action under the same party-control window.

Only the counterfactual actions collected by the chassis are simulated. Covering
one, two or three identical enemies affects where those actions can be aimed;
it does not require another batch of dice jobs for every AoE candidate.
"""
import json
from dataclasses import dataclass
from math import isclose

from ..model import LANES, Route, attack, dice, primary, proficiency, slots
from ..opportunity import exchange, requirement
from .team_advantage import with_advantage


@dataclass(frozen=True)
class CostWindow:
    method: str
    resists: bool
    primary_affected: bool
    unaffected_available: bool
    active: int
    paid: int


@dataclass
class Alternative:
    name: str
    kind: object
    reach: int
    base: float
    locked: bool
    route: Route
    delta: dict


def _bound_to_primary(cls,route):
    # The original weapon comparisons for Ranger/Warlock include an active
    # Hunter's Mark/Hex. Moving it would require a bonus action and, for Hex,
    # the old target dropping to 0. Free shots/spells can use any group member.
    if any(e.get("focusLocked") or e.get("ifShining") for tr in route.turns for e in tr):
        return True
    return cls in ("Ranger","Warlock") and route.name in (
        "本职攻击动作","被替换的一击","同目标2击","同目标3击")


def _paid_rounds(route):
    if any(e.get("ringFree") for tr in route.turns for e in tr):
        from ..attribution import deployed_event
        return tuple(i for i,tr in enumerate(route.turns) if any(not e.get("ringFree") and not e.get("markOnly") and not deployed_event(e) for e in tr))
    n=len(route.turns)
    if n==1:return (0,)
    # The sustained field portfolio charges the original casting action on
    # round one; movement or ticks on later rounds do not spend another one.
    if route.conc and isclose(route.occupied,1/n,abs_tol=1e-12):return (0,)
    return tuple(i for i,tr in enumerate(route.turns) if tr) or (0,)


class TeamOpportunity:
    def __init__(self,cls,level,lane,target,opportunities,high,baseline,sampler,samples,seed,methods):
        if not lane.endswith("aoe"):raise ValueError("团队行动机会成本仅供范围格使用")
        from .party_model import effect_id, _without_new_save_benefit
        self.count=target["count"]
        self.baseline=dict(baseline)
        self.rows=[];self.results={};self.scope_baselines={}
        self.active_tags=frozenset(t for r,_,_ in opportunities for t in requirement(r).split("+") if t)
        for r,kind,index in opportunities:
            self.rows.append(Alternative(r.name,kind,r.reach,high[index][1],_bound_to_primary(cls,r),r,{}))
        single_target=dict(target,count=1)
        near=lane.startswith("close")
        if cls=="Artificer":
            # Force Strike has a melee mode at 5 ft and a 30-ft ranged mode.
            # A homunculus can fly 30 ft before that ranged attack at the 60-ft
            # endpoint. Its action is used only by the dedicated pet exchanges.
            mod=primary(level);bonus=proficiency(level)+mod; rank=max(slots("Artificer",level))
            chance=max(.05,min(.95,(21+bonus-target["ac"])/20))
            base_cost=chance*(3.5+rank)+.05*3.5
            e=attack(dice(1,6),rank,bonus,pet=True,withinFive=near)
            self._virtual("仆从",base_cost,Route("仆从力场打击",[[e]],reach=60,boon=False),False)
        if cls=="Ranger":
            # Keep the original gate's mark reference. Changes measure the
            # actual additional expected mark dice under the same target status.
            die=10 if level==20 else 6
            attacks=1+int(level>=5)
            ref=next((r for r,one,_ in opportunities if one is True and r.name=="被替换的一击"),None)
            if ref:
                orig=ref.turns[0][0]
                e=attack(dice(1,die),0,orig["bonus"],count=attacks,
                         **{k:orig[k] for k in ("edge","elf","mastery","studied","noAdv") if k in orig})
                self._virtual("印记",attacks*(die+1)/2,Route("原本标记的命中附伤",[[e]],reach=ref.reach),True)
        # Only paid conditional atoms are prepared. Equivalent attack masks
        # (wolf, faerie, shining) share one physical dice job when their event
        # representation agrees. The unmodified sample is paired at this seed.
        if hasattr(methods,"items"):methods=[m for m,share in methods.items() if share]
        methods={effect_id(m) for m in methods if m!="conventional"}
        if "stunned" in methods:methods.add("guiding")
        self.effect_id=effect_id
        jobs=[];jobids={};pairs=[]
        def submit(r):
            j=dict(target=single_target,turns=r.turns,boon=level>=19 and cls!="ValorTurret" and r.boon,
                   salt=level*23+LANES.index(lane))
            key=json.dumps(j,sort_keys=True,separators=(",",":"))
            if key not in jobids:jobids[key]=len(jobs);jobs.append(j)
            return jobids[key]
        for row in self.rows:
            r=row.route
            for mechanism in sorted(methods):
                changed=with_advantage(r,lane,mechanism,1)
                if changed is None:continue
                for resist in (False,True):
                    transformed=_without_new_save_benefit(r,changed) if resist else changed
                    if transformed is None:continue
                    pairs.append((row,(mechanism,resist),submit(r),submit(transformed)))
        if jobs:
            n=min(samples,max(1024,samples//4))
            draws=sampler(jobs,n,seed)
            for row,key,a,b in pairs:row.delta[key]=draws[b][1]-draws[a][1]

    def _virtual(self,kind,base,r,locked):
        self.rows.append(Alternative(r.name,kind,r.reach,base,locked,r,{}))
        for rg in (0,60):
            if r.reach>=rg:self.baseline[rg,kind]=(base,r.name)

    def key(self,method,mask,window,resist,route):
        """Return a compact key for PartyChoices' packed successful outcomes."""
        if not mask or not window or method=="conventional":return None
        if not route.occupied and exchange(route) not in ("仆从动作","主仆各一动作","命中后附赠"):return None
        paid=_paid_rounds(route)
        hits=sum(i in window for i in paid)
        if not hits:return None
        mechanism=self.effect_id(method)
        if mechanism=="guiding":hits=min(1,hits)
        return CostWindow(mechanism,bool(resist),0 in mask,len(set(mask))<self.count,hits,len(paid))

    def table(self,key,scope=frozenset()):
        """Match exact availability of the competing action before pricing the team's condition."""
        from .deployment import allowed
        projected=frozenset(scope)&self.active_tags
        baseline=self.baseline
        if projected:
            if projected not in self.scope_baselines:
                costs=dict(self.baseline)
                for row in self.rows:
                    if not allowed(requirement(row.route),projected):continue
                    for distance in (0,60):
                        if row.reach<distance:continue
                        addr=(distance,row.kind)
                        costs[addr]=max(costs.get(addr,(0.,"无")),(row.base,row.name))
                self.scope_baselines[projected]=costs
            baseline=self.scope_baselines[projected]
        if key is None:return baseline
        cache=(key,projected) if self.active_tags else key
        if cache in self.results:return self.results[cache]
        fraction=key.active/key.paid
        condition=(key.method,key.resists)
        best={}
        for row in self.rows:
            if self.active_tags and not allowed(requirement(row.route),projected):continue
            value=row.base
            if not row.locked or key.primary_affected:
                delta=row.delta.get(condition,0.)
                if not row.locked and key.unaffected_available:
                    delta=max(0.,delta)
                value=max(0.,value+delta)
            for rg in (0,60):
                if row.reach<rg:continue
                addr=(rg,row.kind)
                best[addr]=max(best.get(addr,(0.,"无")),(value,row.name))
        result=dict(baseline)
        for addr,(new,name) in best.items():
            original,old_name=baseline.get(addr,(0.,"无"))
            # The actor may choose a different legal action after seeing the
            # control effect. Take the best counterfactual within each window
            # before averaging actual occupied rounds; setup-only windows may
            # legitimately retain exactly the old cost.
            result[addr]=(original+fraction*(new-original),name if fraction>0 else old_name)
        self.results[cache]=result
        return result
