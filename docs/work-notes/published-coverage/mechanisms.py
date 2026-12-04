"""Source-to-action translations. Values here are dice/costs/eligibility, never grade points."""
from functools import cache
from collections import defaultdict,Counter
import re
from library import catalogue,plain,walk,write,ROOT,SUPERSEDED
from casting_book import mapped_level,CHANNEL_NAMES

SKILLS={"athletics":"Athletics","acrobatics":"Acrobatics","sleight of hand":"Sleight","stealth":"Stealth","arcana":"Arcana","history":"History","investigation":"Investigation","nature":"Nature","religion":"Religion","animal handling":"Animal Handling","insight":"Insight","medicine":"Medicine","perception":"Perception","survival":"Survival","deception":"Deception","intimidation":"Intimidation","performance":"Performance","persuasion":"Persuasion"}
ATTRIBUTES={"strength":"str","dexterity":"dex","constitution":"con","intelligence":"int","wisdom":"wis","charisma":"cha"}
TYPES="acid cold fire force lightning necrotic poison psychic radiant thunder bludgeoning piercing slashing".split()
CONDITIONS="blinded charmed deafened frightened grappled incapacitated invisible paralyzed poisoned prone restrained stunned unconscious".split()
def entries(x):
    if isinstance(x,str):yield x
    elif isinstance(x,list):
        for o in x:yield from entries(o)
    elif isinstance(x,dict) and not x.get('type','').startswith('ref'):
        for k in ('entries','entry','items'):yield from entries(x.get(k,[]))
def value(g):
    return 'pb' if 'proficiency' in g else next((k for name,k in ATTRIBUTES.items() if name in g),'prime') if 'modifier' in g else int(g) if g.isdigit() else 1
def die(s):
    m=re.search(r'\b(\d+)d(\d+)\b',s,re.I)
    return (int(m[1]),int(m[2])) if m else (0,0)
def skill_names(s):return [key for name,key in SKILLS.items() if re.search(r'\b'+name+r'\b',s,re.I)]
def usage(t):
    if re.search(r'expend (?:one |a |1 |a use of |one use of |your |one of your uses of )(?:your )?channel divinity',t):return 'channel'
    if re.search(r'expend (?:a |one |one use of |a use of |one of your )(?:your )?wild shape',t):return 'wild'
    if re.search(r'expend (?:a |one |one use of |a use of |one of your )(?:your )?bardic inspiration',t):return 'inspire'
    if 'finish a short or long rest' in t or 'after a short or long rest' in t or 'finish a short rest or a long rest' in t:return 'short'
    if 'proficiency bonus' in t and ('number of times equal to' in t or 'times equal to' in t):return 'pb'
    if 'number of times equal to' in t:
        found=re.search(r'times equal to your (\w+) modifier',t)
        if found:return ATTRIBUTES.get(found[1],'prime')
    if 'finish a long rest' in t or 'after a long rest' in t:return 'long'
    return ''
def form(t):
    if re.search(r'(?:while|when) (?:you are |you.re |your )?(?:raging|rage is active|in a rage)',t):return 'rage'
    if 'while' in t and any(w in t for w in ('while in this form','while transformed','while your transformation','while this form','while you are transformed')):return 'form'
    if re.search(r'(?:in|while in|within) (?:dim light|darkness)',t):return 'dark'
    return ''
def reach(t,default=30):
    m=re.search(r'(?:within|up to|range of) (\d+) feet',t);return int(m[1]) if m else default
def action(t):
    if 'as a reaction' in t or 'as your reaction' in t or 'can use your reaction' in t or 'can take a reaction' in t:return 'reaction'
    if 'bonus action' in t:return 'bonus'
    return 'main' if re.search(r'as an action|as a magic action|take a magic action|use your action',t) else 'passive'
