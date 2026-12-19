"""Pinned public source/fixture joins for the matched courier, not scoring rules."""
from . import field_rules, party_edition as party, subclass_casting, subclass_grants
from .live_pilot import HERE, sha, encode
from .module_loot_review import at

EDITION = 'matched-signed-courier-v1'
LEVELS = (3, 7, 11, 17)
SUPPORT = {'keeper': 'Fighter', 'receiver': 'Rogue'}
SPELL = 'Comprehend Languages'
# Complete sorted regular picks, PYTHONHASHSEED=0. Small selections have
# their own addresses (and retain their own complete source input hashes).
FULL_PARENT = {
    3: 'dbcd4306bb07a117a8fa714667e30e020bc37bc62ad8067043633e2ac36eeddb',
    7: 'ecda48a0d841b95e3239f4ba65c279ee615232df9ff6936d33e8327f08cd3f4e',
    11: '75a44271e297f0648862fda81f12a7f6634525eec00b31ffc7ea6019b072e411',
    17: 'd1ca3046e6b68a3962764d71a98967a9c975dab6a6bfadce28a25a94775d1dd0',
}
LEGACY_TREE = 'e2e14e1ba9d722088ce97182a4a9f28df99893391547538ecc077d928a4ba106'


def subjects():
    bases, regular, registry = party.REVIEWED, subclass_casting.SUBJECTS, subclass_grants.SUBJECTS
    names = sorted([*bases, *regular, *registry])
    if ((len(bases), len(regular), len(registry)) != (13, 4, 12) or
            sha(encode(names)) != '1ddbd1c767b7ed6bcdb153521f59b8d1f79b6c0bc618b1827764d1f171c3f331'):
        raise ValueError('published native registry changed; review before running')
    return names


def evidence():
    pins = {'party_edition.py': 'fa771fc64d2ff66f71a17238305a3c18f037951ab40412fbcc9d4278edfb9a0f',
            'party_source.mjs': '7eafdfbcc510104d2832a8ab0c1695e5f3081352bee2d0adca3a1a3d9312d152',
            'inputs.py': 'be6134255750e4f91280a3d416f58f1923d22738613f40e88d7f6e01e61c549e',
            'source_access.py': '340c7d7cd2ecfe2cf2fe778b40bb82602ecb041eb1ddbbabe439fb995bdd7c12',
            'field_rules.py': '98a6dfcc1db6cc6128bb3a319c89ad0baf0322b7329c60221f487cae9c779249'}
    for f, h in pins.items():
        if sha((HERE/f).read_bytes()) != h:
            raise ValueError('unreviewed producer: '+f)
    classes = {c: party.document(f'5etools-src/data/class/class-{c.lower()}.json')[0] for c in party.REVIEWED}
    if sha(encode(classes)) != '9d3fcef5328500c0740e2d099c13bd4d3fb5c3ca75386fc314185f12b3530f57':
        raise ValueError('unreviewed class documents')
    field = field_rules.evidence()
    prompt = field['prompts'][128]
    if prompt != [16, 0, 1, '将原本人签的凭证交回聚落']:
        raise ValueError('changed delivery fixture')
    rules = {'check': field['rules']['check']}
    for name, file, ptr, doc, obj in (
        (SPELL, 'spells/spells-xphb.json', '/spell/60', '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
         '967125267246f3836de664c4659ff628a35e36a048c83f98da314c1fa61b1141'),
        ('Paper', 'items.json', '/item/1541', '044746d2f531ff83174fe327c9a6592a132607e17f66a8a2a546a904f28d5155',
         '2b4da88b70f76d588fa33125c390641a32b5fb45a438a47b77407b0f2c009b25'),
        ('Study', 'actions.json', '/action/41', '691dc03cdf01d79d58d5881c134b1be01a668ced5f400828b9b39fd66941b5e5',
         'f69ae7f360444c6f383aa9bc2e8994eb9ffe01c205eb22bd654e9d70b761bb1a')):
        path = '5etools-src/data/'+file
        h, body = party.document(path)
        row = at(body, ptr)
        if (h, sha(encode(row)), row['name'], row['source']) != (doc, obj, name, 'XPHB'):
            raise ValueError('changed source: '+name)
        rules[name] = dict(party.source_ref(path, ptr, row), objectSha256=obj)
    return dict(version=EDITION, snapshot='ddcc0e75', project=dict(path=field_rules.PROMPTS, pointer='/128',
                sha256=field_rules.PROMPTS_SHA, cell=prompt, checkedAgainst=field['project']), rules=rules,
                producers=pins, classes=classes)


def attest(sel, identity, level):
    """An exact party selection, and real rows, not just a roster label."""
    a = sel['access']
    cls, *sub = identity.split('/')
    ref, base = a['subjectRef'], a['classRef']
    raw, chassis = party.read_ref(ref), party.read_ref(base)
    source = party.CLASS_SOURCE[cls]
    if not ((sel['identity'], sel['level'], sel['window'], sel['stock'], sel['family'], sel['alternative'], sel['paid'], sel['variant']) ==
            (identity, level, 0, 0, 0, 0, False, 'same') and (chassis['name'], chassis['source']) == (cls, source) and
            ((not sub and ref == base) or (sub and sel['subclass']['active'] and
             (raw['className'], raw['classSource'], raw['name'], raw['source']) == (cls, source, *sub)))):
        raise ValueError('selection/source identity mismatch: '+identity)
    return dict(identity=identity, pick=f'{identity}:{level}:0:0:0:0', sourceId=sel['sourceId'], subjectRef=ref,
                classRef=base, profileSha256=a['profile_sha256'], projectionSha256=sel['projectionSha256'],
                producerSha256=sel['producerSha256'], inputSha256=sel['inputSha256'], pointer=sel['pointer'],
                unadjudicatedFeatureEffects=[r['sourceId'] for r in [*sel['classFeatures'],
                    *(f['ref'] for f in sel.get('subclass', {}).get('features', []))]],
                featureScope='No dedicated feature actions. Native profile modifiers and qualified spell grants are used.')
