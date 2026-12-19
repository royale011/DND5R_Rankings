"""2B 的规则指纹；守卫的摆位和行动方针是项目条件。"""
import json
import re

from .live_pilot import ROOT, encode, sha
from .module_loot_review import at

DATA = '5etools-src/data/'
L9A = 'adventure/adventure-kftgv.json#/adventureData/0/data/5/entries/10/entries/5/entries/6/entries/'
RULES = {
    'design': (L9A+'4', 'c0783909afbb485fbc0a300e9e098e983ed2bf921007beeacbd0afd77ed84c17'),
    'device': (L9A+'5', '21628196e6d6db6de5858e7019b2e90f5556e0b10d437e0605b37777c6a0ddbd'),
    'crown': ('spells/spells-xphb.json#/spell/84', 'eb41f698573dea5161722691b43692608897f39ed1cd2e7909c780f6bfc2e7e6'),
    'charmed': ('conditionsdiseases.json#/condition/3', 'b42c3cdc430e391d10efbea52a50cc37818392102ebdd3df233419bff78858f7'),
    'guard': ('bestiary/bestiary-xmm.json#/monster/232', 'd5ce8c20153e99a3838d8c738950510b5e21d5e2628d268a509ec4e93e96b249'),
    'turn': ('book/book-xphb.json#/bookData/0/data/1/entries/16/entries/2/entries/3', '6a1b6865160ad0a0cc00a4dfd506353b03ec046347c255f44a1ced8610406040'),
    'attack': ('book/book-xphb.json#/bookData/0/data/1/entries/11/entries/5', 'bb6651a398535fa0c01b392a1582e4898d1b377aef5128ae4164bb01112b68e8'),
    'critical': ('book/book-xphb.json#/bookData/0/data/1/entries/17/entries/3', '17cca1c554b17e401bc6875f1c9b9bca84a354df3d5ad478548438c19cf0997e'),
    'disengage': ('actions.json#/action/9', 'db2cdea57bc1a1dddc7d87db4446222005754240dabce07d696dded9b4a0e589'),
}


def evidence():
    sources, objects = {}, {}
    for name, (ref, digest) in RULES.items():
        path, pointer = (DATA+ref).split('#')
        obj = at(json.loads((ROOT/path).read_bytes()), pointer)
        if sha(encode(obj)) != digest:
            raise ValueError(f'unreviewed 2B rule: {ref}')
        sources[name] = dict(ref=DATA+ref, sha256=digest)
        objects[name] = obj
    guard, design = objects['guard'], objects['design']['entries'][0]
    spear = next(a for a in guard['action'] if a['name'] == 'Spear')['entries'][0]
    hit, reach, dice, sides, flat = map(int, re.search(
        r'\{@hit (\d+)\}, reach (\d+) ft\..*\{@damage (\d+)d(\d+) \+ (\d+)\}', spear).groups())
    dc, = map(int, re.findall(r'\{@dc (\d+)\}', design))
    minutes, = map(int, re.findall(r'duration of (\d+) minute', design))
    return dict(sources=sources, dc=dc, seconds=60*minutes, guard=dict(
        hp=guard['hp']['average'], wis=(guard['wis']-10)//2,
        speed=guard['speed']['walk'], reach=reach, hit=hit, dice=dice, sides=sides, flat=flat))
