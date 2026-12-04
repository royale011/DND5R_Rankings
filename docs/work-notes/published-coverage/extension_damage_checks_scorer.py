"""Whole official-class portfolios should agree before and after the expanded scoring adapter."""
from hashlib import sha256
from types import SimpleNamespace
import json
from extension_damage_sources import ROOT
from extension_damage_engine import character_context
from extension_damage_kernel import MATRIX,Stream,program
from official_damage_export import save
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.measure import dice_event

def measured(stream):
    def run(jobs,n,seed):
        converted=[{**j,"turns":[[dice_event(e) for e in tr] for tr in j["turns"]]} for j in jobs]
        return stream(converted,n,seed)
    return run
def checks():
    stock=Stream(MATRIX/"simulate.mjs");expanded=Stream(program()[0]);rows=[]
    try:
        for cls,lv in (("Fighter",1),("Wizard",5)):
            ports={l:engine.native(cls,lv,l) for l in LANES}
            args=cls,lv,256,8192,engine.SEED
            _,_,reference=engine.solve_class_level(*args,portfolios=ports,party=True,simulation=measured(stock))
            with character_context(SimpleNamespace(cls=cls)):
                _,_,actual=engine.solve_class_level(*args,portfolios=ports,party=True,simulation=measured(expanded))
            if reference!=actual:raise ValueError(("整本职菜单不等",cls,lv))
            for l in LANES:
                a,b=reference[l],actual[l]
                encoded=json.dumps(a,sort_keys=True,separators=(",",":")).encode()
                rows.append((cls,lv,l,len(ports[l]),a["N"]["attributed"],b["N"]["attributed"],a["own"]["attributed"],
                             b["own"]["attributed"],a["base"],b["base"],sha256(encoded).hexdigest()))
    finally:stock.close();expanded.close()
    save("extension-damage-official-scorer-controls.csv",("官方职业","等级","lane","本职候选数","原N%","转接N%","原own%","转接own%",
         "原正式%","转接正式%","相同全部机会与路线SHA256"),rows)
    print("完整职业菜单逐栏核对",len(rows),flush=True)
if __name__=="__main__":checks()
