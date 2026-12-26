"""Committed WDMM mechanism and distinct contemporary PC casting rules."""
import json
from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import Sources, at

COMMIT = '59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
DOCS = {
    'adventure/adventure-wdmm.json': 'b25d1aca0737fff25c8922e6a45c49c83bdb18b8f04009c32a5c567f7d9e3f83',
    'bestiary/bestiary-wdmm.json': '2b29710bcd043495a7d43bf96e140f18b1fb0bc2c10a672a2f307167e30a653e',
    'bestiary/bestiary-mm.json': '1de17a0363f1a74cf2f31fa4016677a72b102bd16e045680e46f40114eb0a5e8',
    'spells/spells-xphb.json': '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
    'variantrules.json': '497cc894d3c2680c170cb29d827d48597670b0ba033e2691d8b92e6e4c056c6c',
    'class/class-wizard.json': 'a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70',
    'items-base.json':'73b9e26b579de8a2410a5a1f9964046e3aca2c62ea490b991ca0c52688685a0e',
    'book/book-xphb.json':'68a466006371a0c1863da6851c3cc2d1f968ce569a7795c9c190a3293795eaba',
    'actions.json':'691dc03cdf01d79d58d5881c134b1be01a668ced5f400828b9b39fd66941b5e5',
    'class/class-cleric.json':'1d9100e7546ead72d1ee59d888f53b7d2ba228d94641761666a311c83d374851',
    'class/class-rogue.json':'a58cad58bb99170a89e98d460c7cf429a7e5ce7ce1eb6587f61617c1cd5459fb',
    'class/class-warlock.json':'34d319fdef0b5184150b5c182038fe3ee7be89746efca4579a50e6a58fc93bb4',
}
BOOK = 'adventure/adventure-wdmm.json'
ROOM = '/adventureData/0/data/23/entries/3/entries/'
PINS = {
    '11b': (BOOK, ROOM+'12/entries/2', '77b38f3c8bf7bc4ee614bcb653c78457eceb7c4ac6eeccf0e2e589018b1786d5', 'Floor-level east secret door; guards do not leave.'),
    '11c': (BOOK, ROOM+'12/entries/3', '4b5514ea6d7527eaadd2759b0b1a9eec8aa3b6ff4ac1e0f885ca1954f1099ad9', 'Unaware vessel, unconscious AC12/99; destruction prevents return.'),
    '13': (BOOK, ROOM+'14', '40fdc4f5d3f8e84a62f8d8762876e85ecf35b74397d594962ddb122e2d3f5447', 'Three pillars; shell attacks intruders on sight.'),
    'transfer': (BOOK, ROOM+'14/entries/2/entries/2', '6afe75af6519872f3f06ccaf1bd298be4f081fb670d8f2590da91406a32b1860', 'One spirit, immediate return; same spells and remaining slots. Surviving shell ordinary, not inert.'),
    'pillar': (BOOK, ROOM+'14/entries/3', '6f0b8fd2ef19e3ee5528dc8bce98da5c96f69a2247dc9b54c461dd54070c5954', 'DC19 on one object; a minute inactive. Huge AC17/80 threshold10 poison/psychic immune.'),
    'map': (BOOK, ROOM+'1/images/0', 'eaa1d9a37dac48aae4d418df785e44aa643850dad749cde6ed3a2c8592669f19', 'Image supplied by Root: 10 ft/square; separate rooms via corridor. Not a collision mesh.'),
    'Trobriand': ('bestiary/bestiary-wdmm.json','/monster/93','0c3d1d8384d8791a6247857015eb39e18d8888858b8b7b1ebe709900f73b87c3','MM Iron Golem parent; WDMM prepared list and one slot pool.'),
    'Iron Golem': ('bestiary/bestiary-mm.json','/monster/238','52667c26dce437e083fb42b4c8e17f2bdae01ff8df3b8d3b09612182eae81229','Large; independent ordinary attack choices after transfer.'),
    'Archmage': ('bestiary/bestiary-mm.json','/monster/33','841837e95d27412e34cdfb7d46dc11060b27419a7db1ff7d0e34bd7db7c45c07','Use unbuffed AC, spell damage resistance, Magic Resistance and DC17/+9; replace spell list, no borrowed pre-casts.'),
    'Dispel Magic': ('spells/spells-xphb.json','/spell/103','124d48b815d7ae1acdbdd52f7c3d1159b92f9f86dcacba89b9f6f40895741837','Action V/S 120 ft object. Upcast auto-end references an ongoing spell of known level, not this special pillar.'),
    'threshold': ('variantrules.json','/variantrule/47','595d5d7ee9facd4adb81491ae2aef157819d27996a09efb54519462b22689417','Per single damage instance: all or none, not flat DR.'),
    'breaker': ('class/class-wizard.json','/subclassFeature/130','616d4b11dc99b89af5a9890112077b8ce1b254d54d75ce8f9e17c0a37f809817','Spell Breaker not bound for this object; do not infer refund from a spell level.'),
    'Dimension Door': ('spells/spells-xphb.json','/spell/99','15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a','Optional solo paid courier; visualize supplied unoccupied landing place in range. No passenger or retreat credit.'),
    'Attack': ('actions.json','/action/2','ecdf60c2911abc3f12a76af7977b8696cb87cedb01fcdee53a75821af4d8d58a','One main action with a real held weapon.'),
    'Dagger': ('items-base.json','/baseitem/49','708709f491661b3352376d14eb10bb009b59e185c2912a5e5a24e218e39846aa','Simple melee, 1d4 piercing, finesse.'),
    'Finesse': ('items-base.json','/itemProperty/10','5bc29d8d260c1c494b5b38f6e18889066b6ce5a4509368147e9e1ab582c0d20e','Use the same chosen Dex/Str modifier to hit and damage.'),
    'attack-roll': ('book/book-xphb.json','/bookData/0/data/1/entries/11/entries/5','bb6651a398535fa0c01b392a1582e4898d1b377aef5128ae4164bb01112b68e8','Versus AC, natural 1/20, proficiency.'),
    'damage': ('book/book-xphb.json','/bookData/0/data/1/entries/17/entries/2','818f632b060c1286a726928fe2e6364dfe004582e89204ff98b8a0e4344e2f91','Damage dice plus ability modifier.'),
    'critical': ('book/book-xphb.json','/bookData/0/data/1/entries/17/entries/3','17cca1c554b17e401bc6875f1c9b9bca84a354df3d5ad478548438c19cf0997e','Critical dagger hit 2d4 plus modifier.'),
}
for _cls in ('Wizard','Cleric','Warlock','Rogue'):
    PINS[_cls+'-weapons'] = ('class/class-'+_cls.lower()+'.json','/class/1/startingProficiencies/weapons',
        'acf6b8092d85f78f87dc65a634ad20a9248220b047ff5e40ada9f3a5311c6759' if _cls=='Rogue' else
        '901ed18681b78a23de21645c226a24389c6126fb34e3618667c3a88454411c2c','Simple-weapon proficiency for this source base class.')

extra = json.loads((HERE/'workshop_sources.json').read_bytes())
DOCS.update(extra['documents'])
PINS.update(extra['pins'])


def sources():
    source = Sources(ROOT, COMMIT)
    rows = {}
    for name, (doc, ptr, obj_hash, meaning) in PINS.items():
        path = '5etools-src/data/' + doc
        row = at(source.read(path), ptr)
        if source.document_hashes[path] != DOCS[doc] or sha(encode(row)) != obj_hash:
            raise ValueError('unreviewed workshop rule: ' + name)
        rows[name] = dict(ref=path+'#'+ptr, documentSha256=DOCS[doc], objectSha256=obj_hash,
                          interpretation=meaning, row=row)
    return rows
