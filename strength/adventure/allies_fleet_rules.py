"""Reviewed public objects used by the 3C fleet child (no scenario timings here)."""
from . import allies_edition as parent, party_edition
from .live_pilot import ROOT, encode, sha
from .module_loot_review import Sources, at

CH5 = '/adventureData/0/data/5/entries/'
AUD = parent.AUD
XMM = 'bestiary/bestiary-xmm.json'
PINS = {
    'brief': (AUD, CH5+'7', 'c3e04f7bd3eb4308747a7b2aaba76d16203acfab919897a0905d104d3fb7409c', 'AUD'),
    'gate': (AUD, CH5+'10', '92552fa301b1c21e9879b4e27b6dcdd2f4d5c3b9bd0b3af6f6af3546b144aa76', 'AUD'),
    'rental': (AUD, CH5+'11/entries/3', 'dc65fcffd7fee5b1493db149546ac3030fbda5f92c746e865c4f9a70e8d9a568', 'AUD'),
    'cove': (AUD, CH5+'12/entries/1', 'c36de86caf92229010a0759f086eacafc148efc5347be9e73b4f4732a0c7694f', 'AUD'),
    'lookouts': (AUD, CH5+'12/entries/6/entries/2', 'a9c4345ab089c465803553be43f3536c0208bb4b7d74bd2cb8fe6d77573501ab', 'AUD'),
    'captain': (AUD, CH5+'12/entries/6/entries/5', 'ae2a0e48359d2657cb5388b99213d5779e32b0bf5d93a02f8e55e963b4507643', 'AUD'),
    'blade': (AUD, CH5+'12/entries/6/entries/6', 'b89722793326f4fa278fea43def1625b46dbc842d292bc52637610d6045d2ba7', 'AUD'),
    'treasure': (AUD, CH5+'12/entries/6/entries/10/entries/4', 'c8c6a0f62785416384ee44c259a38c03a29d3408b0fe8517da1b075b731f9233', 'AUD'),
    'conclude': (AUD, CH5+'13', 'b1e05683a15d1366dde36588853612d5c05ca9a383ec396dd414ef3b176322eb', 'AUD'),
    'keelboat': ('items.json', '/item/1222', '605d897b1cd7baaf64669d6f92c9821b2c04a1beaa1d14d3f672fc00ee3c0fd0', 'XPHB'),
    'sailing': ('items.json', '/item/1980', 'af5aeb72ed6b238409e141d4bed3c036bb4ced284080a8cf29cf8c5d3271a182', 'XPHB'),
    'script': ('spells/spells-xphb.json', '/spell/195', '6c730bf555f53eca57af7e3c0a5a4c808438939f3ed63e9b0a11a51434445ed6', 'XPHB'),
    'influence': ('actions.json', '/action/27', '46c1d269efb45157c49374b936109d538109a97bcf92619366ee2b2cb5bae033', 'XPHB'),
    'longRest': ('variantrules.json', '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052', 'XPHB'),
    'noble': (XMM, '/monster/322', '4994931608019697395ee5a3898ccb3d3ab7cf9042b310102b2f98179a3c860f', 'XMM'),
    'pirate': (XMM, '/monster/343', '90f6ff5352276ff63dae60980c5ee746d1f30c8d8f1ba65db9bd6b0283688f6a', 'XMM'),
    'admiral': (XMM, '/monster/344', 'b4fec90900b2af03bec9d82386c6c99660c7886bc3838d17e6333981fe9ad5c0', 'XMM'),
    'pirateCaptain': (XMM, '/monster/345', '4e6113b4bbca3e838948f15e6ada73e5ad4b4ec3dd1c520c234c2e2c2b0e7ab8', 'XMM'),
}


def sources():
    verified = Sources(ROOT, parent.SOURCE)
    party_edition.document.cache_clear()
    rows = {}
    for name, (file, ptr, expected, book) in PINS.items():
        path = '5etools-src/data/'+file
        row = at(verified.read(path), ptr)
        ref = party_edition.source_ref(path, ptr, {'source': book, 'name': name})
        if sha(encode(row)) != expected or ref['sha256'] != verified.document_hashes[path]:
            raise ValueError('unreviewed fleet source: '+name)
        rows[name] = dict(ref=ref, objectSha256=expected, row=row)
    return rows
