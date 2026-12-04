"""Compile narrow rules clauses while keeping prerequisites, action paths and selections attached."""
import hashlib
import re
from library import plain
from mechanisms import ATTRIBUTES, CONDITIONS, SKILLS, TYPES, action, form, reach, usage

NUMBER_WORD = {"a":1,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6}
DICE = r"(?:\d+d\d+(?:\s*(?:\+|plus)\s*(?:\d+|your [\w ]{2,32}? modifier))?|your proficiency bonus|your (?:strength|dexterity|constitution|intelligence|wisdom|charisma|spellcasting ability) modifier)"
GUARD = re.compile(r'(?i)(?:\b(?:if|while|unless|against|when(?:ever)?|for [\da-z -]{0,12}(?:minutes?|rounds?|hours?)|until|during|for the duration|provided|in this form|once (?:on |per |within )|as long as|that rely|to (?:track|recall|find|locate|hide|discern|sense)|from the (?:target|chosen)|made (?:by|to|against)|that uses|(?:in|within) (?:dim light|darkness|a forest|the aura|the city))\b)')
CORE_RULED_NAMES = {"Spellcasting","Pact Magic","Ability Score Improvement","Epic Boon","Extra Attack","Fighting Style","Weapon Mastery"}
SPELL = re.compile(r'\{@spell\s+([^}|]+)(?:\|[^}]*)?}', re.I)
DAMAGE_DICE = re.compile(r'\b(\d+)d(\d+)\b',re.I)


def split_phrases(feature):
    """Yield each leaf with explicit choice path and its local introduction."""
    def descend(node, parents=(), intro=""):
        if isinstance(node,str):
            yield node, parents, intro
        elif isinstance(node,list):
            lead=intro
            for child in node:
                if isinstance(child,str):
                    yield child,parents,lead
                    if re.search(r'\b(?:choose|one of|following|lasts(?: for)?|while|for the duration)\b',child,re.I):
                        lead=plain(child)
                else:
                    yield from descend(child,parents,lead)
        elif isinstance(node,dict):
            if node.get('type') in ('table','refSubclassFeature','refClassFeature','refOptionalfeature','insetReadaloud'):
                return
            path=parents
            if node.get('name'):
                path=(*parents,plain(node['name']))
            for key in ('entries','entry','items'):
                if key in node:
                    yield from descend(node[key],path,intro)
    return descend(feature.get('entries',()))


def option_sensitive(text):
    return bool(re.search(r'\b(?:choose (?:one|two|three|(?:a|an) \w+) (?:of|from)|choose one of|one of the following|determined by (?:the|your)|the following (?:options|forms)|depending on the type|chosen (?:benefit|option))\b',text,re.I))


def is_skill_relevant(s):
    return any(re.search(r'\b'+n+r'\b',s) for n in SKILLS)


def param_amount(s):
    s=s.lower().replace(' plus ','+').replace(' ','')
    for name,short in ATTRIBUTES.items():
        s=s.replace('your'+name+'modifier',short)
    return s.replace('yourproficiencybonus','pb').replace('yourspellcastingabilitymodifier','prime')


def mapped_effect(operation):
    if operation['kind'] in ('armor','weaponTraining','armorTraining'):
        return None
    def trans(key,value):
        if isinstance(value,dict):
            return {k:trans(k,v) for k,v in value.items()}
        if isinstance(value,list):
            return [trans(key,v) for v in value]
        if not isinstance(value,str):
            return value
        if key in ('name','save','stat','stats','skills','type','types','conditions','choice','choose','against','immune','target','damageType'):
            return value
        if key in ('amount','pool','resource','mod','value','uses','DC','caster','attackAbility','attribute','saveDC'):
            value=re.sub(r'(?i)wisdom(?=Modifier|Mod|$)','Intelligence',value)
            value=re.sub(r'(?i)wis(?=$|\+|-|Rounds|Miles|Mod)','int',value)
        if key in ('on','condition','action','duration','spell','applies','caster','resource'):
            value=value.replace('ClericSpell','WizardSpell').replace('clericSpell','wizardSpell').replace('ChannelDivinity','ChannelArcana')
        return value
    out={k:trans(k,v) for k,v in operation.items()}
    if operation['kind']=='castList' and operation.get('alwaysPrepared') and operation.get('on')=='domainSpellTable':
        return None
    return out


