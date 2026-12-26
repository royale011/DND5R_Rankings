"""Verified rule objects added by the compatibility/withdrawal child."""
from .module_loot_review import Sources, at
from .workshop_rules import ROOT, COMMIT, DOCS, encode, sha

SPELL = 'spells/spells-xphb.json'
BOOK = 'book/book-xphb.json'
ACTION = 'actions.json'
CONDITION = 'conditionsdiseases.json'
DOCUMENTS = {**DOCS, CONDITION: 'c561fbf148e1dd2c9db7a93ec8892af5b7c4ebdd6b2de2fcc7882d2796d6bef3'}
PINS = {
    'Counterspell': (SPELL, '/spell/79', '11889b66ffcc248ebaa3740dc30e130c630a538cb5aa43795b0833fd8be5dc61'),
    'Fire Bolt': (SPELL, '/spell/140', '3a6c9180340494989ba9d0c65e61050facf644de6788db4d20d9a51d81ed6bc5'),
    'Fireball': (SPELL, '/spell/143', '8248a0bdf1778b059e3d5fa625538a2dabf1c531d38731db7c9c05b31e90c0e2'),
    'Blight': (SPELL, '/spell/36', '22425f9845af9ad60b695023ded8aff6980f652e874599a67f67fa2acb425f04'),
    'Chain Lightning': (SPELL, '/spell/44', '932561380967d961b82a29c48c58819608dd1ebd749a1d13380cb923a9696286'),
    'Power Word Kill': (SPELL, '/spell/267', '557f37f423b7878c1d40cd582070b56a62e92ff08b4a17829dfac5a197da70f9'),
    'Power Word Stun': (SPELL, '/spell/268', '284141ddd26e490a7131b7f18f3065815c3d14365734ae027c7581f3ae9fa31c'),
    'movement': (BOOK, '/bookData/0/data/1/entries/16/entries/3', 'b0799c41b6b10736715e93e7bbb64fee5eaddeb027c5e9589b357886613f26b1'),
    'opportunity': (BOOK, '/bookData/0/data/1/entries/16/entries/7/entries/2', '7c64139d3570132a662ee276c4e37fb102def62e4d76b4f02130985475fbf164'),
    'saving-throw': (BOOK, '/bookData/0/data/1/entries/11/entries/4', 'cefa4ae424b966dfd6fb68743550481560e1efacac0a2da716b0a1f26748e7b3'),
    'one-slot': (BOOK, '/bookData/0/data/7/entries/3/entries/4/entries/1', 'b79ea9119c79f1287ca850bf353d285d89e26366169176c06e59c8956e9f9ba7'),
    'somatic': (BOOK, '/bookData/0/data/7/entries/3/entries/6/entries/3', '35d2330edaa0398cd570d110a9a1a9938cdfa1b33b3295443f75a215dda3ba74'),
    'material': (BOOK, '/bookData/0/data/7/entries/3/entries/6/entries/4', '1ce195840096fe395aa5ac6d68897eb3035522b19c40f11a3b9c394329aecebd'),
    'dash': (ACTION, '/action/6', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'),
    'disengage': (ACTION, '/action/9', 'db2cdea57bc1a1dddc7d87db4446222005754240dabce07d696dded9b4a0e589'),
    'zero': (BOOK, '/bookData/0/data/1/entries/17/entries/9', 'cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'),
    'incapacitated': (CONDITION, '/condition/13', 'df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
    'prone': (CONDITION, '/condition/23', '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137'),
    'restrained': (CONDITION, '/condition/25', 'e4e5d557295f74ad392f90cf1e13d7be4be6a69d7873fc8393fb25e82a994396'),
    'stunned': (CONDITION, '/condition/27', 'a77e2c6f76ddfb74c2f4e156f652d81cb90d79f7f9712b580fbe25c6ca5848c2'),
    'unconscious': (CONDITION, '/condition/29', 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
}


def sources():
    source = Sources(ROOT, COMMIT)
    rows = {}
    for key, (doc, ptr, digest) in PINS.items():
        path = '5etools-src/data/' + doc
        row = at(source.read(path), ptr)
        if source.document_hashes[path] != DOCUMENTS[doc] or sha(encode(row)) != digest:
            raise ValueError('unreviewed workshop exit rule: ' + key)
        rows[key] = dict(ref=path+'#'+ptr, documentSha256=DOCUMENTS[doc], objectSha256=digest, row=row)
    return rows
