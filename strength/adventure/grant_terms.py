"""Operative clauses for the concrete anomalies in the shared grant audit.

Only the named feature is changed. These records are not permissions to spend,
cast, borrow the rest of another book or assume a choice was made.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from . import book_exceptions as books
from .access_evidence import PublicSources
from .grant_audit import Audit, TAG
from .live_pilot import HERE, ROOT, sha, encode, write
from .wizard_course import require

EDITION='adventure-grant-terms-v1'
PIN='e82d04647f74b91266428dbbb07446126a0002feee15c0fdb3ff2c5f9ccbd733'
CRIMSON='Sorcerer/Crimson Sorcery/CrookedMoon24'
GRIFFON='Warlock/Astral Griffon Patron/24GriffonsSaddlebag1'
COVEN='Warlock/Coven Patron/ObojimaTalesYatamon'
LEADER='Tamer/Leader/HelianasGuidetoMonsterHunting'
PREDATOR='Warlock/The Predator/HumblewoodTales'
LEYLINE='Wizard/Leyline Magic/HumblewoodTales'
SCION='Rogue/Scion of the Three/FRHoF'
SINNER='Rogue/Sinner/CrookedMoon24'
PSIONICS='Wizard/Psionics (UA)/UAFighterRogueWizard'
CHOICE_KEYS=(SCION,SINNER,PSIONICS)
CONDITIONAL=(books.INVENTION,books.MISSILES,*CHOICE_KEYS)


class Decisions:
    def __init__(self):
        data=(HERE/'grant_sources.json').read_bytes()
        require(sha(data)==PIN,'changed source lock')
        sources=json.loads(data)
        self.subjects=sources['subjects']
        self.files=sources['files']
        self.public=PublicSources()
        self.spells={}
        for path,expected in self.files.items():
            stamp,doc=self.public.reader.read_file(path)
            require(stamp==expected,'unreviewed rule file')
            for i,r in enumerate(doc.get('spell',[])):
                key=(r['name'].casefold(),r['source'].casefold())
                require(key not in self.spells,'ambiguous printed spell')
                self.spells[key]=(path,f'/spell/{i}')

    def at(self,key,loc):
        path,_=self.subjects[key]
        return self.public.at(path,loc)

    def spell(self,name,source):
        entry=self.spells.get((name.casefold(),source.casefold()))
        require(entry,'unbound print: '+name+'|'+source)
        r,ref=self.public.at(*entry)
        return dict(name=r['name'],uid=r['name']+'|'+r['source'],rank=r['level'],spellRef=ref)

    def feature(self,key,i,name):
        f,ref=self.at(key,f'/subclassFeature/{i}')
        owner,_=self.at(key,self.subjects[key][1])
        require(f['name']==name and f['className']==owner['className'] and
                f['subclassShortName']==owner['shortName'] and f['subclassSource']==owner['source'],
                'wrong subclass feature')
        return f,ref

    def grant(self,key,name,source,level,ref,lane,**details):
        return dict(**self.spell(name,source),level=level,identity=key,authority=ref,lane=lane,**details)

    def table(self,key,feature,number,rows):
        f,ref=self.feature(key,number,feature)
        require('always have the listed spells prepared' in f['entries'][0], 'not always prepared')
        table=f['entries'][1]
        result=[]
        for i,(when,body) in enumerate(table['rows']):
            gate=int(re.match(r'\d+',when)[0])
            for tag in TAG.findall(body):
                n,*printed=tag.split('|')
                if n not in rows:
                    continue
                src=printed[0] if printed else 'XPHB'
                require(rows[n]==(gate,src),'unexpected feature gate or printing')
                cell=self.at(key,f'/subclassFeature/{number}/entries/1/rows/{i}/1')[1]
                result.append(self.grant(key,n,src,gate,ref,'always',cell=cell))
        require(len(result)==len(rows) and {r['name'] for r in result}==set(rows),
                'missing named table assignment')
        return result

    def supplemental(self):
        # The feature expressly keys these grants by class level. Preserve
        # the UID of the selected contemporary printing for unqualified tags.
        result=self.table(CRIMSON,'Crimson Spells',164,{
            'Field of Reaping':(9,'CrookedMoon24'),'Mass Cure Wounds':(9,'XPHB')})
        result+=self.table(GRIFFON,'Astral Griffon Spells',63,{
            "Mordenkainen's Private Sanctum":(7,'XPHB'),"Leomund's Secret Chest":(7,'XPHB'),
            'Legend Lore':(9,'XPHB'),'Passwall':(9,'XPHB')})
        result+=self.table(COVEN,'Coven Spells',23,{
            'Shared Vision':(3,'ObojimaTallGrass'),'Pacify Monster':(7,'ObojimaTallGrass')})
        leader,ref=self.feature(LEADER,9,'Leader Spells')
        last=leader['entries'][1]['rows'][-1]
        require(last[0]=='17th' and 'dispel evil and good' in TAG.findall(last[1]) and
                "doesn't count against" in leader['entries'][0], 'mismatched Leader table')
        result.append(self.grant(LEADER,'Dispel Evil and Good','XPHB',17,ref,'learned-outside-limit',
                                 cell=self.at(LEADER,'/subclassFeature/9/entries/1/rows/4/1')[1]))
        pred,ref=self.feature(PREDATOR,7,'Expanded Spell List')
        table,cell=self.at(PREDATOR,'/table/16')
        require('choose' in pred['entries'][0] and table['colLabels'][0]=='Spell Level' and
                'ambush prey|HumblewoodCampaignSetting' in TAG.findall(table['rows'][1][1]),
                'not an expanded option')
        result.append(self.grant(PREDATOR,'Ambush Prey','HumblewoodCampaignSetting',3,ref,'list-only',
                                 spellLevel=2,cell=cell))
        natural,ref=self.feature(LEYLINE,15,'Natural Attunement')
        require('not copied into your spellbook' in natural['entries'][1] and
                'one leyline at a time' in natural['entries'][0],'wrong leyline rule')
        for j,region,i,name in ((3,'Forest',3,'Shape Plants'),(4,'Grassland',0,'Elevated Sight'),
                                (6,'Swamp',0,'Veil of Dusk')):
            t,cell=self.at(LEYLINE,f'/table/8/tables/{j}')
            label,body=t['rows'][i]
            require(t['caption']==region and name.lower()+'|HumblewoodCampaignSetting' in TAG.findall(body),
                    'wrong terrain spell')
            result.append(self.grant(LEYLINE,name,'HumblewoodCampaignSetting',max(3,int(label[0])),
                                     ref,'while-attuned',terrain=region,cell=cell))
        return result

    def choices(self):
        scion,ref=self.feature(SCION,60,'Dread Allegiance')
        rows=scion['entries'][1]['rows']
        offers=[]
        for deity,resistance,cell in rows:
            name,src=TAG.findall(cell)[0].split('|')
            offers.append(dict(**self.spell(name,src),deity=deity.split('|')[0].split(' ',1)[1],
                               resistance=resistance))
        yield dict(identity=SCION,level=3,authority=ref,lane='allegiance-cantrip',ability='int',
                   replacement='finish-long-rest',options=offers)
        sinner,ref=self.feature(SINNER,157,'Get Jinxed')
        trick=sinner['entries'][3]
        require(trick['name']=='Parlor Trick','wrong cantrip feature')
        choices=[self.spell(*uid.split('|')) for uid in TAG.findall(trick['entries'][0])]
        require(len(choices)==5 and all(c['rank']==0 for c in choices),'unexpected choice')
        yield dict(identity=SINNER,level=3,authority=ref,lane='one-cantrip',ability='cha',options=choices)
        for gate,number,name in ((3,15,'Psionic Devotion'),(10,21,'Mental Discipline')):
            feature,ref=self.feature(PSIONICS,number,name)
            entries=feature['entries']
            unit='one-cantrip' if gate==3 else 'optional-book-and-once-per-long-rest'
            choices=[self.spell(n,'XPHB') for n in TAG.findall(entries[1])]
            require(len(choices)==3 and all(c['rank']==(0 if gate==3 else 5) for c in choices),
                    'changed Psionics choices')
            yield dict(identity=PSIONICS,level=gate,authority=ref,lane=unit,ability='int',options=choices)

    def terms(self,key,level,*,attuned=None,chosen=None):
        """Source rules at this level. Conditions are hypotheses, never observed history."""
        require(key in self.subjects and type(level) is int and 1<=level<=20,'unreviewed subject or level')
        require(attuned is None or (key==LEYLINE and level>=3 and
                attuned in ('Arctic','Coast','Desert','Forest','Grassland','Mountain','Swamp')),
                'unreviewed attunement')
        choices=[r for r in self.choices() if r['identity']==key and r['level']<=level]
        selected={} if chosen is None else chosen
        require(type(selected) is dict and all(type(k) is int for k in selected)
                and selected.keys()<={r['level'] for r in choices},'unexpected or premature selection')
        decisions=[]
        for row in choices:
            if row['level'] in selected:
                options=[x for x in row['options'] if x['uid']==selected[row['level']]]
                require(len(options)==1,'unprinted or mismatched selection')
                decisions.append(dict(level=row['level'],selected=options[0],lane=row['lane']))
        grants=[r for r in self.supplemental() if r['identity']==key and r['level']<=level and
                ('terrain' not in r or r['terrain']==attuned)]
        return dict(identity=key,level=level,attuned=attuned,choices=choices,selected=decisions,
                    corrections=grants,rankingEligible=False,paymentAuthority=False)


def revision(audit):
    """Check the shared parser's control rows against the named rules.

    A printed choice is an option, not an instruction to equip the first item.
    This side-by-side comparison only handles the registered discrepancies.
    """
    require(audit['coverageComplete'] and len(audit['scannedIdentities'])==audit['admittedCount'],
            'source audit incomplete')
    book=Decisions()
    fixed=book.supplemental()
    choices=list(book.choices())
    references=[]
    claimed=set()
    for r in audit['rows']:
        if r['status'] not in ('mismatch','omitted'):
            continue
        key=r['identity']
        source,loc=book.subjects[key]
        require((source,loc)==(r['subjectRef']['path'],r['subjectRef']['pointer']),'wrong subject')
        ref=r['sourceRef']
        body,matched=book.at(key,ref['pointer'])
        require(ref['path']==matched['path'] and ref['sha256']==matched['sha256']
                and ref['objectSha256']==sha(encode(body)), 'wrong original clause')
        if r['status']=='omitted':
            name=r['uid'].split('|')[0].casefold()
            if key==LEADER:
                require(name=='dispel of evil and good','unexpected Tamer correction')
                name='dispel evil and good'
            result,=[g for g in fixed if g['identity']==key and g['name'].casefold()==name]
            claimed.add(result['uid'])
            decision=dict(uid=result['uid'],level=result['level'],lane=result['lane'])
        elif key in CHOICE_KEYS:
            result,=[o for o in choices if o['identity']==key and o['level']==r['producer']['gate']]
            require(r['producer']['spell']==result['options'][0]['name'],'unexpected default')
            decision=dict(lane='requires-selection',level=result['level'])
        elif key==books.INVENTION:
            require(r['axis']=='d10' and r['printedGate'] is None,'not a random table')
            decision=dict(lane='random-casting-not-preparation')
        else:
            require(key==books.MISSILES and r['producer']['spell']=='Magic Missile','unreviewed grant')
            decision=dict(lane='free-book-entry-and-separate-limited-use',level=3)
        references.append(dict(identity=key,branch=r['branch'],cell=ref['pointer'],original=r.get('producer'),
                               reported=r['uid'],correction=decision))
    require(claimed=={g['uid'] for g in fixed},'missing original anomalies')
    return dict(edition=EDITION,rankingEligible=False,paymentAuthority=False,
                originalAudit=sha(encode(audit)),termsSource=PIN,program=sha(Path(__file__).read_bytes()),
                featureGrants=fixed,requiresChoice=choices,changes=references,
                observedClassification=Counter(r['classification'] for r in audit['rows']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    dest=parser.parse_args().out.resolve()
    require(not dest.exists() and not dest.is_relative_to(ROOT),'need new external file')
    write(dest,encode(revision(Audit().scan())))
