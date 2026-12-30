"""Paid 1–20 Battle Master alternatives. The manuscript stays immutable."""
from __future__ import annotations
from copy import deepcopy
from functools import lru_cache
import json

from ..damage.named_cards import card
from ..damage.named_features import capacities
from ..function.named_profiles import raw
from ..storage import ROOT

SOURCE = 'build:战士 ／ 游侠：远程武器专家'
PARENT = 'Fighter/Battle Master/XPHB'
SLUG = SOURCE.split('：')[1]
KITS = {
    'support': ('Guidance', 'Healing Word'),
    'reach': ('Thorn Whip', 'Healing Word'),
    'control': ('Guidance', 'Entangle'),
    'thorns': ('Thorn Whip', 'Entangle'),
}
STYLES = {'archer': 'Archery', 'single': 'Dueling', 'twin': 'Two-Weapon Fighting'}
ARCHER = (
    (6,'Sharpshooter',{'dex':1}), (8,'Ability Score Improvement',{'dex':2}),
    (12,'Resilient: Wisdom',{'wis':1}), (14,'Ability Score Improvement',{'con':2}),
    (16,'Ability Score Improvement',{'con':2}), (19,'Boon of Combat Prowess',{'wis':1}),
)
MELEE = (
    (4,'Ability Score Improvement',{'dex':1,'wis':1}), (6,'Ability Score Improvement',{'dex':2}),
    (8,'Ability Score Improvement',{'con':2}), (12,'Resilient: Wisdom',{'wis':1}),
    (14,'Ability Score Improvement',{'con':2}), (16,'Ability Score Improvement',{'wis':2}),
    (19,'Boon of Combat Prowess',{'wis':1}),
)


@lru_cache(None)
def equipment(style):
    root=ROOT/'5etools-src/data'
    gear = json.loads((root/'items-base.json').read_bytes())['baseitem']
    gear += json.loads((root/'items.json').read_bytes())['item']
    items={r['name']:r for r in gear if r.get('source')=='XPHB'}
    base=next(c for c in json.loads((root/'class/class-fighter.json').read_bytes())['class']
              if c['source']=='XPHB' and c['name']=='Fighter')
    opening=base['startingEquipment']['defaultData'][0]
    names=['Studded Leather Armor','Longbow','Arrows (20)','Quiver',"Dungeoneer's Pack"]
    names+=['Rapier'] if style=='single' else ['Shortsword','Scimitar']
    if style=='single':
        cash=opening['C'][0]['value']-sum(items[k]['value'] for k in names)
        if cash!=2100:
            raise ValueError('check starting gold and purchase prices')
    else:
        granted={r['item'].split('|')[0].lower() for r in opening['B'] if 'item'in r}
        if granted!={k.lower()for k in names}:
            raise ValueError('check starting equipment B')
        cash=next(r['value']for r in opening['B']if 'value' in r)
    if any(items[k]['mastery']!=[m+'|XPHB'] for k,m in
           [('Longbow','Slow'),('Shortsword','Vex'),('Rapier','Vex'),('Scimitar','Nick')]):
        raise ValueError('changed weapon properties')
    return tuple(names),cash,sum(items[n]['weight']for n in names)


