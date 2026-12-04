"""Translate direct printed spell hits to executable actions; never turn recurring or contingent damage into a burst."""
import re
from functools import cache
from library import plain,walk,paragraphs
from casting_book import PRIORITY
ATTR={'strength':'str','dexterity':'dex','constitution':'con','intelligence':'int','wisdom':'wis','charisma':'cha'}
TYPES='acid bludgeoning cold fire force lightning necrotic piercing poison psychic radiant slashing thunder'.split()
AREA=('cone','cube','cylinder','emanation','line','radius','sphere')
@cache
def for_spell(name,source):
    if (name,source)==('Summer Winds','CrookedMoon24'):return None
    from books import assets
    from dpr.resource_matrix.model import spell_data
    sp=assets(source,'spell').get(name) or spell_data().get(name,(None,))[0]
    if not sp:return None
    text=plain(sp.get('entries',[]));s=text.lower()
    r=sp.get('range',{});dist=r.get('distance',{});rank=sp['level']
    unit=sp.get('time',[{}])[0].get('unit','action')
    if unit not in ('action','bonus') or any(x in s[:145] for x in ('at the end of','for the duration, whenever','when you are hit')):return None
    melee=bool('melee spell attack' in s)
    rg=5 if melee or dist.get('type')=='touch' else dist.get('amount',0) if dist.get('type')=='feet' else 1000 if dist.get('type') in ('mile','miles','sight') else 0
    isarea=r.get('type') in AREA or bool(re.search(r'creature(?:s)? (?:in|within) (?:the |a |that |this |the spell.s )?(?:area|cylinder|sphere|cone|line|cube|emanation)|(?:each|every) (?:other )?creature (?:of your choice )?(?:within|in) (?:a |the |that |range|\d)',s))
    match=re.search(r'(?:takes?|taking|deal(?:s|ing)?|inflict(?:s)?)\s+(\d+)d(\d+)\s+(?:points? of )?('+('|'.join(TYPES))+r')\s+damage',s)
    if not match:return None
    n,faces=int(match[1]),int(match[2]);ty=match[3]
    prefix=s[:match.start()]
    if any(v in prefix for v in ('on its next turn','willing creature','you take','when an enemy','if the target willingly','at the end of each','when it enters','if the target moves','when the target moves','if a creature touches','if a creature enters','when it starts','at the start of','when a creature starts','each time the target')):return None
    # The 2024 Mind Sliver deals its damage on the initial save. Its one-round
    # duration applies to the penalty on a subsequent save.
    immediate_sliver=(sp.get('name'),sp.get('source'))==('Mind Sliver','XPHB') and 'intelligence saving throw or take' in s
    if sp.get('duration',[{}])[0].get('type')!='instant' and not immediate_sliver and 'when you cast' not in s and 'on a hit' not in s and not s.startswith('you hurl'):return None
    mode='attack' if sp.get('spellAttack') or re.search(r'(?:make|roll) a (?:melee|ranged) spell attack',prefix) else ''
    if not mode and sp.get('savingThrow'):mode=sp['savingThrow'][0];mode=ATTR.get(mode,mode)
    if not mode and re.search(r'(?:automatically hits|unerringly)',s):mode='auto'
    if mode not in (*ATTR.values(),'auto','attack'):return None
    permitted=sp.get('affectsCreatureType') or []
    if not permitted:
        creature=re.search(r'\b(?:one |each |an? |a target that is an? )(humanoid|undead|fiend|elemental|aberration|construct)\b.{0,90}(?:must (?:make|succeed)|makes? an? (?:\w+ )?saving throw)',prefix)
        if creature:permitted=[creature[1]]
    if rg==0 and not isarea:return None
    if isarea and 'choose one' in s[:42]:isarea=False
    higher=' '.join(paragraphs(sp.get('entriesHigherLevel',[])))
    higher=re.sub(r'\{@scale(?:damage|dice) [^|}]+\|[^|}]+\|([^|}]+)(?:\|[^}]*)?\}',lambda m:m[1],higher)
    more=plain(higher).lower()
    add=re.search(r'(?:increase[sd]? by|extra) (\d+)d(\d+)',more)
    up=int(add[1]) if rank and add and int(add[2])==faces else 0
    step=2 if re.search(r'(?:every|each) two (?:spell )?slot levels',more) else 1
    curve={}
    scaling=sp.get('scalingLevelDice') or []
    for row in scaling if isinstance(scaling,list) else [scaling]:
        sr=row.get('scaling',{})
        if sr.get('1','').lower()==f'{n}d{faces}':
            curve={str(g):int(m[1]) for g,v in sr.items() if (m:=re.fullmatch(r'(\d+)d'+str(faces),str(v),re.I))}
            break
    return dict(name=name,source=source,rank=rank,dice=n,faces=faces,up=up,stat=mode,type=ty,half='half as much' in s,cap=3 if isarea else 1,
                reach=rg or dist.get('amount',5),close=melee or r.get('type') in AREA,action=unit,
                conc=any(t.get('concentration') for t in sp.get('duration',[])),scale=bool(curve),levelDice=curve,upEvery=step,allowedTypes=permitted)
