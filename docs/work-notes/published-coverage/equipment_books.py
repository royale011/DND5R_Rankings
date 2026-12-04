"""Same-book equipment must displace an actual item and fit training, rarity and attunement."""
from functools import cache
import re
from books import assets,optional_shelves,VALDA
from library import catalogue,plain,write
RESTRICTED=('requiresAttunement',)
def nbonus(val):
    return int(val) if isinstance(val,(int,float)) or isinstance(val,str) and re.fullmatch(r'\+?\d+',val) else 0
def attune_ok(r,cls):
    val=r.get('reqAttune')
    if not val or val is True:return True
    text=str(val).casefold()
    if 'spellcaster' in text and 'or' not in text:return cls in ('Wizard','Bard','Druid','Cleric','Sorcerer','Warlock','Paladin','Ranger','Artificer','Magus','Psion','Tamer','Apothecary','Spellcaster Sidekick')
    return bool(re.search(r'\b'+re.escape(cls.casefold())+r'\b',text))
@cache
def items_for(shelves,cls):
    from parity_profiles import PUG_WEAPONS
    out=[]
    for book in shelves:
        for kind in ('item','magicvariant'):
            for name,raw in assets(book,kind).items():
                r={**raw,**raw.get('inherits',{})};rarity=r.get('rarity','')
                if rarity not in ('common','uncommon','rare','very rare','legendary') or not attune_ok(r,cls):continue
                text=plain(r.get('entries',[])).casefold()
                holder='self';weapon_route=''
                if book=='Pugilist2024':
                    if name.endswith(('Studded Collar','Spiked Collar')):
                        if cls!='Pugilist':continue
                        holder='hound'
                    if name.endswith('Leather Jerkin') and cls!='Pugilist':continue
                    if name in PUG_WEAPONS:
                        if cls!='Pugilist':continue
                        weapon_route=name
                armor=nbonus(r.get('bonusAc'));save=nbonus(r.get('bonusSavingThrow'));hit=nbonus(r.get('bonusWeaponAttack') or r.get('bonusWeapon'));damage=nbonus(r.get('bonusWeaponDamage') or r.get('bonusWeapon'))
                # Printed enchantment on a specific suit is tied to that suit. Exclude
                # unspecified bases and armor a character cannot wear, rather than add AC twice.
                typ=str(r.get('type','')).split('|')[0]
                if typ in ('LA','MA','HA','S') or kind=='magicvariant':armor=0
                if not weapon_route and any(x in text[:220] for x in ('if you','while in','only when','once per','against ')):continue
                spells=tuple(n for n in ('Web','Cure Wounds','Healing Word','Misty Step','Fly','Dispel Magic','Dimension Door','Sending','Scrying','Teleport')
                             if ('{@spell '+n.casefold()) in str(r.get('entries','')).casefold())
                grant=()
                if spells and r.get('charges') and 'expend 1 charge' in text:
                    grant=tuple(v for v in spells if re.search(r'expend 1 charge.{0,60}'+re.escape(v.casefold())+r'|'+re.escape(v.casefold())+r'\s*\(1 charge\)',text))
                if not any((armor,save,hit,damage,grant)):continue
                option=dict(name=name,book=book,rarity=rarity,armor=armor,save=save,hit=hit,damage=damage,
                            att=bool(r.get('reqAttune')),spell=grant,charges=nbonus(r.get('charges')),type=typ)
                if holder!='self':option['holder']=holder
                if weapon_route:option['weaponRoute']=weapon_route
                out.append(option)
    return out
@cache
def pick(key,lv,stock,variant,related,invest,mode=''):
    from gear import PRIMARY,START,RAR,item,occupied,attunement,package
    from common import tier
    s=catalogue()[0][key]
    if not invest or stock==PRIMARY[0] or not lv>=2:return None
    pool=items_for(tuple(sorted(optional_shelves(s,related))),s.cls)
    owned=package(s.cls,lv,stock,variant)
    if not pool or not owned:return None
    holding=set(owned)
    # A specific replacement can be purchased only in a distribution actually
    # containing an item of that same rarity and purpose. Do not sell the rest.
    from gear import native_items
    given=holding-set(native_items(s.cls,lv,variant))
    ranks={k:item(k)['rarity'] for k in given}
    choices=[]
    for r in pool:
        if r.get('holder')=='hound':
            if s.name!='Dog and Hound' or lv<3 or mode not in ('徒手守位','犬伴进攻'):continue
            if mode=='犬伴进攻' and r['hit'] and stock in (PRIMARY[1],PRIMARY[3]):
                for k,rarity in ranks.items():
                    if rarity==r['rarity'] and k!='potion':choices.append((15+r['hit'],0,r['name'],k,r))
                continue
            if mode=='犬伴进攻':continue
        if r.get('weaponRoute'):
            if mode!='拳套进攻' or stock not in (PRIMARY[1],PRIMARY[3]):continue
            # The player has declared a fighting equipment choice. Give up one
            # actual item of the exact rarity and free that item's attunement.
            pref={'Mugfist Knuckles':1,'Penitent Pummelers':4,"Yggdrasil's Tap":3,'Mage Mashers':6,
                  "Ferguson's Talons":4,"Ramuh's Katar":5,'Bonebreakers':8,'Ratbite':7}
            for k,rarity in ranks.items():
                if rarity==r['rarity'] and occupied(holding-{k})+int(r['att'])<=attunement(s.cls,lv):
                    choices.append((20+pref[r['name']],0,r['name'],k,r))
            continue
        if (r['hit'] or r['damage']) and not (r['armor'] or r['save'] or r['spell']):continue
        for k,rarity in ranks.items():
            if rarity!=r['rarity'] or occupied(holding-{k})+int(r['att'])>attunement(s.cls,lv):continue
            if k in ('cloak','ring') and not(r['armor']>1 or r['save']>1):continue
            if stock==PRIMARY[1] and not(r['armor'] or r['save']):continue
            if stock!=PRIMARY[1] and not r['spell']:continue
            if k=='potion' and not {'Cure Wounds','Healing Word'}&set(r['spell']):continue
            if k not in ('cloak','ring','potion','web','crystal','gloves','bangle'):continue
            choices.append((r['armor']+r['save'],len(r['spell']),r['name'],k,r))
    if not choices:return None
    _,_,_,drop,r=max(choices,key=lambda x:x[:4]);return {**r,'drop':drop}
def feat_for(s,lv,related,invest):
    if lv<4 or not invest or s.mapped:return ''
    shelves=optional_shelves(s,related)
    if not shelves.intersection(VALDA):return ''
    if 'ValdaPlayerPack2' in shelves and s.cls in ('Wizard','Cleric','Druid','Sorcerer','Warlock','Bard','Paladin','Ranger'):return 'Metabolistic Magic'
    if 'ValdaPlayerPack' in shelves and s.cls in ('Fighter','Barbarian','Ranger','Paladin','Monk','Rogue'):return 'Focused Critical'
    return ''