def basic(source,lv,f):
    """Recognise a mechanical instruction in its own sentence. Never score words in lore."""
    out=[];name=f['name'];full=plain(f.get('entries',[])).lower();resource=usage(full)
    def add(kind,**kw):out.append(dict(level=lv,name=name,kind=kind,**kw))
    for block in entries(f.get('entries',[])):
        text=plain(block).lower()
        if not text or len(text)>12000:continue
        sentences=re.split(r'(?<=[.!?])\s+',text)
        for t in sentences:
            cond=form(t);skills=skill_names(t)
            # Masks with an explicit target or a conditional conversation don't become universal expertise.
            if skills and re.search(r'(?:you|sidekick) (?:also )?(?:gain|gains|have|become|are) proficiency in',t):
                count=1 if re.search(r'\b(one|either)\b|of your choice| or ',t) else len(skills)
                if 'two' in t:count=min(2,len(skills))
                add('trained',skills=skills,count=count,condition=cond)
            if skills and ('double your proficiency bonus' in t or 'proficiency bonus is doubled' in t or 'have expertise in' in t or 'gain expertise in' in t):
                add('expert',skills=skills,count=1 if 'choice' in t or ' or ' in t else len(skills),condition=cond)
            if skills and ('advantage on' in t or 'with advantage' in t) and re.search(r'(?:ability )?checks?',t) and ('you' in t or 'sidekick' in t):
                # Restricted investigations are a separate route on the corresponding subject matter.
                narrow=any(v in t for v in ('to recall','involving','about ', 'to track','to locate','to hide','when interacting','made to','relating','made in','against '))
                add('skillAdv',skills=skills,condition=cond or ('subject' if narrow else ''))
            if re.search(r'\byou (?:also |now )?(?:gain|have) (?:resistance|immunity) to|\byou are (?:also )?(?:resistant|immune) to',t):
                if 'you or' in t or 'creature of your choice' in t:continue
                vals=[w for w in TYPES if w in t];states=[w for w in CONDITIONS if w in t]
                limited=cond or ('active' if action(text)!='passive' or 'duration' in t or 'until' in t else '')
                if vals:add('resist',types=vals,immune=('immun' in t),condition=limited)
                if states and ('immun' in t or 'immune' in t):add('immune',conditions=states,condition=limited)
            if 'advantage on saving throws' in t or 'advantage on all saving throws' in t:
                states=[w for w in CONDITIONS if w in t];stats=[a for n,a in ATTRIBUTES.items() if n in t]
                if states or stats or 'against spells' in t:add('saveAdv',conditions=states,stats=stats,spell='against spells' in t,condition=cond)
            m=re.search(r'(?:your (?:walking )?speed increases by|your speed is increased by|add) (\d+) feet(?: to your (?:walking )?speed)?',t)
            if m and (not re.search(r'for [a\d]|until |when |while |equal to|as a ',t) or cond):add('speed',value=int(m[1]),condition=cond)
            if re.search(r'you (?:also )?(?:gain|have) a (?:swim|swimming|climb|climbing|fly|flying) speed',t):
                terrain=next(x for x,v in (('swim','swim'),('climb','climb'),('flight','fl')) if v in t)
                add('terrain',terrain=terrain,range=reach(t,30),condition=cond or ('active' if 'for ' in t or 'until' in t or 'duration' in t else ''))
            if 'teleport' in t and re.search(r'you (?:can |may |magically )?(?:also |magically )?teleport',t) and re.search(r'(\d+) feet',t):
                if any(x in t for x in ('when you hit','when you take damage','hits you','when a creature','after you hit','when you cast')):continue
                add('move',range=reach(t),action=action(text),resource=resource,condition=cond,ally=bool(re.search(r'also teleport|bring (?:along|one)|take one willing',t)))
            if 'hit point maximum increases' in t and ('level' in t and ('increases by 1' in t or 'equal to your' in t)):
                if 'when you gain' in t or 'level in this class' in t:add('hpLevel',value=1)
            # Many schools grant actual known languages; a free-choice language is
            # recorded as one selection, never as universal comprehension.
            if re.search(r'you (?:also )?(?:can )?(?:speak|learn) (?:to speak, read, and write )?(?:one|two|three|all) (?:additional )?languages?',t):
                add('language',count=99 if 'all languages' in t else 2 if 'two' in t else 3 if 'three' in t else 1)
    distinct={str(sorted((k,str(v)) for k,v in e.items())):e for e in out}
    return list(distinct.values())
