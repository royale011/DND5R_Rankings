"""Source coordinates for the verified field medical slice, not a new rulebook."""
import json

from . import field_rules
from .live_pilot import ROOT, encode, sha
from .module_loot_review import at

BOOK = 'book/book-xphb.json'
CONDITIONS = 'conditionsdiseases.json'
LEGACY = 'docs/work-notes/tier-adventure-days/field-trial/jobs.mjs'
LEGACY_SHA = '65077a15ec5e60a77ac1d49b77d22e42341480cfab739865b665fc0d0e4a5d58'
MEDICAL = ('heal', 'dying', 'potion', 'Cure Wounds', 'Healing Word')
PINS = (
    (BOOK, '/bookData/0/data/1/entries/16/entries/2', 'ed6421d513d600c56dc4648600d2ab8280218473154d51fcb77685198d7297ff'),
    (BOOK, '/bookData/0/data/1/entries/16/entries/2/entries/3', '6a1b6865160ad0a0cc00a4dfd506353b03ec046347c255f44a1ced8610406040'),
    (BOOK, '/bookData/0/data/1/entries/16/entries/3', 'b0799c41b6b10736715e93e7bbb64fee5eaddeb027c5e9589b357886613f26b1'),
    (BOOK, '/bookData/0/data/1/entries/16/entries/3/entries/5/entries/2', 'fb0a7e1131d771212d28aefe447bab7c856b08ecc1520b1bb90d49d3e6bda83d'),
    (BOOK, '/bookData/0/data/1/entries/17/entries/9', 'cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'),
    (BOOK, '/bookData/0/data/7/entries/3/entries/4/entries/1', 'b79ea9119c79f1287ca850bf353d285d89e26366169176c06e59c8956e9f9ba7'),
    (CONDITIONS, '/condition/7', '8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
    (CONDITIONS, '/condition/13', 'df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
    (CONDITIONS, '/condition/23', '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137'),
    (CONDITIONS, '/condition/25', 'e4e5d557295f74ad392f90cf1e13d7be4be6a69d7873fc8393fb25e82a994396'),
    (CONDITIONS, '/condition/29', 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
    ('actions.json', '/action/6', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'),
)


def evidence():
    original = field_rules.evidence()
    if sha((ROOT/LEGACY).read_bytes()) != LEGACY_SHA:
        raise ValueError('review changed historical field implementation before reuse')
    rules = {k: original['rules'][k] for k in MEDICAL}
    for file, pointer, expected in PINS:
        path = '5etools-src/data/' + file
        raw = (ROOT/path).read_bytes()
        obj = at(json.loads(raw), pointer)
        if sha(encode(obj)) != expected:
            raise ValueError(f'changed fieldcare rule: {path}#{pointer}')
        rules[obj['name']] = dict(name=obj['name'], source='XPHB', path=path, pointer=pointer,
                                  documentSha256=sha(raw), objectSha256=expected)
    return dict(rules=rules, project={**original['project'], LEGACY: LEGACY_SHA},
                legacySections={'rescue': LEGACY+'#L135-L262', 'groupTreatment': LEGACY+'#L497-L534',
                                'oldDispatch': LEGACY+'#L629-L657'},
                evidenceProducer=sha((ROOT/'strength/adventure/fieldcare_rules.py').read_bytes()),
                cells=[dict(job=j, branch=b, tier=t, pointer=f'/{(j*2+b)*4+t-1}',
                            settingsField=f'/fields/{j}', settingsThreat=f'/threats/{t-1}/{b}')
                       for j in (1,11) for b in (0,1) for t in range(1,5)])
