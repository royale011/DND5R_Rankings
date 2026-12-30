"""核对公开原文；题卡不是两方的命令、地图或人物表。"""
import json
from .live_pilot import ROOT, encode, sha
from .module_loot_review import Sources, at
from .party_edition import require, source_ref

COMMIT = '59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
PINS = (
    ('aud', 'adventure/adventure-aud.json', '/adventureData/0/data/6/entries/9/entries/2/entries/3/entries/1/items/1', '7cdb556793eeb5177d5dcf99ee0bbb8d1404c34f10b3ae0597a1f6ca0bdf1bd8'),
    ('influence', 'actions.json', '/action/27', '46c1d269efb45157c49374b936109d538109a97bcf92619366ee2b2cb5bae033'),
    ('utilize', 'actions.json', '/action/46', 'a4d0209a477e9044bc3687badd5af090f100ab754eafb14d2a7cdcbec7962bbe'),
    ('lock', 'items.json', '/item/1282', 'be5014a16a65f03fdb365150d9040aec42f43ade6680359f144595d8950e43c5'),
    ('tools', 'items.json', '/item/2383', 'd2899167ad593ea40eeb8ce64ae7c8f1ffe08e681ec7e3d8cd8076415b96cfc5'),
    ('tool-proficiency', 'book/book-xphb.json', '/bookData/0/data/6/entries/5/entries/3', '884fd701386d9735daafbb93eac90e25f68f8c447e81c98b2782163758625a21'),
    ('rogue', 'class/class-rogue.json', '/class/1', '7694ca88a1c2c71c9bbcb3c79b1a96d266765cb4a2229fd07aa2df6a76d5a078'),
    ('expertise-choice', 'class/class-rogue.json', '/classFeature/36', '40fa57d34006a64a72b9a9acc4b243c585f775ac815a43e480cada140d651ef1'),
    ('expertise', 'variantrules.json', '/variantrule/103', '39590c7d148ac2418a636a97fdf004ff5677806980bf8913482c54106c5f71b5'),
    ('knock', 'spells/spells-xphb.json', '/spell/203', 'acf13049fac445fa84085a53b7d1ba6176d28c1b321430ec8eb10ffb685f8d2a'),
    ('friendly', 'variantrules.json', '/variantrule/116', 'bf77d752e6cc681fc44c5466d832c868fa19a6043c1ffa2ae27eef9340976f29'),
    ('hostile', 'variantrules.json', '/variantrule/129', '2d63f956eb55426b49b616889e19fffddb6f59fcc481749f2120436f5e073212'),
    ('indifferent', 'variantrules.json', '/variantrule/135', '7a47439a77c4146a97377bff7c2075737f2f4b8db5b0a1bfe5c4ec6d31eceda7'),
    ('long', 'variantrules.json', '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    ('short', 'variantrules.json', '/variantrule/195', '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
    ('reliable', 'class/class-rogue.json', '/classFeature/38', 'e91fb3fe3b0b06ba15809c8cc7b3892085868fbb7c715fcd49abf45263cf8b1d'),
)


def evidence():
    src = Sources(ROOT, COMMIT)
    rules = {}
    for key, filename, pointer, expected in PINS:
        path = '5etools-src/data/' + filename
        row = at(src.read(path), pointer)
        require(sha(encode(row)) == expected, 'changed parley source: ' + key)
        rules[key] = dict(objectSha256=expected, ref=source_ref(path, pointer, {
            'source': 'AUD' if key == 'aud' else 'XPHB', 'name': row['name']}))
    path = 'docs/work-notes/tier-adventure-days/cards.json'
    pointer = '/cards/16'
    row = at(json.loads((ROOT/path).read_bytes()), pointer)
    require(sha(encode(row)) == 'ef4152cb463b547eef63a83f10260a3625386f4da9c5eea19e35f452899e223c', 'changed 4B card')
    return dict(sourceCommit=COMMIT, rules=rules, projectCard=dict(path=path, pointer=pointer, row=row))
