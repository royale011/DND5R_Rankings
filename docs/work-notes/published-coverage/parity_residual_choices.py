"""The same fixed choices for Python task cards and the source-qualified JS replay."""
from functools import cache

FOCUS={
    "Expert Sidekick":2,"Mystic":4,"Tamer":5,"Gunslinger":18,"Ranger (Revised)":8,
}
PATHS={"Order of the Mutant":7,"Hand of Dread":3,"Piss and Vinegar":3,"Squared Circle":3,"Street Saint":11,
       "Architect of Ruin":11,"Hellspeaker":3,"Painkiller":3,"Sanguine Knight":3,
       "Metamorph":10,"Psi Warper":3,"Psykinetic":6,"Telepath":3}
def eligible(card):
    name=card.source.name
    return card.lv>=min(FOCUS.get(card.cls,99),PATHS.get(name,99)) and (
        card.cls in FOCUS or card.cls in ("Psion","Illrigger","Pugilist","Blood Hunter") and name in PATHS)

def skill_add(card,name,ability,old):
    """Choose an already-proficient Athletics/Persuasion for the printed expertise."""
    if card.lv<3:return 0
    form=card.source.name
    if form=="Piss and Vinegar" and name=="Intimidation":return max(1,card.stat("str"))
    if (form,name) in (("Squared Circle","Athletics"),("Hellspeaker","Persuasion")):
        return max(0,card.stat(ability)+2*card.prof-old)
    if form=="Sanguine Knight" and name=="Religion":
        return max(0,card.stat(ability)+card.prof-old)
    return 0

def wearing_heavy(card):
    if card.cls!="Illrigger" or card.source.name!="Painkiller" or card.lv<3:return None
    # A shield is already credited by the native equipment profile. Central
    # gold tier gives chain, splint, then plate. Insufficient STR costs speed.
    return (16,17,18,18)[card.t-1]+2

def dread_magic(card):
    if card.cls!="Pugilist" or card.source.name!="Hand of Dread" or card.lv<3:return (),()
    rest="Misty Step" if card.mode=="拳套进攻" else "Disguise Self"
    return ("Eldritch Blast","Minor Illusion"),("Hex",*((rest,) if card.lv>=6 else ()))

def defense_save(card,attr):
    if card.cls=="Mystic" and card.lv>=4 and card.mode=="灵能支援" and card.window in ("简报＋短休","简报＋长休"):
        return card.prof if attr=="con" else -card.prof if attr=="wis" else 0
    return 0

def fix_raw(p):
    """All downstream actors consume the same paid configurations; keep other seats bytewise equal."""
    cls,form,n,mode=p["cls"],p.get("publication",{}).get("form"),p["level"],p["mode"]
    source_gate=PATHS.get(form,99) if cls in ("Psion","Illrigger","Pugilist","Blood Hunter") else 99
    if n<min(FOCUS.get(cls,99),source_gate) or not p.get("publication"):return p
    from copy import deepcopy
    p=deepcopy(p)
    p['publication']['residual']=True
    # The actual JS slot names are asserted via the canonical inputs.SKILLS map.
    from prepare import inputs
    names=list(inputs.SKILLS)
    for s,ability,stat in (("Intimidation","cha",5),("Athletics","str",0),("Persuasion","cha",5),("Religion","int",3)):
        if s not in names:continue
        ix=names.index(s);old=p['skills'][ix]
        if form=="Piss and Vinegar" and s=="Intimidation":p['skills'][ix]+=max(1,p['stat'][0])
        elif (form,s) in (("Squared Circle","Athletics"),("Hellspeaker","Persuasion")):
            p['skills'][ix]=max(old,p['stat'][stat]+2*p['pb'])
        elif (form,s)==("Sanguine Knight","Religion"):
            p['skills'][ix]=max(old,p['stat'][stat]+p['pb'])
            p['trained']=sorted(set(p['trained'])|{s})
    if form=="Painkiller":
        tier=1+(n>=5)+(n>=11)+(n>=17)
        baseline=16+int(tier>=2)+int(tier>=3)+2
        p['ac']+=max(0,baseline-(13+int(tier>=2)+min(2,p['stat'][1])+2))
        from physiology import scores
        score=scores(cls,n,mode,None)[0]
        if score<(13 if tier==1 else 15):p['speed']-=10
    if form=="Hand of Dread":
        p['known']=sorted(set(p['known'])|{'Eldritch Blast','Minor Illusion','Hex'})
        p['free']=sorted(set(p['free'])|{'Hex'})
        if n>=6:
            selected='Misty Step' if mode=='拳套进攻' else 'Disguise Self'
            p['known']=sorted(set(p['known'])|{selected})
            if selected=='Disguise Self':p['mastery']=sorted(set(p['mastery'])|{selected})
            else:p['free']=sorted(set(p['free'])|{selected})
        p['publication']['residualDread']=True
    return p