def proof(t, raw, context, path, feature):
    direct = [w for w in SKILLS if re.search(r'\b'+w+r'\b',t)]
    stats = [v for k,v in ATTRIBUTES.items() if re.search(r'\b'+k+r'\b',t)]
    states = [k for k in CONDITIONS if re.search(r'\b'+k+r'\b',t)]
    damage = [k for k in TYPES if re.search(r'\b'+k+r'\b',t)]
    effects=[]
    def add(kind,**args):
        effects.append(dict(kind=kind,**args))
    if direct and re.search(r'\b(?:you|the sidekick|it) (?:also )?(?:gain(?:s)? proficiency|(?:are|become|becomes|is) proficient) (?:in|with)\b',t):
        count = 1 if re.search(r'\bone|either\b|of your choice| or ',t) else len(direct)
        n=re.search(r'\b(one|two|three|four|five) (?:skills?|of)\b',t)
        if n: count=min(len(direct),NUMBER_WORD[n[1]])
        add('trained',skills=[SKILLS[w] for w in direct],count=count)
    if direct and re.search(r'\b(?:your proficiency bonus is doubled|double your proficiency bonus|(?:you|the sidekick) (?:also )?(?:have|gain) expertise)\b',t):
        add('expert',skills=[SKILLS[w] for w in direct],count=1 if ' or ' in t or 'of your choice' in t else len(direct))
    if direct and re.search(r'\b(?:you|the sidekick) (?:also )?(?:have|has|gain|gains) advantage on|\byou (?:can )?make\b.{0,90}\bwith advantage\b',t) and 'check' in t:
        add('skillAdv',skills=[SKILLS[w] for w in direct])
    if (states or stats or 'against spells' in t) and re.search(r'\b(?:you|the sidekick) (?:also )?(?:have|has|gain|gains) advantage on\b',t) and 'saving throw' in t:
        add('saveAdv',stats=stats,conditions=states,spell='against spells' in t)
    if re.search(r'\byou (?:also |now )?(?:gain|have) (?:resistance|immunity) to|\byou are (?:also )?(?:resistant|immune) to',t):
        if not re.search(r'\byou or|creature of your choice|choose one|or one of\b',t):
            if damage:
                add('resist',types=damage,immune=bool(re.search(r'\bimmun',t)))
            if states and re.search(r'\bimmun',t):
                add('immune',conditions=states)
    m=re.search(r'\byour (?:walking )?speed (?:increases by|is increased by) (\d+) feet\b',t)
    if m:
        add('speed',value=int(m[1]))
    m=re.search(r'\byou (?:also )?(?:gain|have) (?:a|an) (swimm?ing|swim|climbing|climb|flying|fly|burrowing|burrow) speed(?: of (\d+) feet| equal to (?:your|its) ([\w ]*speed))?',t)
    if m:
        terrain='flight' if m[1].startswith('fl') else 'climb' if m[1].startswith('cl') else 'swim' if m[1].startswith('sw') else 'burrow'
        if m[2] or m[3]:
            add('terrain',terrain=terrain,range=int(m[2]) if m[2] else 'walkingSpeed')
    m=re.search(r'\b(?:you can|you may|you) (?:then |also |magically )?teleport (?:yourself )?(?:up to )?(\d+) feet\b',t)
    if m:
        add('move',range=int(m[1]),ally=bool(re.search(r'\bbring|another willing|take one willing\b',t)))
    if 'hit point maximum increases' in t and re.search(r'\b(?:when(?:ever)? you gain (?:a|another) level|equal to your level)\b',t):
        add('hpLevel',value=1)
    if re.search(r'\byou (?:also )?(?:can )?(?:speak|learn) (?:to speak, read, and write )?(?:one|two|three|all) (?:additional )?languages?',t):
        count = 99 if 'all languages' in t else 2 if 'two' in t else 3 if 'three' in t else 1
        add('language',count=count)
    if re.search(r'\byou can (?:treat|consider) a (?:roll of |d20 roll of )?(?:a )?9 or lower.{0,15} (?:a )?10\b',t):
        if 'saving throw' in t and len(stats)==1:
            add('saveFloor',stat=stats[0],amount=10)
        elif 'check' in t:
            add('skillFloor',amount=10,skills=[SKILLS[w] for w in direct],condition='proficient' if 'proficien' in t else 'source')
    if re.search(r'\b(?:you|the sidekick) (?:also )?(?:have|gain|has) advantage on initiative rolls\b',t):
        add('initiative',advantage=True)
    m=re.search(r'\b(?:use|take) (?:the )?(dash|disengage|dodge|help|hide|search|study|utilize) action as a bonus action\b',t)
    if m: add('actionChoice',action='bonus',choices=[m[1]])
    if re.search(r'\byou can breathe (?:both air and water|underwater|air and water)\b',t):
        add('terrain',terrain='waterBreathing')
    m=re.search(r'\b(?:deals?|takes?|deal) (?:an? )?(?:extra|additional) ('+DICE+r') (?:([a-z]+) )?damage\b',t)
    if m:
        if 'hit' in t and re.search(r'weapon|unarmed|attack roll|strike',t):
            add('rider',amount=param_amount(m[1]),damageType=m[2] if m[2] in TYPES else 'sameAsAttack',on='attackHit')
        elif re.search(r'with (?:a|the|your) spell|spell.{0,18}deals? damage',t):
            add('rider',amount=param_amount(m[1]),damageType=m[2] if m[2] in TYPES else 'sameAsSpell',on='spellDamagesTarget')
    m=re.search(r'\b(?:you|the target|that creature|the creature|each target|each creature|your ally|it) (?:can )?(?:regains?|restores?) (?:a number of hit points equal to )?('+DICE+r')(?: hit points)?\b',t)
    if m and ('hit points' in t or 'hit point' in t) and 'temporary hit point' not in t:
        add('heal',amount=param_amount(m[1]),target='self' if m[0].startswith('you ') else 'sourceTarget')
    m=re.search(r'\b(?:gains?|receives?) (?:a number of (?:temporary hit points|hit points) equal to ('+DICE+r')|('+DICE+r') temporary hit points)\b',t)
    if m and 'temporary hit points' in t: add('temp',amount=param_amount(m[1] or m[2]),target='sourceTarget')
    m=re.search(r'\b(?:considered a critical hit|score(?:s)? a critical hit) on a roll of (1[5-9]) (?:or|to|through|–|-|,)\s*(?:20|19)',t)
    if m: add('critical',minimum=int(m[1]),on='attackRoll')
    # Rerolls use separate copies for the original roll and the reroll. A floor,
    # substitution or a new save is not collapsed into general advantage.
    if re.search(r'\byou can reroll (?:a|the|an|one) (?:failed )?saving throw\b',t):
        add('reroll',on='failedSave' if 'fail' in t else 'save',useSecond=('new roll' in t or 'second roll' in t))
    if re.search(r'\b(?:you can|you may) (?:also )?cast (?:the |a |an )?',t) and 'without expending a spell slot' in (t+' '+context):
        spells=SPELL.findall(raw)
        if spells:
            add('cast',choices=[q.strip().title() for q in spells],slot=False)
    return effects


