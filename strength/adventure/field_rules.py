"""Reviewed public rule objects and project fixtures for the field child."""
import json
from .live_pilot import ROOT, encode, sha
from .module_loot_review import at

PROMPTS = 'data/strength/inputs/editorial/field-prompts.json'
SETTINGS = 'docs/work-notes/tier-adventure-days/field-trial/field-settings.json'
PROMPTS_SHA = 'b3cb43f08468c10f771c3c83551cf9c8a05ae9ced63fac32a708e9df211d5be0'
SETTINGS_SHA = 'ac7390cf80a2efba7529ccaefb3b143a3a4a478e6263adaaa74e7ca69edf11cf'
# Canonical object hashes (not search hits or translated names).
FEATURES = {
    'cleric': (26, '0eef7e729201ec88281e2642fd0442b5c0af7c5e2e12e481234401eacdd77ad5'),
    'druid': (22, 'c0ba8b9af106fb51b136a35157c241d52c932d42d587a7b0ffe715b3fb3f03ea'),
    'wizard': (16, '438b1c397abb54fa138b55084c2917563fcd2aa8068775b72015dd92e1e0b5d7'),
    'artificer': (0, '167b2f698e07b67c700aebe8ac6287e1dc29ea5663f470ae47de14e91f398aba'),
    'ranger': (32, '5d7d63827dd1c8d78c1e15345a695be35c7ad57aeb6a2e7274a720bad446eaa7'),
    'paladin': (25, '77a36cc1c9b1e9729e3069eb96b05f0bb8ff48b4a3e85cde0c847f965b4abaa8'),
    'bard': (29, '788e373c6b443ddb4dceb04a7b9ec3068e5058a3f07fbef8fea738d9162f9955'),
    'sorcerer': (21, '18207485aa70a0a1806aedd902c083685002e0b3eaf1ed050f03fb0efc861cbc'),
    'warlock': (20, '84224b3efbc94e1060cc137dff7032a26d15a6b6ef646eba916800ab3b686f7e'),
}
RULES = (
    ('memorize', 'class/class-wizard.json', '/classFeature/20', '756a46191499c809b9a903328ec7c7226a2a31a1f86fb594c25df84da6491ba0'),
    ('inspire', 'class/class-bard.json', '/classFeature/28', '3ad86ef5a32cb057e5bb2a4bcdd4d553449af86cdc9f3f8ecead01d5d64e1377'),
    ('long', 'variantrules.json', '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    ('short', 'variantrules.json', '/variantrule/195', '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
    ('check', 'book/book-xphb.json', '/bookData/0/data/1/entries/11', '429229eafd50f7432c6be72e58b87219f30dc3e205284521937cb75814d67260'),
    ('heal', 'book/book-xphb.json', '/bookData/0/data/1/entries/17/entries/8', '9b3d8c32e6b761cc5aac5bfc5b2ba3009f66c4b0c4de0e0029ccf277e546117d'),
    ('dying', 'book/book-xphb.json', '/bookData/0/data/1/entries/17/entries/9/entries/4', '8a7a1eee41afe86104850aa5ca2da366b3b6ce86ff0135eadca6f954bda46896'),
    ('potion', 'items.json', '/item/1672', '426c06e17bc3bc0e71d06c94c104d9100e26f0573e5f41cd092f430fa7ff6046'),
    ('Cure Wounds', 'spells/spells-xphb.json', '/spell/86', 'd4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba'),
    ('Healing Word', 'spells/spells-xphb.json', '/spell/180', '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'),
)


def pinned(path, expected):
    raw = (ROOT/path).read_bytes()
    if sha(raw) != expected:
        raise ValueError('changed field input: ' + path)
    return json.loads(raw)


def evidence():
    rules = {}
    for key, file, ptr, expected in [*RULES, *((cls, f'class/class-{cls}.json', f'/classFeature/{i}', h)
                                               for cls, (i, h) in FEATURES.items())]:
        path = '5etools-src/data/' + file
        raw = (ROOT/path).read_bytes()
        obj = at(json.loads(raw), ptr)
        if sha(encode(obj)) != expected:
            raise ValueError('changed field rule: ' + key)
        rules[key] = dict(path=path, pointer=ptr, documentSha256=sha(raw), objectSha256=expected,
                          source=obj.get('source', 'XPHB'), name=obj['name'])
    rows = pinned(PROMPTS, PROMPTS_SHA)
    if [row[:3] for row in rows] != [[i,c,t] for i in range(17) for c in range(2) for t in range(1,5)]:
        raise ValueError('incomplete or reordered field cells')
    settings = pinned(SETTINGS, SETTINGS_SHA)
    if any(rows[(i*2+c)*4+t-1][3] != settings['civil'][t-1][i-12][c]
           for i in range(12,17) for c in range(2) for t in range(1,5)):
        raise ValueError('field prompts disagree with actual civil fixtures')
    return dict(rules=rules, prompts=rows, threats=settings['threats'], families=settings['fields'],
                project={PROMPTS: PROMPTS_SHA, SETTINGS: SETTINGS_SHA})
