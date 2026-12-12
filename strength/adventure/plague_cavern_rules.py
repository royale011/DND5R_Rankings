"""Verify exact CM and rule objects for the bounded cavern edition."""
import json
from . import plague_rules
from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import Sources, at

CM = 'adventure/adventure-cm.json'
SPELL = 'spells/spells-xphb.json'
MM = 'bestiary/bestiary-mm.json'
LICH = 'bestiary/bestiary-cm.json'
P = '/adventureData/0/data/18/entries/'
PINS = {
    'CM:Wish limit': (CM, P+'2', 'd82837b6b36aef45ef40a1e16e2e66f8b4d3772e4107c5d8080670ba087c0f95'),
    'CM:L1': (CM, P+'5/entries/2/entries/2', '2d6c9285d780b5799f420a3c710b4ac2dd00a02f63f3a508dfdebd453def4f6c'),
    'CM:L3': (CM, P+'5/entries/2/entries/4', '0fa404bf68df7b2a57b66a687c1b3819a890e4c1f11080a1050d05eff04cf510'),
    'CM:L7': (CM, P+'5/entries/2/entries/8', 'a15dc45110ab432f6ba55c610c21bd7cf84c36170437a905d9d68df75b5fd9b1'),
    'CM:L9': (CM, P+'5/entries/2/entries/10', '4783d36855d6278bfd39da3d14c6a0a8c73dcc046bc4859a5744aac97717519c'),
    'CM:L11': (CM, P+'5/entries/2/entries/12', 'a95963a9f96ed5c70bf0a99745aabf777926096b6ff493a5241893d481e4fc71'),
    'CM:Defeat': (CM, P+'6', '351d6f129355827decbe058d9d9841b02a067822bbc261db799eade953b3c1ad'),
    'CM:Lair': (CM, P+'7/entries/2', '09c00d2240a9320fc1aeadb574abfd22150c1e78b77a125cd39f69a1ca27a8f9'),
    'MM:Behir': (MM, '/monster/50', 'd27f0ee0301b1b5a3f3c6f0186dcb25ce807e6ef1304a2ac452c5028a84d0ee8'),
    'MM:Sprite': (MM, '/monster/368', 'e13966b9a100d58074b13fcc5f2427d3fafc07b445eeaa9823fa30821892428c'),
    'CM:Lichen Lich': (LICH, '/monster/20', 'c774186393fa507bf0a2ef0d67951614f2597605699a684d34f7253a2be32d73'),
    'XDMG:Brown Mold': ('trapshazards.json', '/hazard/6', 'd0d34c4a3631b80e1d1957c8e4c6e4de745b181aeff63cbfebb8a0d2acde55cf'),
    'XDMG:Yellow Mold': ('trapshazards.json', '/hazard/79', '1d386afe68943b86ea5942b9b22a06609d1f214d07c32b8d1ce004f344b4e531'),
    'XPHB:Antilife Shell': (SPELL, '/spell/9', '97711f1a58fe41a32742e19a14836d15a8b4d276740dd587c3be87f30e2c09a9'),
    'XPHB:Eldritch Blast': (SPELL, '/spell/117', 'e5f9e7e9d2873c06caebc5d6de2bd7ed5cfaa5468a4b792f7de9b72fae0005bc'),
    'XPHB:Fireball': (SPELL, '/spell/143', '8248a0bdf1778b059e3d5fa625538a2dabf1c531d38731db7c9c05b31e90c0e2'),
    'XPHB:Gust of Wind': (SPELL, '/spell/173', '3cf08fd9d08faad2b05c7f6370f39ba9986e9f561b550318c77dbdfd2218036e'),
    'XPHB:Magic Missile': (SPELL, '/spell/220', '19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d'),
    'XPHB:Resurrection': (SPELL, '/spell/289', '56a4e8ea5c60bd33da161554e88fcf5cfb29b60906b2d09456fdf8a4a487ada9'),
    'XPHB:Revivify': (SPELL, '/spell/291', '53c0cb56b7bc6f063be797a0c659e83c7755faa7821f86f9483d29f49be2df99'),
    'XPHB:Sacred Flame': (SPELL, '/spell/293', 'f8cb78506a3f35a107dbeae411962e67ba776dad1dc9ca5cc3e33590f5c88fae'),
    'XPHB:True Resurrection': (SPELL, '/spell/364', '395151c0e1a3274d325fd3664121db9482c02da8c1377e8d7a40c76568d2233a'),
    'XPHB:Death Saving Throw': ('variantrules.json', '/variantrule/51', '96ad215af82efc0897e5126ee5fa0929955979e5156a266ade6438ccbb76cc55'),
}


def evidence():
    docs = {**plague_rules.DOCUMENTS,
            LICH: '44691ec9607f2ef149979e38b51649c3d936eac963b87179f3ba8bb49e4986a1'}
    extra = json.loads((HERE / 'plague_cavern_sources.json').read_bytes())['extraPins']
    sources = Sources(ROOT, plague_rules.SOURCE)
    rules = {}
    for key, (file, pointer, digest) in {**PINS, **extra}.items():
        path = '5etools-src/data/' + file
        document = sources.read(path)
        obj = at(document, pointer)
        if sources.document_hashes[path] != docs[file] or sha(encode(obj)) != digest:
            raise ValueError('changed cavern source: ' + key)
        ref = {'sourceId': key + ':' + path + '#' + pointer, 'path': path,
               'pointer': pointer, 'sha256': docs[file]}
        rules[key] = {'ref': ref, 'objectSha256': digest}
    return {'sourceCommit': plague_rules.SOURCE, 'rules': rules}
