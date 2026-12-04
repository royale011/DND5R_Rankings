"""Parse source actions by verb, amount, target, save and price as one transaction."""
import re
from library import plain
from mechanisms import SKILLS,ATTRIBUTES,TYPES,CONDITIONS
from source_actions_parse import DICE, param_amount, split_phrases

NEUTRAL={"bonusAction":"bonus","reaction":"reaction","action":"main","magicAction":"main","passive":"passive"}
ACT=re.compile(r'\bas (?:a |an |your )(bonus action|reaction|(?:magic )?action)\b|\byou can (?:take|use|expend) (?:a|an|your) (bonus action|reaction|(?:magic )?action)\b',re.I)
SAVE_N=re.compile(r'\b(strength|dexterity|constitution|intelligence|wisdom|charisma) (?:saving throw|save)\b',re.I)
DMG=re.compile(r'\b(?:(?P<amount>\d+d\d+(?:\s*(?:\+|plus)\s*(?:\d+|your (?:[a-z]+ |spellcasting ability )?modifier))?|\d+)(?: \([^)]*\))? (?P<type>acid|cold|fire|force|lightning|necrotic|poison|psychic|radiant|thunder|bludgeoning|piercing|slashing)) damage\b',re.I)
ON_HIT=re.compile(r'\b(?:when(?:ever)?|each time) you hit (?:a|the|an) (?:creature|target|enemy) (?:with|using) (?:a |an |your |one of your )?(?:melee |ranged )?(?:weapon attack|attack with a weapon|weapon|unarmed strike)\b',re.I)
LIMIT=re.compile(r'(?:number of times (?:equal )?to|as many times as) your (strength|dexterity|constitution|intelligence|wisdom|charisma|proficiency bonus|spellcasting ability)(?: modifier)?|(?:once|twice) (?:per|between) (?:short|long) rests?',re.I)
HARD_GUARDS=re.compile(r'if |unless |while |while in this form|a creature of (?:your choice that|the type)|without (?:a |an )?active|must be |once you.{0,25}(?:enter|transform|finish measuring)|wielding |wearing |when you (?:expend|use your|activate|take the|reduce|score a)|your (?:curse|marked|branded|summoned|companion|effigy)|creature of the chosen|against an? (?:undead|aberration|fiend)|only while|magic item|no (?:more|fewer) than|\bon a critical hit\b',re.I)
SKIP=re.compile(r'(?:roll (?:on|twice on) the .{0,24}table|following choices|following options|d100|for example)',re.I)
NUMWORD={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'eight':8,'ten':10}

def tax(text):
    l=text.lower()
    if re.search(r'(?:expend|use|spend) (?:a |one |a use of |one use of |your |one of your uses of )(?:your )?channel divinity',l):return "channel"
    if re.search(r'(?:expend|spend) (?:a |one |a use of |one use of |your )(?:your )?wild shape',l):return "wild"
    if re.search(r'(?:expend|spend) (?:a |one |a use of |one use of |your )(?:your )?bardic inspiration',l):return "inspire"
    m=re.search(r'(?:spend|expend) (\d+|one|two|three) (?:of your )?(sorcery points?|focus points?|ki points?|moxie points?|psi points?|risk dice|risk die|blood points?)',l)
    if m:
        k=m[2].split()[0];val=int(m[1]) if m[1].isdigit() else NUMWORD[m[1]]
        return f'{k}={val}'
    if re.search(r'(?:expend|expending|spend) (?:a |one |your )?(?:level [\d+]+ )?spell slot',l):return 'slot'
    lim=LIMIT.search(l)
    if lim and lim[1]:return ATTRIBUTES.get(lim[1], 'pb' if 'proficiency' in lim[1] else 'prime')
    if re.search(r"(?:can.t|cannot) (?:do so|do this|use (?:it|this (?:feature|ability|power))(?: again)?) (?:again )?until you (?:finish|complete) a (?:short or long|short rest or long) rest",l):return 'short'
    if re.search(r"(?:can.t|cannot) (?:do so|do this|use (?:it|this (?:feature|ability|power))(?: again)?) (?:again )?until you (?:finish|complete) a long rest",l):return 'long'
    if re.search(r'\b(?:spend|expend|burn)(?:ing)? (?:an? |one |two |your |\d+ )',l):return 'sourceCost'
    return ''

def parsed_limits(txt):
    m=re.search(r'\b(?:up to |choose )?(one|two|three|four|five|six|eight|ten|\d+) (?:willing |other |allied |hostile |friendly )?(?:creatures|targets|allies)\b',txt)
    if m:return NUMWORD.get(m[1],int(m[1]) if m[1].isdigit() else 1)
    if re.search(r'\beach (?:enemy|creature|hostile creature|creature of your choice|ally)\b|\ball (?:creatures|enemies|allies)\b',txt):return 'sourceArea'
    return 1

def geometry(txt):
    r={}
    gs=re.search(r'\b(\d+)[ -]foot(?:[ -]long)?(?:[ -]radius)? (cone|sphere|emanation|cube|line|radius)',txt)
    if gs:r.update(shape=gs[2],span=int(gs[1]))
    a=re.search(r'\bwithin (\d+) feet(?: of (?:you|yourself))?',txt)
    if a:r['range']=int(a[1])
    return r

def costs(raw,context,full):
    price=tax(raw) or tax(context)
    # Cost often appears after the effect, on the last line. Read local
    # paragraphs before borrowing a shared feature's normal recovery rule.
    if not price and not re.search(r'\bchoose one|one of the following|choose two|following options\b',full):price=tax(full)
    return price

