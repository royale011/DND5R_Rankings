"""Compute the original ward, seal, alarm and simultaneous-role probes on the selected career."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
import subprocess
import hashlib
from .core import NOTES,packed
from .heliana import CUISINE,BIOMANCY


def measure(source,key,level,new,linked=False):
    import legacy_checks as deck
    from recon_cards import WINDOWS
    from alarm import signature
    from civil_trials import seal_signature
    from joint_trials import finish
    from mechanics import dice,hit,compress
    signal=[0.]*24;seal=[0.]*2;joint=[[0.]*3 for _ in range(12)]
    weights=Counter();movements={};profiles={}
    deck.sourcespell_to_engine()
    for w,base in source(key,level,linked):
        for period in WINDOWS:
            c=replace(base,window=period);mass=float(w)/len(WINDOWS);t=c.t
            original,routes,sg=deck.fieldpack(c);moves=list(original)
            if new and key==CUISINE and period in WINDOWS[2:] and c.lv>=3:
                moves.append(("Petit Fours / Sweet","temp","feature:sweetTreatBatchAndOneInspiration","bonus",
                              c.stat("cha"),1,c.bi,min(4,max(1,c.stat("cha"))),60,0,1,0,0))
            if new and key==BIOMANCY and c.lv>=3:
                for n,dist in (("Longstrider",5),("Spider Climb",5),("Darkvision",5),("Haste",30),("Water Breathing",30),("Stoneskin",5)):
                    if c.base_access(n) and c.rank:
                        from cards import SPELL
                        if n in SPELL and c.rank>=SPELL[n]["level"]:
                            moves.append((n+" / Biostimulation","heal","slot","main",2*c.rank,0,0,1,dist,0,1,0,0))
            moves=tuple(sorted(set(moves)))
            if moves!=original:
                from interventions import return_gate
                routes=tuple(return_gate(c,moves))
            ids=tuple(sorted(movements.setdefault(row,len(movements)) for row in moves))
            shape=(t-1,c.ready,c.save_mod("con"),ids,routes);weights[profiles.setdefault(shape,len(profiles))]+=mass
            success=deck.sig_scores(sg)
            for ix,a in enumerate(success):signal[ix]+=mass*a
            for ix,a in enumerate(deck.seals(seal_signature(c))):seal[ix]+=mass*a
            hits=[deck.shots(c,near) for near in (True,False)]
            if new and (getattr(c,"style","")=="Fast Food" or key==BIOMANCY and getattr(c,"stock_capsule",False)):
                for j,near in enumerate((True,False)):
                    case=c.style
                    if case=="Brutish" and not near:continue
                    att=c.stat("dex") if case=="Fast Food" else max(c.stat("int"),c.stat("str" if case=="Brutish" else "dex"))
                    faces=10 if case=="Brutish" else 4 if near else 6;num=2 if case=="Brutish" else 1
                    h,crit=hit(c,c.prof+att);dist=compress([(0,1-h)]+[(x,p*(h-crit)) for x,p in dice(num,faces,att)]+[(x,p*crit) for x,p in dice(num*2,faces,att)])
                    hits[j]=max(hits[j],finish(dist,2,(6,12,20,25)[t-1]))
            for near,spread,job in product((0,1),(0,1),range(3)):
                i=(near*2+spread)*3+job;support=success[(job*2+spread)*4+3]
                for j,x in enumerate((hits[near],support,hits[near]*support)):joint[i][j]+=mass*x
    req={"moves":[dict(zip(deck.FIELDS,m)) for m in sorted(movements,key=movements.get)],"profiles":[dict(t=t,ready=r,con=c,options=o,gate=g) for t,r,c,o,g in sorted(profiles,key=profiles.get)],
         "seed":831127,"screen":128,"confirm":2048}
    p=subprocess.run(["node",str(NOTES/"overall-score-trial/ward_rolls.mjs")],input=packed(req).encode(),capture_output=True)
    if p.returncode:raise ValueError((key,level,p.stderr.decode(errors="replace")[-1500:]))
    data=json.loads(p.stdout)
    ward=[[sum(p*data[i][n][what][j] for i,p in weights.items()) for what,j in (("values",7),("defense",0))] for n in range(16)]
    return {"ward":ward,"alarm":signal,"joint":joint,"seal":seal,
            "ward_input_sha256":hashlib.sha256(packed(req).encode()).hexdigest()}