def fighter_card(folder,level,style):
    if style=='hybrid':
        return card(folder,SOURCE,level)
    if style not in STYLES or not 1<=level<=20:
        raise ValueError((level,style))
    # The first five levels match the published archer. Both melee paths
    # branch at level 1, before either their combat style or first feat.
    start=5 if style=='archer' else 3
    c=deepcopy(card(folder,SOURCE,min(level,start)))
    if level>start:
        c.update(level=level,levels={'Fighter':level},proficiency=2+(level-1)//4)
        for at,feat,changes in (ARCHER if style=='archer' else MELEE):
            if level<at:continue
            if feat=='Resilient: Wisdom':
                c['save_training'].append('wis')
            for key,n in changes.items():c['stats'][key]+=n
            c['ability_history'][str(at)]=changes.copy()
            c['features'].append({'at':at,'name':feat})
        if max(c['stats'].values())>20 or c['spells']['prepared'].get('Ranger'):
            raise ValueError('unpaid progression')
        c['modifiers']={k:(v-10)//2 for k,v in c['stats'].items()}
        c['hit_points']=4+level*(6+c['modifiers']['con'])
        c.update(capacities(SLUG,c))
    c['fighting_style']=STYLES[style]
    if style=='single':
        c['weapons']['near']='Rapier'
    return c


def profile(folder,level,style,kit,world,*,reserve=False,arrows=20):
    if arrows not in (20,40,60) or type(arrows) is not int:
        raise ValueError('unregistered ammunition budget')
    c=fighter_card(folder,level,style)
    feat='Magic Initiate (Druid)'
    cantrip,spell=KITS[kit]
    picks=[cantrip,'Starry Wisp',spell]
    if [world['spells'][s]['level']for s in picks]!=[0,0,1] or feat not in c['spells']['limited_uses']:
        raise ValueError('wrong feat progression')
    c['spells']['limited_uses'][feat]=picks
    p=raw(c,world)
    style='archer' if style=='hybrid' else style
    q=p['named']
    # The encounter array only encodes the class bundle and purchased ammunition.
    # Verify the complete background ledger independently before admitting it.
    supplies(style,'B',arrows)
    names,cash,weight=equipment(style)
    for _ in range(arrows//20-1):  # extra arrows and quivers purchased before departure
        names+=('Arrows (20)','Quiver')
        cash-=200
        weight+=2
    if cash<0 or weight>15*c['stats']['str']:
        raise ValueError('unfunded equipment')
    q.update(arrows=arrows,style=STYLES[style],startingGear=names,coinsCP=cash,gearLB=weight)
    if reserve:q['reserveSpell']=spell
    if style!='archer':
        # Neither variant selected Archery. Dueling requires a free off hand.
        far,close=q['weapons']
        if far['hit']!=p['stat'][1]+p['pb']:
            raise ValueError('an unpaid fighting style changed ranged accuracy')
        close['mastery']='Vex'
        if style=='single':
            close['flat']+=2
        else:
            q['offhand']=dict(close,name='Scimitar',type='slashing',mastery='Nick')
    if q['weapons']!=p['publication']['weapon'] or p['prime']!=p['stat'][4]:
        raise ValueError('inconsistent selected loadout')
    return p


@lru_cache(None)
def supplies(style,guide,arrows):
    """Audit the separate class and Guide receipts, including unspent gold.

    The original specifies the class package only. Guide A is an acquisition
    witness, not permission to use an unpurchased component pouch. The simulated
    variants all use Guide B plus explicit purchases before the job is known.
    """
    if style not in STYLES or guide not in ('A','B') or type(arrows)!=int or arrows not in (20,40,60):
        raise ValueError('unknown starting condition')
    root=ROOT/'5etools-src/data'
    background=next(r for r in json.loads((root/'backgrounds.json').read_bytes())['background']
                    if r['name']=='Guide' and r['source']=='XPHB')
    grant=background['startingEquipment'][0][guide]
    items={r['name'].lower():r for f,key in [('items','item'),('items-base','baseitem')]
           for r in json.loads((root/(f+'.json')).read_bytes())[key] if r.get('source')=='XPHB'}
    if items['quiver']['value']!=100 or items['arrows (20)']['value']!=100:
        raise ValueError('changed ammunition budget')
    names,starting,weight=equipment(style)
    stock=[r['item'].split('|')[0]for r in grant if 'item' in r]
    money=sum(r.get('value',0)for r in grant)
    if guide=='A' and (money!=300 or 'shortbow' not in stock or 'quiver' not in stock
                        or 'arrows (20)' not in stock):
        raise ValueError('check the Guide package')
    if guide=='B' and (money!=5000 or stock):
        raise ValueError('mixed background choices')
    purchased=[] if guide=='A' else ["cartographer's tools",'component pouch',"traveler's clothes",
                                     'bedroll','tent',"woodcarver's tools"]
    before=20*(1+stock.count('arrows (20)'))
    if arrows<before:
        raise ValueError('this package already supplies more arrows')
    purchased+=['arrows (20)','quiver']*((arrows-before)//20)
    price=sum(items[k]['value']for k in purchased)
    final=starting+money-price
    lb=weight+sum(items[k]['weight']for k in stock+purchased)
    quivers=1+stock.count('quiver')+purchased.count('quiver')
    if final<0 or final%100 or lb+final/5000>13*15 or arrows>20*quivers:
        raise ValueError('impossible purchase or carrying capacity')
    return dict(style=style,package='C' if style=='single' else 'B',guide=guide,
                classGP=starting//100,guideGP=money//100,arrowsAtStart=before,purchasedGP=price//100,
                remainingGP=final//100,arrows=arrows,quivers=quivers,equipmentLB=lb,
                poundsWithGold=lb+final/5000,capacityLB=195,
                gear=' / '.join([*names,*stock,*purchased]),usedForRolls=guide=='B')

def switch_level(style,when):
    """One precommitted feat replacement; no scene results, inventory or rest input."""
    if style not in (*STYLES,'hybrid') or when not in (2,3):
        raise ValueError('unreviewed progression')
    fighter_level=5 if when==2 else 11
    return fighter_level+int(style=='hybrid' and fighter_level>5)*3
