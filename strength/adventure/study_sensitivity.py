"""Exact checks of Study and a predeclared alternative Scholar selection.

A one-skill counterfactual, not a second full day, population estimate or score.
"""
import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path

from . import study_baseline as study
from .live_pilot import sha, encode, write, ROOT
from .reassessment_report import require
from .field_edition import verify
from . import inputs


def chance(mod,floor,dice,dc):
    require(all(type(v) is int for v in (mod,floor,dice,dc)) and
            dice in (1,2) and 1<=floor<=20,'not a normal or advantaged d20')
    failures=sum(max(r,floor)+mod<dc for r in range(1,21))
    return 1-Fraction(failures,20)**dice


def test_level(work):
    seal=json.loads((work/'report.json').read_bytes())
    package=work/seal['bundle']
    verify(package)
    data=json.loads((package/'recipe.json').read_bytes())
    raw=(work/'seats.csv').read_bytes()
    require(sha(raw)==seal['table'] and seal['rankingEligible'] is False and
            data['version']==study.VERSION,'changed signed comparison')
    rows=[x for x in csv.DictReader(raw.decode().splitlines()) if x['deadline']=='180']
    require(len(rows)==seal['seats'],'incomplete default controls')
    counts=Counter()
    h,book=study.party_edition.document('5etools-src/data/class/class-wizard.json')
    scholar=book['classFeature'][17]
    require(h=='a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70' and
            (scholar['source'],scholar['name'],scholar['level'])==('XPHB','Scholar',2),
            'changed Scholar rule')
    for x in rows:
        mod,floor,dice=(int(x[k]) for k in ('mod','floor','dice'))
        p=chance(mod,floor,dice,14)
        require(p==Fraction(x['checkChance']),'unmatched theoretical rate')
        if p==1:
            counts['always']+=1
            counts['floorMatters' if chance(mod,1,dice,14)<1 else 'modifierSufficient']+=1
        if x['checks']==x['attempts']:
            counts['allObserved']+=1
            counts['allObservedButNotCertain']+=int(p<1)
        for dc in (12,14,16,18,20):
            counts[f'certainAt{dc}']+=int(chance(mod,floor,dice,dc)==1)
    default,=[x for x in rows if x['identity']=='Wizard' and x['variant']=='same']
    role=data['selections']['Wizard']
    profile=role['profile']
    n=seal['level']
    with inputs.full_vocabulary() as modules:
        c=modules[1].Card('Wizard',n)
        require(profile['pb']==c.prof and profile['stat'][3]==c.stat('int') and
                c.trained('Investigation') and c.expert('Investigation') and c.trained('Arcana')
                and not c.expert('Arcana') and {'Investigation','Arcana'}<=set(profile['trained'])
                and int(default['mod'])==c.mod('Investigation','int')==profile['stat'][3]+2*c.prof
                and default['floor']==default['dice']=='1','changed ordinary Wizard build')
    sensitivity=[]
    for dc in (12,14,16,18,20):
        mod=int(default['mod'])
        sensitivity.append(dict(dc=dc,investigation=str(chance(mod,1,1,dc)),
                                arcana=str(chance(mod-profile['pb'],1,1,dc))))
    return dict(level=n,seats=len(rows),table=seal['table'],counts=counts,profile=role['profileSha256'],
                skillModifier=int(default['mod']),proficiency=profile['pb'],wizard=sensitivity)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    dest=args.out.resolve()
    require(not dest.exists() and not dest.is_relative_to(ROOT),'need a new external file')
    result=dict(rankingEligible=False,program=sha(Path(__file__).read_bytes()),
                levels=[test_level(args.root/f'study-final-{lv}') for lv in study.fixture.LEVELS])
    write(dest,encode(result))
