"""Exact public-print evidence added only to the controlled 6.1 child."""
S = 'spells/spells-xphb.json'
L = 'spells/sources.json'
I = 'items.json'

PINS = {
    'Speak with Dead': (S, '/spell/318', '6403ebdb1f895dd5d079304d184e50f99fec688026fdc765b8fb7e813d3864d8'),
    'Clairvoyance': (S, '/spell/51', '21f38fcde934a29c81ff2c287ed013d684a980f9c49839f960b6abefff502e85'),
    'Arcane Eye': (S, '/spell/12', 'f57bccc454839cd906777ad7796f16adc4000d49a6b47fff095d1473674af787'),
    'witness list: Speak with Dead': (L, '/XPHB/Speak with Dead', '6f5e2ade4225487aae39878d3f82f113dad22f44e0345cd6610d030135d53851'),
    'witness list: Clairvoyance': (L, '/XPHB/Clairvoyance', '10569cdd92f29aa7eb4219fa9537802dcdaded006807397f7567fb5e678b2ba3'),
    'witness list: Arcane Eye': (L, '/XPHB/Arcane Eye', '1a43551c5e2e57b4483ad9af95f09d7245ab0f0cdff45d97a81fd69128174636'),
    'Spell Scroll (Level 3)': (I, '/item/2196', '931ddae7ef75898b3807c4da41b165c9972cf1a321dbe3ccaaf00083051aa3ee'),
    'Spell Scroll (Level 4)': (I, '/item/2197', '3b51e360ceb7aaf919ed626bd4e0155be7569c939e47ff54bcdc4e26f35818ec'),
    'witness Influence': ('actions.json', '/action/27', '46c1d269efb45157c49374b936109d538109a97bcf92619366ee2b2cb5bae033'),
    'witness Magic': ('actions.json', '/action/28', '9392ba604cada46396e257a5921d2cbdfed1bde055d014cc9fcc4d4e2f2b6579'),
    'witness spell components': ('book/book-xphb.json', '/bookData/0/data/7/entries/3/entries/6', '81bb378336a9b1c43a42d1772ef457958b9ac7e201b342634fb38c82e6d3675f'),
    'witness Bonus Action': ('variantrules.json', '/variantrule/18', 'c40025849efcc382dfa7759ece59fa93015c3dffadf19b10599f105e92d38759'),
    'witness Darkvision': ('senses.json', '/sense/3', '50a71623c8a3fe75e4400888787656a41bd905915999e52e0b8c8b85e107e55a'),
    'witness Divine Intervention': ('class/class-cleric.json', '/classFeature/39', '81475432e6f87cfffaf98869c590aadaf01f4d8d12fd40c5d6b2a0e43f4a8c3d'),
    'witness Whispers of the Grave': ('optionalfeatures.json', '/optionalfeature/230', 'e3d9a34b2cf8d24aa9107c74f0b01dd47e95f0164b3940df4c31141dcf7d0851'),
    'witness Visions of Distant Realms': ('optionalfeatures.json', '/optionalfeature/224', 'df49070cf6b2c5926382d22b01249dc26c93278324b03ecc35721417aff070da'),
}
