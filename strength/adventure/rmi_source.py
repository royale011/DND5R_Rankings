"""Explicit initial EFA6 plan history; actual rest/items remain runtime work.

Only the zero-stock standard base Actor is bound in this first slice. Its old
virtual jug/boots/stones bundle is replaced by an explicit uncreated initial
RMI condition, never silently interpreted as actual prior item instances.
"""
from copy import deepcopy
import json
import re
import os
import subprocess
import sys
from pathlib import Path
from . import party_edition as party, source_access
from .live_pilot import ROOT, encode, sha
from .access_evidence import pathref

EDITION='source-efa-rmi-v1'
PINS={
 'replicate':('class/class-artificer.json','/classFeature/2','244326145cbfd7ce9b136bcab4fb67a6677ddd7f3c8217903edfc4323908cf3b'),
 'tinker':('class/class-artificer.json','/classFeature/6','90313ae2d8996bd3025ccee6c2b4bfd2a47c2903ea7534127270cd772fa3753e'),
 'casting':('class/class-artificer.json','/classFeature/0','167b2f698e07b67c700aebe8ac6287e1dc29ea5663f470ae47de14e91f398aba'),
 'counts':('class/class-artificer.json','/class/1/classTableGroups/0','ee8b504fde6698cadc0d447f6d0d3659f531470179dd9e32528dc1b3bdd46d7d'),
 'itemUse':('book/book-xdmg.json','/bookData/0/data/6/entries/8/entries/5','a0255f53001c7321fb3c9aa2da8cf5c2fae0f698dab51160e72473e11a52f033'),
 'missile':('spells/spells-xphb.json','/spell/220','19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d'),
 'damage':('book/book-xphb.json','/bookData/0/data/1/entries/17/entries/2','818f632b060c1286a726928fe2e6364dfe004582e89204ff98b8a0e4344e2f91'),
 'exhaustion':('conditionsdiseases.json','/condition/7','8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
 'incapacitated':('conditionsdiseases.json','/condition/13','df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
 'unconscious':('conditionsdiseases.json','/condition/29','d5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
 'longRest':('variantrules.json','/variantrule/147','8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
 'shield':('items-base.json','/baseitem/175','06f3c5a68434728fca40671cdace8b18504d40df97c94b6d466eb7f17e9cf0df'),
 'shieldTiming':('book/book-xphb.json','/bookData/0/data/6/entries/4/entries/4/rows/15/0','e9af12003d6b2ae69bd3d16840b9b5576f77259bea64f6d9cc3f0d56ae09b538'),
}
ITEMS={
 'Wand of Magic Missiles|XDMG':(2500,'b268e2a2446dc7e68e83016ae5ca9e3f018dd284cd3e49d306f8292d69a1568d'),
 'Alchemy Jug|XDMG':(61,'110c66e17168275a208d567a246ecba15c8c2bfc4ce6d076eb4bb0bf4d937210'),
 'Cap of Water Breathing|XDMG':(387,'ed49626f0a036a48d8fcf784e5885d93e2f0d56742ebac68637d402e98f837df'),
 'Goggles of Night|XDMG':(913,'0410deeaeeff3156da0801638fab23f17a88e087a55e83216dca2ae12dc7b0b7'),
 'Wand of Secrets|XDMG':(2511,'c7ab019652e5e3c1cf8e6b67164a40ea22ff35cca09d7091ac4ae28d3b34ac1e'),
}
LEGACY={
 'docs/work-notes/base-class-trial/cards.py':'421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f',
 'docs/work-notes/base-class-trial/gear.py':'b7d43076100e2f829435949655b13cb718c4014074bb6c29a51d02b330660359',
 'docs/work-notes/base-class-trial/mechanics.py':'d2e2b3ff01831e6a86fb68ce7c628d8ab2424c97ed80b0592303a9d271a0652a',
 'docs/work-notes/base-class-trial/panels.py':'38494cefb39c7d2f9bab2f17b8bf694e002857450d84dfaea6435385ea7df56b',
 'docs/work-notes/tier-adventure-days/trial/inputs.py':'847e757d7009406dfa57ad611525b117741d40c4b8d44083fb5ee1e80a9ff001',
 'docs/work-notes/tier-adventure-days/trial/actions.mjs':'52f17aaf0a63ae56536de9cbb4ab9d56796688e29ff48ce7152364d5291469ec',
 'docs/work-notes/tier-adventure-days/field-trial/jobs.mjs':'65077a15ec5e60a77ac1d49b77d22e42341480cfab739865b665fc0d0e4a5d58',
}
need=party.require

def read(path,pointer,expected,name=None):
    path='5etools-src/data/'+path;row=json.loads((ROOT/path).read_bytes())
    for key in pointer.split('/')[1:]:row=row[int(key)] if isinstance(row,list) else row[key]
    need(sha(encode(row))==expected,'changed RMI source: '+pointer)
    fallback='EFA' if 'class-artificer' in path else 'XPHB' if 'book-xphb' in path else 'XDMG'
    return dict(row=row,ref=party.source_ref(path,pointer,dict(source=row.get('source',fallback),name=row.get('name',name or 'RMI counts'))))

def rules():
    out={k:read(*p,name=k) for k,p in PINS.items()}
    out['items']={uid:read('items.json',f'/item/{i}',h) for uid,(i,h) in ITEMS.items()}
    return out

def derive(pick,sel,choice):
    need(pick=='Artificer:6:0:0:0:0' and sel['identity']=='Artificer' and not sel['paid'] and sel['variant']=='same',
         'RMI initial branch currently binds the exact standard zero-stock EFA6 base source')
    need(type(choice) is dict and choice.keys()=={'levels','initialItems'} and choice['initialItems']==[],
         'explicit new initial condition with no prior RMI instances required; unknown history is not empty')
    code=('import json; from strength.function.core import packed; '
          'from strength.adventure import inputs,source_access,party_edition; '
          'p=inputs.produce("Artificer",6); a=source_access.build("Artificer",6); '
          'print(packed(party_edition.join("Artificer:6:0:0:0:0",p,a)))')
    original=json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT,
        env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1','PYTHONHASHSEED':'0','PYTHONIOENCODING':'utf-8'}))
    need(source_access.stamp(sel)==source_access.stamp(original),'not the original joined source Actor selection')
    p,a=deepcopy((sel['profile'],sel['access']));r=rules();base=party.read_ref(a['classRef'])
    need((base['name'],base['source'])==('Artificer','EFA') and a['cardWitness'] and
         not(p.get('short') or p.get('named') or p.get('publication')),'unbound source Artificer')
    for path,h in LEGACY.items():need(sha((ROOT/path).read_bytes())==h,'review changed gear-derived benefit: '+path)
    need(set(p['gear'])=={'jug','soft','stones'},'unreviewed original RMI/external gear occupations')
    need(r['counts']['row']['rows'][5][:2]==[5,3],'changed EFA6 RMI limits')
    options={}
    for table in r['replicate']['row']['entries'][1]['entries']:
        if table.get('type')!='table':continue
        level=int(re.search(r'Level (\d+)',table['caption'])[1])
        for cell,_ in table['rows']:
            match=re.match(r'\{@item ([^|}]+)\|([^|}]+)',cell)
            if match:options[match[1]+'|'+match[2]]=level
    need(type(choice['levels']) is list and len(choice['levels'])==6,'full Artificer1–6 history required')
    def eligible(uid,level):
        need(type(uid) is str,'exact source-qualified plan UID required')
        need(uid in options,'unbound item printing or wildcard-plan source; no runtime permission inferred')
        need(options[uid]<=level,'plan unavailable at that Artificer level')
    known=[];journal=[]
    for level,row in enumerate(choice['levels'],1):
        need(type(row) is dict and row.keys()=={'level','learn','replace'} and type(row['level']) is int and row['level']==level,
             'strict chronological class levels required')
        cap=r['counts']['row']['rows'][level-1][0];cap=0 if cap=='—' else cap
        need(type(row['learn']) is list and len(row['learn'])==cap-len(known) and type(row['replace']) is list and
             len(row['replace'])<=(1 if level>2 else 0),'wrong plan gain/replacement window')
        before=known[:]
        for change in row['replace']:
            need(type(change) is list and len(change)==2 and all(type(x) is str for x in change),'replace is an exact old/new UID pair')
            old,new=change
            need(old in known and new!=old,'replacement must leave a previously known plan')
            eligible(new,level)
            known[known.index(old)]=new
        for uid in row['learn']:
            eligible(uid,level)
            known.append(uid)
        need(len(set(known))==len(known)==cap,'duplicate or missing known plans')
        journal.append(dict(level=level,before=before,learned=row['learn'],replaced=row['replace'],after=known[:]))
    # No retained static numeric bonus is attached to these three items. The
    # pinned readers use the actual gear tag for footsteps, water and Sending;
    # new Actors are constructed after removal, so no old instance cache lives.
    p['gear']=[]
    need(all(p[k]==v for k,v in sel['profile'].items() if k!='gear'),'unintended profile change')
    parent={k:sel[k] for k in ('sourceId','inputSha256','pointer','projectionSha256','accessPointer','producerSha256','familyWeight')}
    parent.update(pick=pick,profileSha256=source_access.stamp(sel['profile']),accessSha256=source_access.stamp(sel['access']),cardWitness=a['cardWitness'])
    child=dict(edition=EDITION,phase='initial-build-before-briefing',parent=parent,producer=pathref(__file__,'derive'),profile=p,
        history=journal,knownPlans=known,initialItems=[],legacyGearRemoved=['jug','soft','stones'],legacyReaders=LEGACY,
        model={'sameInstantOldest':'declared batch creation order; explicit project tie-break',
               'deathDelay':'one d4 per active item; explicit selected interpretation',
               'missileDice':'independent 1d4+1 per dart is this case interpretation, not an application of the save-only multi-target damage rule',
               'missileEvents':'no concentration/temp/extra defenses and each rolled target total strictly below its current HP: aggregate through original Actor.hit; crossing zero stops after real payment/dice with unadjudicated damage-event gap',
               'crossRestDuplicatePlan':'unbound rather than a claimed universal rules prohibition'},
        scope='Explicit different initial RMI history, not a repair/rewrite of an existing Actor or empty-by-default inventory',rankEligible=False)
    h=source_access.stamp(child);a.update(profile_sha256=source_access.stamp(p),input_sha256=h,cardWitness=None)
    return dict(sel,profile=p,access=a,sourcePacket=child,sourceId=EDITION+':'+h+'#/profile',pointer='/profile',inputSha256=h,
        accessPointer='',projectionSha256=source_access.stamp(a),producerSha256=child['producer']['sha256'],
        rmi=dict(edition=EDITION,history=journal,knownPlans=known,initialItems=[],capacity=3,model=child['model'],rules=r)),[
            v['ref'] for k,v in r.items() if k!='items']+[v['ref'] for v in r['items'].values()]
