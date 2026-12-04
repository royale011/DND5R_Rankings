"""Per-day and per-rest resources for printed classes and actual companion stat blocks."""
import re
from fractions import Fraction
from casting_book import raw_table,base_subject,numeric
from physiology import SIDEKICKS,side_template
def dice_value(x):
    if isinstance(x,dict):
        d=(x.get('toRoll') or [{}])[0];return [d.get('number',0),d.get('faces',0)]
    m=re.search(r'(\d+)d(\d+)',str(x));return list(map(int,m.groups())) if m else [0,0]
def fractions(x):return Fraction({'⅛':'1/8','¼':'1/4','½':'1/2'}.get(str(x),str(x)))
def class_pack(c):
    cls=c.cls;lv=c.lv;s=base_subject(cls)
    def val(k):return numeric(raw_table(s,lv,k))
    def dv(k):return dice_value(raw_table(s,lv,k))
    bag={}
    if cls=='Blood Hunter':
        bag.update(hemo=4+2*sum(lv>=i for i in (5,11,17)),maledict=1+sum(lv>=i for i in (6,13,17))+int(lv>=3 and c.source.name=='Order of the Ghostslayer'),mastery=True)
    elif cls=='Illrigger':bag.update(seals=val('Seals'),sealDice=dv('Seal Damage'),conduit=val('Infernal Conduit Dice'),mastery=True)
    elif cls=='Gunslinger':bag.update(risk=dv('Risk Dice'),mastery=True)
    elif cls=='Pugilist':bag.update(moxie=val('Moxie Points'),fists=dv('Fisticuffs'))
    elif cls=='Warlord':
        from warlord_rules import budget
        grants=budget(lv,c.source.obj.get('shortName',''))
        bag.update(lead=grants['count'],leadDie=grants['faces'],leadTurn=grants['perTurn'],warlordBook='KT-CLL')
    elif cls=='Mystic':
        from source_actions_psionics import sheet
        regular,additional,talents=sheet(c.key,lv,c.mode);chosen=[*regular,*additional]
        bag.update(psi=val('Psi Points'),psiLimit=val('Psi Limit'),disciplines=chosen,masteries=sum(lv>=i for i in (11,13,15,17)),
                   specialPsi=11 if lv>=15 else 9,psiTalents=talents)
    elif cls=='Psion':bag.update(energy=dv('Energy Die'))
    elif cls=='Kindred':
        from parity_careers import career
        chosen=career(cls,lv,c.source.name if not c.source.base else "",c.mode)['feats']
        bag.update(blood=val('Blood Points')+(max(1,c.stat('con')) if 'Vitae Concentration' in chosen else 0),feed=dv('Feed Dice'))
    elif cls=='Apothecary':bag.update(healerKit=True,restFive=(lv==20))
    elif cls=='Tamer':
        from source_actions_companions import companion_choice,eligible,profile
        name,src=companion_choice(lv,c.mode);r=eligible(lv)[name,src][1];sheet=profile(lv,name,src)
        body=parse_pet(r,lv,sheet)
        bag.update(pet=body,petSpells=sorted(sheet['known']),petReady=True)
    elif cls in SIDEKICKS:
        from sidekick_options import picks
        template=side_template(c)
        bag.update(template=template['name'],role=c.mode.split('/')[0],hd=int(re.search(r'd(\d+)',template['hp']['formula'])[1]),
                   originalSpells=picks(template,cls),parry=any(a['name']=='Parry' for a in template.get('reaction',[])))
    elif cls=='Magus':bag.update(mastery=True,swordSorcery=lv>=5)
    elif cls=='Monster Hunter':bag.update(mastery=True,expertStrike=lv>=5)
    elif cls in ('Treasure Hunter','Messenger'):bag['sneak']=dv('Sneak Attack')
    if lv>=3 and c.source.source=='UA2021MagesOfStrixhaven' and 'Lorehold' in c.source.name:
        bag.update(ancient=True,transportStatue=c.stock=='旅行物资',pet=dict(name='Ancient Companion',source=c.source.source,hit=c.prof+c.prime,dice=1,die=8,
            flat=2+c.prof,attacks=1,hp=5+5*lv,ac=16 if 'warrior' in c.mode else 14,fly=False,action='Spirit Strike',type='force'))
    return bag

def parse_pet(r,lv,sheet):
    physical=[]
    for e in r.get('action',[]):
        if e.get('name') not in sheet['physicalActions']:continue
        t=str(e.get('entries',[]))
        h=re.search(r'\{@hit (\d+)',t);roll=re.search(r'\{@damage (\d+)d(\d+)(?:\s*\+\s*(\d+))?',t)
        if h and roll:physical.append((int(h[1]),int(roll[1]),int(roll[2]),int(roll[3] or 0),e['name']))
        elif h and re.search(r'\{@h\}\s*1\s',t):physical.append((int(h[1]),0,1,1,e['name']))
    hit,n,d,f,action=max(physical,key=lambda v:v[1]*(v[2]+1)/2+v[3],default=(0,0,1,0,'Dodge'))
    if not n and f==0:action='Dodge'
    hp=r['hp']['average'];hd=r['hp'].get('formula','1d4');face=int(re.search(r'd(\d+)',hd)[1])
    hp+=sheet['training'][1]*(face//2+1+(r['con']-10)//2)
    ac=r['ac'][0];ac=ac if isinstance(ac,int) else ac['ac']
    return dict(name=r['name'],source=r['source'],hit=hit+max(0,sheet['PB']-2),dice=n,die=d,flat=f,attacks=1,hp=max(1,hp),ac=ac,
                fly=bool(r.get('speed',{}).get('fly')),action=action,cr=float(fractions(r['cr'])))