def verified_clauses(s,level,f):
    n=f['name']
    # The level index lists both the subclass heading (normally prose or nested
    # reference pointers) and the actual options. Never execute the prose header.
    if n in CORE_RULED_NAMES or not f.get('entries'):
        return []
    if n.replace(' (UA)','')==s.name.replace(' (UA)','') and not s.base:
        return []
    results=[];seen=set()
    full=plain(f['entries']).lower()
    for block,path,context in split_phrases(f):
        raw=plain(block)
        if not raw or len(raw)>10000:continue
        for sentence in re.split(r'(?<=[.!?])\s+',raw):
            t=sentence.lower();ops=proof(t,block,context.lower(),path,n)
            if not ops:continue
            evidence=hashlib.sha256(sentence.encode()).hexdigest()[:12]
            local_source=' '.join(z for z in [context,raw] if z).lower()
            for e in ops:
                e.update(level=level,name=n,clause=evidence,originText=True)
                e.setdefault('action',action(local_source))
                e.setdefault('resource',usage(local_source) or usage(full))
                if 'condition' not in e:
                    e['condition']=form(t) or ('source' if GUARD.search(t) or GUARD.search(context) or e['action']!='passive' or e['resource'] else '')
                if e['condition']=='source':
                    # An unrecognised source condition may never be assumed true.
                    e['gateId']=evidence
                if path and option_sensitive(full):
                    e['choiceGroup']=n;e['choice']=path[0]
                if 'once per turn' in t or 'once on each' in t:
                    e.setdefault('once','turn' if 'once per' in t else 'ownTurn')
                if 'within' in t and re.search(r'within (\d+) feet',t):
                    e.setdefault('range',reach(t))
                rep=repr(e)
                if rep not in seen:
                    seen.add(rep);results.append(e)
    return results

