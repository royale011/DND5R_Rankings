"""Check two exclusive printed weapon sheets in both orders, before and after optional SCC support."""
from official_damage_barbs_inputs import OUT,save,key_digest
from official_damage_barbs_extension import combined,context
from official_damage_barbs_full import funded_scopes
from extension_damage_engine import character_context,portfolios,scopes
from extension_damage_sources import subjects,cohort
from extension_damage_kernel import Stream,program
from dpr.resource_matrix import engine
from math import isclose

def run():
    from functools import lru_cache
    from types import FunctionType
    import official_damage_barbs_actions as actions
    key=next(k for k,s in subjects().items() if s.cls=="Warlord" and s.obj.get("shortName")=="Paragon")
    sheets=[s for _,s in cohort(key,3)];assert {s.person.kit for s in sheets}=={"shield","ranged"}
    old=Stream(program()[0]);new=Stream(combined()[0]);rows=[];checks={}
    active=actions.priced_solver
    @lru_cache(None)
    def legacy(original):
        f=active(original)
        return FunctionType(f.__code__,dict(f.__globals__),f.__name__,f.__defaults__,f.__closure__)
    try:
        for order,items in (("正",sheets),("反",reversed(sheets))):
            legacy.cache_clear()
            for card in items:
                args=card.cls,3,256,8192,engine.SEED;lane="ranged_sustained";ps=portfolios(card);sc=scopes(card)
                with character_context(card):
                    assert engine.solve_class_level.__globals__["extend"] is engine.extend
                    original=engine.solve_class_level(*args,lanes=[lane],portfolios=ps,deployments=sc,party=True,simulation=old)[2][lane]
                with context(card):
                    assert engine.solve_class_level.__globals__["extend"] is engine.extend
                    actual=engine.solve_class_level(*args,lanes=[lane],portfolios=ps,deployments=funded_scopes(sc,card.cls,3,None,card.career),party=True,simulation=new)[2][lane]
                actions.priced_solver=legacy
                try:
                    with context(card):
                        before=engine.solve_class_level(*args,lanes=[lane],portfolios=ps,deployments=funded_scopes(sc,card.cls,3,None,card.career),party=True,simulation=new)[2][lane]
                finally:actions.priced_solver=active
                if actual!=before:raise ValueError(("无本人SCC的两武器冻结与现行分歧",card.label,order))
                for n in ("N","own"):
                    if not isclose(original[n]["attributed"],actual[n]["attributed"],rel_tol=0,abs_tol=2.e-10):raise ValueError((card.label,n,original[n],actual[n]))
                values=key_digest(original),key_digest(actual)
                if card.label in checks and checks[card.label]!=values:raise ValueError(("卡序改变",card.label,order))
                checks[card.label]=values
                rows.append((order,card.label,card.printed_weapons[False]["name"],original["N"]["attributed"],
                     actual["N"]["attributed"],original["own"]["attributed"],actual["own"]["attributed"],*values))
    finally:actions.priced_solver=active;old.close();new.close()
    save(OUT/"extension-barbs-dpr-weapon-order-controls.csv",("次序","固定卡","远程武器","原N%","加外援后N%","原own%",
         "加外援后own%","原全部投影SHA256","当前全部投影SHA256"),rows);print("两武器两次序",len(rows),flush=True)
if __name__=="__main__":run()
