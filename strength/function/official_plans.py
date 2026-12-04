"""The independently chosen Holy Nova preparation for the official five-day confirmations."""
from copy import deepcopy
from functools import cache
from .core import PUB,rows,tier

SOURCE=PUB/'official-nova-policy-choices.csv'


@cache
def plans():
    return {(r['身份'],int(r['Tier'])):r['预演选定策略'] for r in rows(SOURCE)}


def selected(identity,level):
    return plans().get((identity,tier(level)),'original')


def apply(packet,plan):
    if plan=='original':return packet
    if plan not in ('off','reserve'):raise ValueError(('unknown independently selected Nova preparation',plan))
    result={**packet,'world':{**packet['world'],'novaMode':plan}}
    if plan=='reserve':return result
    w=result['world'];w['spells']={k:v for k,v in w['spells'].items() if k!='Holy Nova'}
    w['clericList']=[n for n in w['clericList'] if n!='Holy Nova']
    result['profiles']=deepcopy(packet['profiles'])
    for p in result['profiles']:
        refund=p['cls']=='Cleric' and 'Holy Nova' in p['releasable']
        for key in ('known','releasable','flex','longBook','shortBook','free','arcanum','mastery'):
            p[key]=[s for s in p[key] if s!='Holy Nova']
            if refund and key in ('known','releasable') and 'Banishment' not in p[key]:p[key].append('Banishment')
    return result
