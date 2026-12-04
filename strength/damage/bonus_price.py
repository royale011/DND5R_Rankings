"""Price a printed bonus-action area against the character's actual foregone bonus on one target."""
from contextlib import contextmanager
from dataclasses import astuple
from functools import cache
from unittest.mock import patch
import inspect
import types
import builtins
from .store import digest

KIND="原文附赠范围"
AFTER_ATTACK="攻击动作后的原文附赠范围"
PREFIX="vector.bonus."

def attacks_bonus(e):
    return e.get("actionEconomy")=="bonus" or e.get("lightAttack") in ("bonus","dual")

def offered(routes):
    from dpr.resource_matrix.opportunity import requirement
    for r in routes:
        if r.deploy or r.access.gear or r.access.allies or not r.turns:continue
        all_events=r.turns[0]
        if not all_events:continue
        def paid(e):
            return attacks_bonus(e) or (r.name.startswith("近身武艺") and e.get("weapon")=="unarmed")
        keep=[e for e in all_events if not paid(e)]
        if not r.access.spend and keep and all((e.get("kind")=="attack" and (e.get("weapon") or e.get("unarmed")) and not e.get("castSpell")) or (
                        "一换" in r.name and e.get("cantrip")) for e in keep) and any(e.get("weapon") for e in keep):
            yield r.variant(name=r.name+"／实际保留的攻击动作",turns=[keep]),PREFIX+"retained"
        if len(keep)==len(all_events):continue
        key=digest((r.turns[0],keep,r.reach,astuple(r.access),requirement(r)))
        yield r.variant(name=r.name+"／含附赠",turns=[all_events]),PREFIX+"yes."+key
        yield r.variant(name=r.name+"／保留相同主动作",turns=[keep]),PREFIX+"no."+key

def prices(ordinary,options,high,scope,collector):
    from dpr.resource_matrix.subclasses.deployment import allowed
    from dpr.resource_matrix.opportunity import requirement
    result=ordinary(options,high,scope);pairs={}
    for r,k,i in options:
        if not isinstance(k,str) or not k.startswith(PREFIX) or not allowed(requirement(r),scope):continue
        if k==PREFIX+"retained":continue
        _,_,which,key=k.split(".",3)
        pairs.setdefault(key,{})[which]=(r,high[i][1])
    for h in (0,60):
        for key,group in pairs.items():
            for side,(alt,value) in group.items():
                if alt.reach>=h:result[h,PREFIX+side+"."+key]=(value,alt.name)
        for spend in (0,1):
            candidates=[(max(0,ys[1]-no[1]),ys[0].name) for group in pairs.values()
                     if (ys:=group.get("yes")) is not None and (no:=group.get("no")) is not None
                     and ys[0].reach>=h and ys[0].access.spend<=spend]
            result[h,PREFIX,spend]=max(candidates,default=(0.,"同预算无实际附赠伤害"))
            collector[tuple(sorted(scope)),h,spend]=list(result[h,PREFIX,spend])
        retained=[(high[i][1],r.name) for r,k,i in options if k==PREFIX+"retained" and r.reach>=h
                  and not r.access.spend and allowed(requirement(r),scope)]
        result[h,PREFIX+"retained"]=max(retained,default=(0.,"无能保留的无增耗攻击动作"))
    return result

def structure(code):
    return (code.co_argcount,code.co_posonlyargcount,code.co_kwonlyargcount,code.co_flags,code.co_code,code.co_exceptiontable,
            code.co_names,code.co_varnames,code.co_cellvars,code.co_freevars,
            tuple(structure(c) if isinstance(c,types.CodeType) else c for c in code.co_consts))

@cache
def solver(original,base):
    try:code=inspect.getsource(original)
    except (OSError,TypeError):
        # The SCC adapter compiles its solver in memory. Re-run that same
        # source-producing transformation, and accept its source only when the
        # complete nested executable (including the SCC cost scope) is identical.
        from official_damage_barbs_actions import priced_solver
        import official_damage_barbs_actions as module
        from extension_damage_engine import source_solver
        code=None
        for guess in (base,source_solver(base)):
            captured=[]
            def capture(source,*args,**kwargs):
                captured.append(source);return builtins.compile(source,*args,**kwargs)
            with patch.object(module,"compile",capture,create=True):
                other=priced_solver.__wrapped__(guess)
            if structure(other.__code__)==structure(original.__code__):
                code=captured[-1];break
        if code is None:raise ValueError("the active in-memory opportunity solver is not a certified SCC transformation")
    points=['c=costs[h,(cost if cost in '+p+' else cost=="单击")][0]*r.occupied' for p in ('("两击","三击")','("两击","三击","附赠")')]
    point=next((p for p in points if p in code),"")
    if not point or code.count(point)!=1:raise ValueError("the original same-target opportunity expression has changed")
    repl=point+'\n                if r.loadout=="'+KIND+'":c=costs[h,"'+PREFIX+'",min(1,r.access.spend)][0]'+(
        '\n                if r.loadout=="'+AFTER_ATTACK+'":c=max(0.,c-costs[h,"'+PREFIX+'retained"][0])+costs[h,"'+PREFIX+'",min(1,r.access.spend)][0]')
    ns={};exec(compile(code.replace(point,repl),"<strength.damage paid bonus area>","exec"),original.__globals__,ns)
    return ns[original.__name__]

@contextmanager
def pricing(card,lane,collector,base_solver):
    from dpr.resource_matrix import engine
    if not lane.endswith("aoe") or not any(r.loadout in (KIND,AFTER_ATTACK) for r in card.ports[lane]):
        yield False;return
    work=solver(engine.solve_class_level,base_solver);alternatives=engine.alternatives;action_costs=engine.action_costs
    from dpr.resource_matrix.subclasses.team_opportunity import TeamOpportunity
    from dpr.resource_matrix.opportunity import requirement
    from dpr.resource_matrix.subclasses.deployment import allowed
    team_table=TeamOpportunity.table
    def with_bonus(cls,lv,l,rs):
        return [*alternatives(cls,lv,l,rs),*offered(rs)]
    def with_team(self,key,scope=frozenset()):
        result=team_table(self,key,scope)
        if key is None:return result
        pair_cache=getattr(self,"_source_bonus_windows",None)
        if pair_cache is None:pair_cache=self._source_bonus_windows={}
        address=key,frozenset(scope)&self.active_tags
        if address in pair_cache:return pair_cache[address]
        answer=dict(result)
        rows={row.kind.removeprefix(PREFIX+"yes."):row for row in self.rows if isinstance(row.kind,str)
              and row.kind.startswith(PREFIX+"yes.") and allowed(requirement(row.route),scope)}
        for h in (0,60):
            for spend in (0,1):
                options=[(max(0,answer[h,PREFIX+"yes."+k][0]-answer[h,PREFIX+"no."+k][0]),row.name)
                         for k,row in rows.items() if row.reach>=h and row.route.access.spend<=spend and
                         (h,PREFIX+"yes."+k) in answer and (h,PREFIX+"no."+k) in answer]
                answer[h,PREFIX,spend]=max(options,default=(0.,"同预算无实际附赠伤害"))
        pair_cache[address]=answer
        return answer
    with patch.object(engine,"solve_class_level",work),patch.object(engine,"alternatives",with_bonus),patch.object(engine,"action_costs",lambda op,hi,s:prices(action_costs,op,hi,s,collector)),patch.object(TeamOpportunity,"table",with_team):
        yield True