def actions(s,lv,f):
    full=plain(f.get('entries',[])).lower();n=f['name']
    if not full or n.replace(' (UA)','').casefold()==s.name.replace(' (UA)','').casefold():return ()
    out=[];seen=set()
    for raw,path,context in split_phrases(f):
        txt=plain(raw).lower()
        if not txt or len(txt)>7000 or SKIP.search(txt):continue
        link=context.lower();combined=txt if not link else link+' '+txt
        cast=ACT.search(txt) or ACT.search(link)
        act=None
        if cast:
            word=(cast[1] or cast[2]).lower();act='reaction' if word=='reaction' else 'bonus' if word=='bonus action' else 'main'
        geom=geometry(txt);price=costs(txt,link,full)
        save=SAVE_N.search(txt) or SAVE_N.search(link)
        sav=ATTRIBUTES[save[1]] if save else None
        recipient=parsed_limits(txt)
        source_gate=('source' if HARD_GUARDS.search(combined) else '')
        import hashlib
        ident=hashlib.sha256(plain(raw).encode()).hexdigest()[:12]
        def emit(op,**kwargs):
            e={'level':lv,'name':n,'kind':op,'clause':ident,'originText':True,'sourceFrame':True,'action':act or 'passive','resource':price,'condition':source_gate,**geom,**kwargs}
            if e.get('condition')=='source':e['gateId']=ident
            if path and re.search(r'choose (?:one|two)|one of the following|choice from|depending on|depending upon',full):
                e['choiceGroup']=n;e['choice']=path[0]
            if e.get('condition')=='' and ('activate' in txt or 'while' in full and len(full)<1600 and 'while' not in txt):
                e['condition']='source';e['gateId']=ident
            key=str(e)
            if key not in seen:seen.add(key);out.append(e)
        # New active damaging actions need a real save/attack roll or an
        # unambiguous automatic event, and a printed damage formula.
        m=DMG.search(txt)
        if m and 'extra ' not in m[0] and (act or sav):
            if (sav and re.search(r'\b(?:failed save|save or take|throw or take|on a fail|saving throw, taking)\b',txt)
                    or act and re.search(r'\b(?:melee|ranged) (?:spell |weapon )?attack\b',txt) and 'on a hit' in txt):
                # A prevention/retaliation/special attack cannot become a free
                # attack action because its source also contains a dice pool.
                trigger='spellAttack' if 'spell attack' in txt else 'attack' if not sav else 'save'
                half=bool(re.search(r'half (?:as much|damage)|or half',txt))
                if not act and not (sav and 'as an action' in full):source_gate='source'
                emit('damage',amount=param_amount(m['amount']),damageType=m['type'],targets=recipient,half=half,save=sav,on=trigger)
        if act and sav:
            states=[q for q in CONDITIONS if re.search(r'(?:or (?:be |become |have the |gain the )?|has the |is |gains? the |have the )'+q+r'\b',txt)]
            if states:
                repeat='endOfTargetTurn' if 'at the end of each' in txt and 'turn' in txt else None
                when='endOfOwnNextTurn' if 'until the end of your next turn' in txt else 'startOfOwnNextTurn' if 'until the start of your next turn' in txt else 'printedDuration'
                emit('control',effect=states[0],save=sav,targets=recipient,repeatSave=repeat,duration=when)
        if ON_HIT.search(txt):
            mm=re.search(r'(?:an? )?(?:additional|extra) ('+DICE+r') (?:('+ '|'.join(TYPES)+r') )?damage\b',txt)
            if mm:
                once='ownTurn' if re.search(r'once (?:on |during )?each of your turns',combined) else 'turn' if 'once per turn' in combined else ''
                emit('rider',amount=param_amount(mm[1]),damageType=mm[2] or 'sameAsAttack',on='weaponHit',once=once)
        m=re.search(r'(?:you can|you may) add your (strength|dexterity|constitution|intelligence|wisdom|charisma) modifier (?:as a bonus )?to (?:any |your |the |all )?(?:ability )?checks?',txt)
        if m:
            skills=[v for k,v in SKILLS.items() if re.search(r'\b'+k+r'\b',txt)]
            if skills:emit('skillDie',amount=ATTRIBUTES[m[1]],skills=skills)
        if re.search(r'\b(?:you gain|you have) (?:a |\+\d+ )?bonus (?:of \+?\d+ )?to (?:your )?(?:armor class|ac)\b',txt):
            m=re.search(r'(?:\+(\d+) bonus|bonus of \+?(\d+))',txt)
            if m:emit('ac',value=int(m[1] or m[2]))
        if re.search(r'\b(?:drops?|reduced) to (?:0|zero) hit points',txt) and re.search(r'(?:reduce[d]?|drop|fall) to 1 hit point instead',txt):
            emit('rescue',hp=1,on='wouldDropToZero',condition='source' if not('not killed outright' in txt and not path) else 'notKilledOutright')
        if re.search(r'\b(?:gain|have|gains|has) (?:a )?(?:darkvision|truesight|blindsight|tremorsense) (?:out to a range|to a range|with a range|to a distance|with a radius|out to a distance|with a distance|to a radius) of (\d+) feet',txt):
            mm=re.search(r'(darkvision|truesight|blindsight|tremorsense).{2,35}?(\d+) feet',txt)
            emit('task',task=mm[1],range=int(mm[2]))
        if 'opportunity attack' in txt and act=='bonus' and re.search(r'do not provoke|don.t provoke|without provoking',txt):
            emit('actionChoice',choices=['printedMovementWithoutOA'],condition=source_gate or 'source')
        if re.search(r'\b(?:immunity|immune) to (?:being )?(?:diseases?|disease[,.])',txt):
            emit('immune',conditions=['disease'])
    return out

