"""Record a declared subclass reaction on the actual event, before proposing an SCC alternative."""
import hashlib
from pathlib import Path

def applicable(key,level):
    return (key.startswith("Sorcerer/Wild Magic Sorcery/") or key.startswith("Sorcerer/Wild Magic/")) and level>=6 or \
           key.startswith("Wizard/Chronurgy Magic/") and level>=2

def receipt():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

def portfolio(key,level,ports):
    if not applicable(key,level):return ports
    result={}
    for lane,raw in ports.items():
        fresh=[]
        for r in raw:
            wild="左右逢源" in r.name
            time="时间变换" in r.name or "收束未来" in r.name
            if not (wild or time):fresh.append(r);continue
            seq=[]
            for tr in r.turns:
                events=[]
                for e in tr:
                    declared=(wild and e.get("savePenaltyDie")==4 or time and e.get("firstSaveFailProbability") is not None)
                    if declared:e=dict(e,actionEconomy="reaction") if e.get("simulacrumActor") else dict(e,ownReaction=True)
                    events.append(e)
                seq.append(events)
            fresh.append(r.variant(turns=seq))
        result[lane]=fresh
    return result