# Directed recipes keyed to source feature names. A rule may add multiple
# actions sharing one inventory. The simulation chooses before revealing rolls.
CUSTOM=defaultdict(list)
def register(who,feature,kind,**params):
    CUSTOM[who].append((feature,kind,params))
def extra(subject,mode):
    from source_actions import install
    install()
    owners=[subject.cls] if subject.base else [subject.key,subject.name]
    rows=[]
    fdict={}
    for lv,f in subject.features:
        fdict.setdefault(f['name'],(lv,f))
    for who in owners:
        for feature,kind,p in CUSTOM.get(who,[]):
            if feature not in fdict:continue
            lv,f=fdict[feature]
            if p.get('mode') and p['mode'] not in mode:continue
            data=dict(p);data.pop('mode',None)
            rows.append(dict(level=data.pop('at',lv),name=feature,kind=kind,**data))
    return rows
@cache
def mechanism_rows(key,mode=''):
    s=catalogue()[0][key]
    effective=catalogue()[0][s.mapped] if s.mapped else s
    from source_actions_parse import verified_clauses, mapped_effect
    from source_actions_grammar import actions
    manual=extra(effective,mode);rules=[]
    directed={e['name'] for e in manual}
    seen=set()
    for lv,f in effective.features:
        n=f['name'];num=mapped_level(s,lv,n)
        if s.mapped and ('proficien' in n.lower() or n in ('Divine Strike','Potent Spellcasting','Blessed Strikes')):continue
        identical=(num,n)
        if identical in seen:continue
        seen.add(identical)
        if n in directed:
            continue
        # Nested alternatives are never all passive benefits. Their independent
        # legal costs/choices are retained by the source-bound clause parser.
        simple=verified_clauses(effective,num,f)
        frames=actions(effective,num,f)
        # The frame owns the joint trigger, cost and output. Only replace a
        # clause producing the same named effect, never remove a distinct one.
        supplied={(q['kind'],q.get('amount'),q.get('damageType')) for q in frames}
        rules.extend(q for q in simple if (q['kind'],q.get('amount'),q.get('damageType')) not in supplied)
        rules.extend(frames)
    for e in manual:
        lv=mapped_level(s,e['level'],e['name'])
        rules.append({**e,'level':lv})
    if s.mapped:
        rules=[v for e in rules if (v:=mapped_effect(e)) is not None and v['level']<=20]
        rules.extend((
            dict(name='奥术入信',level=3,kind='spellbook',resource='oneOfTwoNewWizardSpells',condition='domainSpellsBeforeOtherClericSpells',action='levelUp'),
            dict(name='引导奥秘',level=3,kind='resource',pool='channel',uses=1,usesScales={6:2,18:3},refresh='short'),
            dict(name='神圣奥能',level=3,kind='spellRoll',amount=2,applies=['spellAttack','spellSaveDC'],action='bonus',resource='channel',on='nextSpellCast'),
        ))
    if s.source=='UA2021MagesOfStrixhaven' and s.cls in ('Bard','Sorcerer'):
        # Exactly one of the 10+/14+ features enters at the 14th-level choice.
        ten={f['name'] for lv,f in s.features if lv==10};fourteen={f['name'] for lv,f in s.features if lv==14}
        delayed=ten if '14先' in mode else fourteen
        rules=[dict(r,level=(18 if s.cls=='Sorcerer' else 99)) if r['name'] in delayed else r for r in rules]
    if s.cls=="Mystic":
        from source_actions_psionics import selected
        rules.extend(selected(key,mode))
    return tuple(rules)
