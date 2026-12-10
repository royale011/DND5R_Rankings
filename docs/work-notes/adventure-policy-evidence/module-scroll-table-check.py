"""Exact direct-scroll supply conditional on two printed treasure events.

Run with --root PROJECT --out OUTPUT. This is not Monte Carlo, a campaign loot
frequency, a probability of obtaining a specific spell, or a score. The DM may
choose treasure rather than use the random branch; that branch has no inferred
distribution here. Indirect item effects are outside this calculation.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
import sys


def ranges(rows):
    seen=set()
    out=[]
    for row in rows:
        text=row[0]
        assert isinstance(text,str) and re.fullmatch(r'\d{1,3}(?:-\d{1,3})?',text), text
        bounds=[int(x) or 100 for x in text.split('-')]
        low,high=(bounds[0],bounds[-1])
        assert 1<=low<=high<=100
        values=set(range(low,high+1))
        assert not values&seen, 'overlapping d100 rows'
        seen.update(values)
        out.append((F(len(values),100),row))
    assert seen==set(range(1,101)), 'incomplete d100 coverage'
    return out


def binomial(n,p):
    return {i:F(math.comb(n,i))*p**i*(1-p)**(n-i) for i in range(n+1)}


def convolve(a,b):
    out=defaultdict(F)
    for x,p in a.items():
        for y,q in b.items():out[x+y]+=p*q
    return dict(out)


def number(x):return {'exact':str(x),'decimal':float(x)}


def summarize(pmf):
    assert sum(pmf.values())==1
    return {'expectedCount':number(sum(k*p for k,p in pmf.items())),
            'atLeastOne':number(1-pmf.get(0,F())),
            'countDistribution':{str(k):number(p) for k,p in sorted(pmf.items()) if p}}


def main(root):
    sys.path.insert(0,str(root))
    from strength.adventure.module_loot_review import CATALOGUE,Sources,at,review
    raw=(root/CATALOGUE).read_bytes()
    catalogue=json.loads(raw)
    review(root,catalogue)
    src=Sources(root,catalogue['sourceCommit'])
    references={}
    def read(key):
        r=catalogue['sourceRefs'][key];references[key]=r
        return at(src.read(r['path']),r['pointer'])
    tables={}
    hoard=None
    for support in catalogue['originalDmgTableSupport']:
        name=support['name']
        if re.fullmatch(r'Magic Item Table [A-H]',name):
            table=read(support['sourceRefs'][0]);by_rank=defaultdict(F)
            for probability,row in ranges(table['rows']):
                if isinstance(row[1],dict):
                    assert row[1].get('caption')=='Figurine of Wondrous Power'
                    assert not re.search('scroll',json.dumps(row[1]),re.I)
                    continue
                spell=re.fullmatch(r'\{@item Spell scroll \((cantrip|[1-9](?:st|nd|rd|th) level)\)\}',row[1])
                if spell:by_rank[0 if spell[1]=='cantrip' else int(spell[1][0])]+=probability
            tables[name[-1]]=dict(by_rank)
        elif name.startswith('Treasure Hoard: Challenge 5'):
            candidate=read(support['sourceRefs'][0])
            if candidate['type']=='tableGroup':hoard=candidate['tables'][1]
    assert set(tables)==set('ABCDEFGH') and hoard is not None
    records={r['id']:r for r in catalogue['records']}
    fire=records['table:atg-fire-chest3'];hill=records['table:atg-hill-hoard']
    for record in (fire,hill):
        for key in record['sourceRefs']:read(key)
    draws=fire['objects'][0]['rolls']
    assert draws=={'A':4,'B':2,'C':2,'D':1,'E':1}
    assert fire['objects'][0]['filter']=='keep only potion or scroll; discard all other results without reroll'
    conditions={
        'allSpellScrolls':set(range(10)),
        'level1PlusSpellScrolls':set(range(1,10)),
        **{'rankAtMost'+str(rank):set(range(1,rank+1)) for rank in range(1,10)},
    }
    events={}
    for label,ranks in conditions.items():
        single={t:sum(p for rank,p in data.items() if rank in ranks) for t,data in tables.items()}
        fire_pmf={0:F(1)}
        for t,n in draws.items():fire_pmf=convolve(fire_pmf,binomial(n,single[t]))
        hill_pmf=defaultdict(F)
        for weight,row in ranges(hoard['rows']):
            instruction=row[-1]
            if instruction=='—':hill_pmf[0]+=weight;continue
            once=re.fullmatch(r'Roll once on \{@table Magic Item Table ([A-H])\}\.',instruction)
            many=re.fullmatch(r'Roll \{@dice 1d([46])\} times on \{@table Magic Item Table ([A-H])\}\.',instruction)
            assert once or many, instruction
            count_options=[1] if once else list(range(1,int(many[1])+1))
            table=once[1] if once else many[2]
            for n in count_options:
                for count,p in binomial(n,single[table]).items():hill_pmf[count]+=weight*p/len(count_options)
        events[label]={'hillHoard':summarize(hill_pmf),'fireChest3':summarize(fire_pmf)}
    return {'schema':1,'method':'exact rational enumeration of independent printed fair dice',
        'sourceCommit':src.commit,'catalogueSha256':hashlib.sha256(raw).hexdigest(),
        'producerSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'executionBound':False,'rankingEligible':False,'sourceRefs':references,
        'perTableDirectSpellScrolls':{t:{str(rank):number(p) for rank,p in sorted(data.items())} for t,data in tables.items()},
        'conditionalResults':events,
        'conditions':['Only the random-table branch, after the specified treasure event is made available.',
            'Each printed die is fair and rolls are independent; discarded results are not rerolled.',
            'Fire chest belongs to a later region, not the hill-stage starting inventory.'],
        'unknown':['Probability of locating, reaching, searching, safely taking and retaining the treasure.',
            'DM selection or substitution policy; named-spell selection within a rank.',
            'Wizard-list membership, prior duplicates, actual book access and copying budget/check outcome.',
            'Indirect scrolls from Robe of Useful Items are excluded; Fire chest discards that robe.',
            'rankAtMost is only rank compatibility, not confirmed eligible Wizard spells or learned spells.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();result=main(args.root.resolve())
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    for scope in ('allSpellScrolls','level1PlusSpellScrolls'):
        print(scope,json.dumps({k:{x:v[x] for x in ('expectedCount','atLeastOne')} for k,v in result['conditionalResults'][scope].items()}))
