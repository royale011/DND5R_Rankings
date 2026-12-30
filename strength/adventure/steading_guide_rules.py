"""Read-only evidence for the physical D33 alternative (no qualified guide)."""
import json

from .live_pilot import ROOT, encode, sha

ATG = 'adventure/adventure-tftyp-atg.json'
PINS = {
    'patrons': (ATG, '/adventureData/0/data/1/entries/2', '9466e95d10ff99a7008fb17c46bd9f0964274cfb3ae2874019d483509743ff19'),
    'orders': (ATG, '/adventureData/0/data/1/entries/7/entries/12', '69ccb3d59a47cc77240588376dec634920da38b3c34d7c8a1202e43e5f6773c4'),
    'cells': (ATG, '/adventureData/0/data/1/entries/9/entries/3', 'a51d2eed70012beb77a22001585bc5a7afa7617b149dac5e3115e59e18a2f20e'),
    'rift-start': (ATG, '/adventureData/0/data/1/entries/10/entries/1', '95567b8684edc553146a7c760a4a3194a34df0733b920d60ba38dbb2aac80388'),
    'pit-and-cask': (ATG, '/adventureData/0/data/1/entries/9/entries/26', '3a273a601f7f8c46f9fd711c4b80da68cbe06e7445cfe91a99ed21840a407b36'),
    'Iron Spike': ('items.json', '/item/1177', 'f59890f33009f5e6511ec283c220bc28adf814f1efa4a68eba28b988cef4b27c'),
    'falling': ('trapshazards.json', '/hazard/22', 'e6b1728f7cf8f4a24d5c3893d521383d8378562fa99b52ab62f9c960e8154bb1'),
    'Dimension Door': ('spells/spells-xphb.json', '/spell/99', '15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a'),
    'teleportation': ('variantrules.json', '/variantrule/220', 'a95a2c24218c6bd5996edb75cbfb2d5c7054befef0b495ecd5184a39c6cb5927'),
}


def evidence():
    documents, out = {}, {}
    for key, (file, pointer, expected) in PINS.items():
        path = '5etools-src/data/' + file
        if path not in documents:
            raw = (ROOT / path).read_bytes()
            documents[path] = json.loads(raw), sha(raw)
        row, file_sha = documents[path]
        for step in pointer.split('/')[1:]:
            row = row[int(step)] if isinstance(row, list) else row[step]
        if sha(encode(row)) != expected:
            raise ValueError(f'unreviewed D33 access source: {path}#{pointer}')
        out[key] = dict(raw=row, ref=dict(path=path, pointer=pointer, visibility='public',
                                         sourceId=path+'#'+pointer, sha256=file_sha, objectSha256=expected))
    return out
