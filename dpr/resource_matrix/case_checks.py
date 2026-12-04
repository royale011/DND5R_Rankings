"""Action substitutions and realized vs conditional peaks of the two comparison cases."""
from .engine import SEED, extend, native, node
from .holdouts import knight
from .model import targets
from .scoring import VIEWS, fits


def knight_comparisons(samples=131072):
    rows=[]
    for lv in (3,7,10,13,17,18,19,20):
        target=targets()[lv,"ranged_aoe"]
        candidates=knight(lv,"ranged_aoe")
        seen=set();picked=[]
        for r in candidates:
            key=r.name
            if key in seen or "两换＋一换" in key:continue
            if not any(x in key for x in ("酸液飞溅","粉碎音波","火球术","冰风暴","束缚冰霜")):continue
            seen.add(key);picked.append(r)
        for full in (False,True):
            jobs=[dict(target=target,turns=r.turns,boon=lv>=19,salt=lv,countWeapons=full) for r in picked]
            data=node(jobs,samples,SEED+47)
            for r,(raw,cap,kill,se) in zip(picked,data):
                rows.append([lv,target["cr"],target["hp"],"全回合" if full else "范围部分",r.name,
                             raw,cap,100*cap/(target["hp"]*target["count"]),kill*100,se,r.ledger])
    return rows


def peak_comparisons(samples=131072):
    rows=[]
    # Identical 553 HP / AC 23 comparison; this synthetic target has no
    # head-loss shortcut. Conditional paralysis requires a third ally, no LR.
    for char in ("Fighter","EldritchKnight","ValorTurret"):
        lv=20;lane="close_burst";target=targets()[20,lane]
        routes=extend(char,lv,lane,native(char,lv,lane),target)
        for state,para in (("N",False),("A",False),("Xs",False),("Xt",False),("Xt",True)):
            rs=[r for r in routes if fits(r.access,VIEWS[state]) and any(e.get("kind")=="attack" for tr in r.turns for e in tr)
                and r.loadout!="形态" and (char!="ValorTurret" or not para or r.reach<=15)]
            if para:rs=[r for r in rs if "预警术" not in r.name]  # paralysis supplies advantage
            jobs=[dict(target=target,turns=r.turns,boon=char!="ValorTurret" and r.boon,salt=184,paralyzed=para) for r in rs]
            rough=node(jobs,1536,SEED+23)
            ids=sorted(range(len(rs)),key=lambda i:rough[i][0],reverse=True)[:8]
            exact=node([jobs[i] for i in ids],samples,SEED+89)
            ii=max(range(len(ids)),key=lambda i:exact[i][0]);r=rs[ids[ii]]
            raw,cap,kill,se=exact[ii]
            rows.append([char,state,"有" if para else "无",r.name,raw,cap,100*cap/target["hp"],kill*100,se,r.ledger])
    return rows
