"""Lorehold's real Medium statue and chosen role. Its own combat turn follows the owner's."""
from dataclasses import replace
from functools import lru_cache
import csv,gzip
from math import fsum
from .store import HERE

TAG="lorehold_bonded_statue"
@lru_cache(None)
def rest_frequency(level):
    path=HERE/"setting-damage-opportunity-priors.csv.gz"
    with gzip.open(path,"rt",encoding="utf-8-sig") as stream:
        values=[float(r["雕像与已完休息"]) for r in csv.DictReader(stream) if r["环境"]=="arcavios" and
                r["版本"]=="G" and int(r["等级"])==level]
    if len(values)!=16:raise ValueError(("two confirmation seeds for each of eight common statue windows",level,len(values)))
    return fsum(values)/len(values)

def scopes(sheet,original):
    if sheet.lv<3 or not sheet.has("Ancient Companion"):return original
    from dpr.area_conditions import PreparedScopes
    p=rest_frequency(sheet.lv);out={}
    for v,groups in original.items():
        out[v]={st|extra:weight*share for st,weight in groups.items() for extra,share in ((frozenset(),1-p),(frozenset([TAG]),p)) if share}
    return PreparedScopes(out,sheet.cls,sheet.lv,None,sheet.career)

def routes(sheet,lane,base):
    if sheet.lv<3 or not sheet.has("Ancient Companion"):return []
    from dpr.resource_matrix.model import Access,Route,attack,auto,dice
    from extension_damage_weapons import attack_event,rider
    from dpr.resource_matrix.subclasses.full_helpers import ba_free
    if lane.endswith("aoe"):return []
    close=lane.startswith("close");sus=lane.endswith("sustained")
    found=[];mode=sheet.person.mode
    pet=attack(dice(1,8),2+sheet.pb,sheet.pb+sheet.mod,offTurn=True,pet=True,deployedActor=True,classCompanion=True,
               actionEconomy="companion own turn after owner")
    # The body gains another attack only when the printed Warrior option says so.
    # Class level 6 is the master's own cantrip/weapon ability, not an assumed double pet attack.
    arm=attack_event(sheet,close)
    for r in base:
        if r.access.gear or r.access.allies or r.deploy or r.portable_area:continue
        if sheet.has("Lessons of the Past") and mode=="warrior" and arm:
            seq=[]
            for tr in r.turns:
                line=list(tr)
                if any(e.get("cantrip") and not e.get("pet") and e.get("actionEconomy")!="bonus" for e in tr):
                    line.append(dict(arm[2],dice=arm[2]["dice"]+dice(1,8)))
                seq.append(line)
            if seq!=r.turns:found.append(r.variant(name=r.name+"／Warrior Lessons",turns=seq,deploy=TAG))
        if sheet.has("Lessons of the Past") and mode=="sage":
            seq=[]
            for tr in r.turns:
                eligible=next((i for i,e in enumerate(tr) if e.get("castSpell") and not e.get("cantrip") and not e.get("pet")),None)
                line=list(tr)
                if eligible is not None:
                    e=line[eligible]
                    if e["kind"]=="attack":line[eligible]=rider(e,"Sage Lessons",dice(1,8),crit=False)
                    elif e["kind"]=="save" and not e.get("half"):
                        line[eligible]=dict(e,firstFailExtra=[*e.get("firstFailExtra",[]),*dice(1,8)])
                    elif e["kind"] in ("auto","save") and sum(x[0]*x[2] if len(x)>2 else x[0] for x in e.get("dice",()))+e.get("flat",0)>=2:
                        line.insert(eligible+1,auto(dice(1,8),targets=1))
                seq.append(line)
            if seq!=r.turns:found.append(r.variant(name=r.name+"／Sage Lessons",turns=seq,deploy=TAG))
        if not sus:continue
        for far in ([False] if close else [False,True]):
            if far and r.reach<60:continue
            seq=[[ *line, *([pet] if ba_free(r,i) and (not far or i>=1) else [])] for i,line in enumerate(r.turns)]
            if seq==r.turns:continue
            name=r.name+"／Spirit Strike"+("" if close else "［长投］" if far else "［近投］")
            found.append(r.variant(name=name,turns=seq,reach=r.reach if close or far else min(r.reach,30),deploy=TAG,
                       ledger="实际在10尺内的中型独立雕像、有完结的休息、已缔结所选形态；主人附赠命令，打击发生在伙伴自己的紧后回合。"+r.ledger))
    return found
