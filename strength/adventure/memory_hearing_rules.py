"""Exact printed objects consulted by the 2C child edition."""
import json

from .live_pilot import ROOT, encode, sha
from .memory_edition import BOOK

CARD = 'docs/work-notes/tier-adventure-days/cards.md'
CH = '/adventureData/0/data/6'
RULES = '5etools-src/data/variantrules.json'
MM = '5etools-src/data/bestiary/bestiary-mm.json'
PINS = {
    'background': (BOOK, CH+'/entries/2', '0f33cf476c83820e3af009957ec794e8e1ea0fc3e31e71a3b4be92425ca66e00'),
    'briefing': (BOOK, CH+'/entries/4/entries/6', '32fbbbd68256d578944ab3afe6f128f1a9b97822aa9a9a01ec6afabd4cdd0d48'),
    'tiger': (BOOK, CH+'/entries/5/entries/2', '166b4d843186b3ad713abb1242d4f1a554e8e93f0459f7530b8c3e1803f3f3b0'),
    'attack': (BOOK, CH+'/entries/5/entries/2/entries/4', '436709aecef12c9c15889062dec1e2ac153803e04eb930825b22c6ac8b3a6186'),
    'shrine': (BOOK, CH+'/entries/5/entries/2/entries/5', '3131e8d625c6925c8bfb9c1e48c8fabf074025644b13ea279b8c022f220ed14a'),
    'tea': (BOOK, CH+'/entries/5/entries/3/entries/1', '47f651b708d803ee064e3c1ea68865ade6498357f14c8d91bf4ffbadd8c39da3'),
    'baduk': (BOOK, CH+'/entries/5/entries/3/entries/2', '0e7e37565e9760cb7db12e0896c6bebdade6b207065d596c5f049acbcc658963'),
    'nobles': (BOOK, CH+'/entries/5/entries/3/entries/3', 'e5eaf115a4d16f23b3d420a052da70dee89897e50c1f03c6eac3cf3c73a5bd57'),
    'cup': (BOOK, CH+'/entries/5/entries/3/entries/4', '75e4fd7de64f5a8e50812037a47cc80896f9b70cfe953a5aadd942d342297ec5'),
    'estate': (BOOK, CH+'/entries/5/entries/5', '897b856f1384a23e43c6a31959bedd74b2e67c49c96cc21b506d9d8668825a20'),
    'research': (BOOK, CH+'/entries/6', '9ea8b9606610c8e074e358bd24d874bcaf6fd6ee53f35a4c19c8aba57489aa48'),
    'park': (BOOK, CH+'/entries/7', 'c4d0f471bd6c3f48d513afbae619fbc99130f6cf8d9094b28bf6fdb7eb7dbd4d'),
    'pledge': (BOOK, CH+'/entries/7/entries/5/entries/5/entries/1', '6975b723cd1b8d8209156379dbddad5d67f50805666ee8a3fbbfd9326a2e72d8'),
    'three': (BOOK, CH+'/entries/7/entries/5/entries/5/entries/2', 'dc75dc6b5aaf78b71d4dea70d54493704ae8630e06d0c74c144d1aa26cde16c3'),
    'conclusion': (BOOK, CH+'/entries/8', 'cc337e49f8892f175f6cec2d50251b38fcd8a04827a00c41dfbb939c6d84be24'),
    'Sending': ('5etools-src/data/spells/spells-xphb.json', '/spell/300', '159b5c0c60f6b20be9cdb0e59b5af99799f809b0c1eddaf52fe2d7fde2dbf59e'),
    'Ring of Mind Shielding': ('5etools-src/data/items.json', '/item/1857', '5d3544b136f0e2d18112a88702480842385b83abd7ee85d6fbf6fa64dab468e8'),
    'Guard': (MM, '/monster/211', 'cfdba3087eb46f902670ce855226554faaefd3bd3658c9a744ad413c5c5637a7'),
    'Noble': (MM, '/monster/289', 'b3b0e81031bdc29d84f510683a937c6e89fa55673cf77793cefde15d191d5f11'),
    'Long Rest': (RULES, '/variantrule/147', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    'Short Rest': (RULES, '/variantrule/195', '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
    'Ability Check': (RULES, '/variantrule/0', 'c3700d651673f668a72541710b7c549cf33957329396f96d7873888a28a96f7e'),
    'Advantage': (RULES, '/variantrule/5', '064d813a16d5e6588380c6da4f19927c041676682b925aeb1152bff531f6c813'),
    'One Spell with a Spell Slot per Turn': ('5etools-src/data/book/book-xphb.json', '/bookData/0/data/7/entries/3/entries/4/entries/1',
                                           'b79ea9119c79f1287ca850bf353d285d89e26366169176c06e59c8956e9f9ba7'),
}


def sources():
    out = {}
    cache = {}
    for key, (path, pointer, expected) in PINS.items():
        if path not in cache:
            raw = (ROOT/path).read_bytes()
            cache[path] = json.loads(raw), sha(raw)
        row, file_hash = cache[path]
        for field in pointer.split('/')[1:]:
            row = row[int(field)] if isinstance(row, list) else row[field]
        if sha(encode(row)) != expected:
            raise ValueError('unreviewed 2C source: '+key)
        out[key] = dict(path=path, pointer=pointer, sha256=file_hash, rowSha256=expected, sourceId=path+'#'+pointer)
        if key in ('Guard', 'Noble'):
            out[key]['wisdomModifier'] = (row['wis']-10)//2
    raw = (ROOT/CARD).read_bytes()
    start, end = (raw.index(x) for x in (b'### 2C', b'### 2D'))
    digest = sha(raw[start:end])
    if digest != 'c8e5d22f03988c723965a7e26831e289b9b46ac8697927bf82067a23eb27e275':
        raise ValueError('unreviewed 2C schedule')
    out['card'] = dict(path=CARD, sourceId=CARD+'#L92', sha256=sha(raw), rowSha256=digest)
    return out
