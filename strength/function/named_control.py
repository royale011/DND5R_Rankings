"""Independent task battery on a single multiclass manuscript body, spell inventory and action ledger."""
from __future__ import annotations
import argparse
from dataclasses import dataclass,replace
from itertools import product
from types import SimpleNamespace
from pathlib import Path
import gzip
import json
import sqlite3
import subprocess
import sys
import hashlib
from .core import *
from .named_profiles import inputs,SHORT
from .named_scenes import addr
from strength.storage import atomic_bytes
from strength.damage.named_cards import card as manuscript


def measure(stage,key,variant,lv,*,output=None):
    sys.path.insert(0,str(PUB));import legacy_checks as deck
    from actor import Subject,active_rules, SUBS
    from cards import SPELL
    from trial import adjust
    from common import tier as band
    from recon_cards import WINDOWS
    from mechanics import dice,compress,hit
    from alarm import signature
    from interventions import moves,return_gate
    from civil_trials import seal_signature,transport_signature,relay
    from joint_trials import finish
    source=manuscript(stage,key,lv,variant);q=inputs(source);levels=source["levels"]
    shas=hashlib.sha256(packed([source,q,sha(Path(__file__))]).encode()).hexdigest()
    path=Path(output) if output is not None else addr(key,variant,lv).with_suffix(".controlled.gz")
    if path.is_file() and json.loads(gzip.decompress(path.read_bytes())).get("inputs")==shas:return
    free=set(q["free"]);arc=set(q["arcanum"]);legacy_sub={}
    for cls,name in q["subclass"].items():
        vals=[i for i,s in SUBS.items() if s.cls==cls and s.short==name]
        if vals:legacy_sub[cls]=next((i for i in vals if i.endswith(("/XPHB","/EFA"))),vals[0])
    @dataclass(frozen=True)
    class Career(Subject):
        @property
        def core(self):return True
        @property
        def t(self):return band(lv)
        @property
        def prof(self):return source["proficiency"]
        @property
        def spec(self):
            return SUBS[legacy_sub[self.cls]] if self.cls in legacy_sub else SimpleNamespace(short="",file_class=self.cls.lower(),source="XPHB",record={},features=[],cls=self.cls)
        @property
        def rules(self):
            return active_rules(legacy_sub[self.cls],self.lv,self.mode) if self.cls in legacy_sub else {}
        @property
        def known(self):return tuple(q["known"])
        @property
        def extra(self):return tuple(frozenset(x) for x in (q["always"],free,(),q["written"]))
        @property
        def gear(self):return frozenset(["ring"] if "Ring of Protection" in source.get("locked_equipment",()) else [])
        @property
        def slots(self):
            a=list(source["spell_slots"]);p=source["pact_slots"]
            if p["count"]:a[p["rank"]-1]+=p["count"]
            return tuple(a)
        def stat(self,s):return source["modifiers"][s]
        @property
        def prime(self):
            return source["spellcasting"].get(self.cls,{}).get("mod",self.stat("wis") if self.cls=="Monk" else max(self.stat("dex"),self.stat("str")))
        @property
        def hp(self):return source["hit_points"]
        @property
        def ac(self):return source["action_economy"].get("armor_class",q["ac"])
        @property
        def speed(self):return q["speed"]
        @property
        def aura(self):return q["aura"]
        @property
        def genius(self):return q["resources"].get("flash_of_genius",{}).get("long",0)
        @property
        def bi(self):return q["resources"].get("bardic_inspiration",{}).get("die",0)
        @property
        def intervention(self):return False
        @property
        def greater(self):return False
        @property
        def attacks(self):return source["action_economy"]["weapon_attacks_per_Attack"]
        def trained(self,s):return ("Sleight of Hand" if s=="Sleight" else s) in q["trained"]
        def expert(self,s):return ("Sleight of Hand" if s=="Sleight" else s) in q["expertise"]
        def mod(self,s,attr):
            if s in q["skills"]:return q["skills"][s]
            return self.stat(attr)+self.prof*(int(self.trained(s))+int(self.expert(s)))+q["extra_skill_modifiers"].get(s,0)
        def save_mod(self,a):return q["saves"][("str","dex","con","int","wis","cha").index(a)]
        def save_options(self,attr,dc,reason,limited_use):
            out=list(super().save_options(attr,dc,reason,limited_use))
            if attr=="con" and reason=="focus" and ("Eldritch Mind" in q["invocations"] or any(f["name"]=="War Caster" for f in source["features"])):
                from mechanics import R,adv,check
                out.append(R(adv(check(dc,self.save_mod(attr))),"实际取得的战地施法者或魔能意志，专注豁免优势不叠加"))
            return out
        def base_access(self,n,ritual=False):
            owner=q["spell_owners"].get(n)
            record=SPELL.get(n,{})
            if owner and owner!=self.cls and owner in source["spellcasting"] and (
                    record.get("savingThrow") or record.get("spellAttack") or n in ("Healing Word","Cure Wounds","Mass Healing Word")):return ""
            if n in free:return "子职免槽"
            if n in arc:return "秘奥"
            if n in q["known"]:return "常备"
            if n in q["written"] and (self.window==WINDOWS[3] or self.window==WINDOWS[2] and levels.get("Wizard",0)>=5):return "换备"
            if ritual and n in q["written"] and record.get("meta",{}).get("ritual"):return "书中仪式"
            return ""
        def ordinary_strike(self,near):
            w=q["weapons"][int(near)];h,k=hit(self,w["hit"])
            d=compress([(0,1-h)]+[(x,p*(h-k)) for x,p in dice(w["dice"],w["die"],w["flat"])]+[(x,p*k) for x,p in dice(2*w["dice"],w["die"],w["flat"])])
            return d,self.attacks,w["name"]
    # The common panels call the centrally imported weapon executor. Replace
    # only an actual Career instance inside this isolated named-build process.
    import mechanics
    original=mechanics.weapon_roll
    def paid_weapon(c,near,*args,**kw):
        return c.ordinary_strike(near) if isinstance(c,Career) else original(c,near,*args,**kw)
    bindings=[]
    for m in list(sys.modules.values()):
        if getattr(m,"__dict__",{}).get("weapon_roll") is original:
            bindings.append(m);m.weapon_roll=paid_weapon
    matrices=[[0.]*4 for i in range(11)];alarms=[0.]*24;civil=[0.]*6;joint=[[0.]*3 for _ in range(12)]
    ward_cards=[];move_ids={}
    try:
        for win in WINDOWS:
            views=[Career(c,n,window=win,key=legacy_sub.get(c,"")) for c,n in levels.items()]
            for i,fn in enumerate(deck.PANEL):
                actual=[adjust(v,i,fn(v)) for v in views]
                for j in range(4):matrices[i][j]+=max(o[j].p for o in actual)/len(WINDOWS)
            source_f=any(x["name"]=="Alert" for x in source["features"])
            signatures=[]
            for c in views:
                sig=list(signature(c));sig[8]=source_f;signatures.append(tuple(sig))
            sigrows=[deck.sig_scores(s) for s in signatures]
            for k in range(24):alarms[k]+=max(s[k] for s in sigrows)/len(WINDOWS)
            seals=[deck.seals(seal_signature(v)) for v in views];sig=[transport_signature(v) for v in views]
            for j in range(2):civil[j]+=max(r[j] for r in seals)/len(WINDOWS)
            for j in range(4):civil[2+j]+=max(relay(s,j) for s in sig)/len(WINDOWS)
            union=tuple(sorted({m for c in views for m in moves(c)}))
            gates=[return_gate(c,union) for c in views]
            gate=(gates[0][0],max(g[1] for g in gates),
                  tuple(sorted({s for g in gates for s in g[2]})),tuple(sorted({s for g in gates for s in g[3]})),
                  *(tuple(max(g[i][m] for g in gates) for m in range(16)) for i in (4,5)))
            ward_cards.append(dict(t=band(lv)-1,ready=win!=WINDOWS[0],con=views[0].save_mod("con"),options=sorted(move_ids.setdefault(o,len(move_ids)) for o in union),gate=gate))
            hits=[max(finish(*v.ordinary_strike(near)[:2],(6,12,20,25)[band(lv)-1]) for v in views) for near in (True,False)]
            for near,spread,job in product((0,1),(0,1),range(3)):
                j=(near*2+spread)*3+job;passive=max(s[(job*2+spread)*4+3] for s in sigrows)
                for k,x in enumerate((hits[near],passive,hits[near]*passive)):joint[j][k]+=x/len(WINDOWS)
    finally:
        for m in bindings:m.weapon_roll=original
    req={"moves":[dict(zip(deck.FIELDS,o)) for o in sorted(move_ids,key=move_ids.get)],"profiles":ward_cards,"seed":831127,"screen":128,"confirm":2048}
    rr=subprocess.run(["node",str(NOTES/"overall-score-trial/ward_rolls.mjs")],input=packed(req).encode(),capture_output=True)
    if rr.returncode:raise ValueError(("independent ward confirmation failed",key,lv,rr.stderr.decode(errors="replace")[-1800:]))
    z=json.loads(rr.stdout)
    ward=[[sum(x[j][field][k] for x in z)/len(z) for field,k in (("values",7),("defense",0))] for j in range(16)]
    result={"id":key,"variant":variant,"level":lv,"inputs":shas,"source":source["source_sha256"],"panel":[[float(v) for v in axis] for axis in matrices],
            "alarm":alarms,"civil":civil,"joint":joint,"ward":ward,"source_controls":{"classes":levels,"gear":source.get("locked_equipment",[]),"shared_pools":q["resources"]}}
    path.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(path,gzip.compress(packed(result).encode(),mtime=0))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("--levels",type=int,nargs="+",required=True);p.add_argument("--keys",nargs="+");q=p.parse_args()
    with sqlite3.connect((q.stage/"damage-build-cards.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        for lv in q.levels:
            for key,variant in db.execute("SELECT id,variant FROM build WHERE level=? ORDER BY id,variant",(lv,)):
                if q.keys and not any(k in key for k in q.keys):continue
                measure(q.stage,key,variant,lv);print("build functionality",key,variant,lv,flush=True)
