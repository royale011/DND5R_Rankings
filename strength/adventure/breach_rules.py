"""Public print coordinates for the bounded Silver Tapir scene. No book text in packet."""
import json
from .live_pilot import ROOT, HERE, sha, encode
from .module_loot_review import at
from .party_edition import require

COMMIT = '59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
CHAPTER = '/adventureData/0/data/14'
# Hash both reviewed file bytes and canonical object. No name-based fallback.
GROUPS = (
    ('adventure/adventure-jttrc.json', 'JttRC', 'e614b653dab812bb2d89a6b9bf193c6e25971d4662f4a2acfd3bb87f67de455e', CHAPTER, (
        ('chapter', '', 'e0388519fcaad54f87e3d24e660feecfe8cf3c206b4ae0c4588070f19c204726'),
        ('testimony', '/entries/7/entries/2/entries/2', '1b433b22103e1285d7b9d54426d8a165934c17bf4265947b2efced3f12fa486f'),
        ('route', '/entries/7/entries/3', 'a6e67d83a77d53d4214233ecdea2cfc4ca7aa75c97e399729ed60c5423668073'),
        ('road', '/entries/8', '7692fc56c3a45ff7b3555cd7a6dae9e5832b21ceec07c1d309cc4d7ea1a5ce46'),
        ('gift', '/entries/8/entries/3/entries/4', '9cb3a64d9dcac629e6139c89f3993bfe92ef38bc6c6d24a05d8f1274e7fde670'),
        ('exceptions', '/entries/8/entries/4', 'f8f1dbcede16d694fc4f12487f2444518f5a932da5d564e159c99979f264f7b5'),
        ('monastery', '/entries/9', '02723ee5e58b71ae67016e213e77b3de0a8c3372c9563e48230c72743175cfe0'),
        ('dance', '/entries/9/entries/6', '83528430306dc0fca4b659903f9ea863c07d0abcf926ec60c22ba3206418a08e'),
        ('D1', '/entries/10/entries/2/entries/2', '69c7098017ca4c0bdec4cd918c88cf95a209de756d45ab2a95df0b5869af4366'),
        ('order', '/entries/12/entries/4/entries/4', '91b3cfdcb7a4bb479cfbf8d228aec3b23d4893414a5d2683d66aa806222fdcd5'),
        ('ending', '/entries/11', '9074cfb3727970323ba7c6811eb8120cb8a8d82a9e38b26c08072b369e819c14'),
    )),
    ('items.json', None, '044746d2f531ff83174fe327c9a6592a132607e17f66a8a2a546a904f28d5155', '/item/', (
        ('hammock', '992', '9d18781eadc680ce7e5ef0c933da4e772189ba1d22e6734d2c6172756f320303'),
        ('well', '2541', 'c3b9674e3b18b946719191eb09d10ae2817e3856908bea8daf1a8b1df00ae105'),
    )),
    ('actions.json', 'XPHB', '691dc03cdf01d79d58d5881c134b1be01a668ced5f400828b9b39fd66941b5e5', '/action/', (
        ('magic', '28', '9392ba604cada46396e257a5921d2cbdfed1bde055d014cc9fcc4d4e2f2b6579'),
    )),
    ('bestiary/bestiary-mm.json', 'MM', '1de17a0363f1a74cf2f31fa4016677a72b102bd16e045680e46f40114eb0a5e8', '/monster/', (
        ('mage', '33', '841837e95d27412e34cdfb7d46dc11060b27419a7db1ff7d0e34bd7db7c45c07'),
        ('giant', '374', 'b751dd8eabe228c611d478c0bc595ff784ce187ab5870fe10642cea816e6a16e'),
        ('scout', '350', '0b2ecea3b39825f9372b46a8ec959bed7b3643d21e39e5fedc57c1fe6331e92f'),
    )),
    ('bestiary/bestiary-jttrc.json', 'JttRC', 'f766971419cdf9d3f8b89fef83a8737aa2237433ef4367a18a167ea88dc626d3', '/monster/', (
        ('whistler', '64', 'e99d56d236b4dc4185b4dc19d6ff84cfe2cb96de6c68928a5c12f8ce33ab19bc'),
    )),
)
PROJECT = {
    'docs/work-notes/tier-adventure-days/cards.md': '2ee810dc54c51d2399ade481a6b6ab59c3d666156f18c29c458325562f3c34f2',
    'strength/adventure/card_contracts.mjs': '8ef177b843319433c9ba6a93e0fb8f846a2d1c9c7f06d78562dbb0a401ad76d7',
    'strength/adventure/objectives.mjs': 'ad9dfbf7d4bf3e1ac97d71eaf17505e999392afa2362c9750c83f7103c21abcd',
}


def evidence():
    rules, profiles, docs = {}, {}, {}
    pins = [(key, book, relative, expected, prefix + suffix, digest)
            for relative, book, expected, prefix, rows in GROUPS for key, suffix, digest in rows]
    pins.extend(json.loads((HERE / 'breach_sources.json').read_bytes()))
    for key, book, relative, expected, pointer, digest in pins:
        path = '5etools-src/data/' + relative
        if path not in docs:
            raw = (ROOT / path).read_bytes()
            docs[path] = sha(raw), json.loads(raw)
        actual, doc = docs[path]
        require(actual == expected, 'changed source document: ' + path)
        obj = at(doc, pointer)
        require(sha(encode(obj)) == digest and key not in rules, 'changed source object: ' + key)
        source = obj.get('source', book)
        rules[key] = dict(objectSha256=digest, ref=dict(path=path, pointer=pointer, sha256=expected,
            sourceId=f'{source}:{path}#{pointer}', visibility='public', name=obj['name']))
        if pointer.startswith('/monster/'):
            ac = obj['ac'][0]
            profiles[key] = dict(hp=obj['hp']['average'], ac=ac if isinstance(ac, int) else ac['ac'],
                                 speed=obj['speed']['walk'])
    for path, digest in PROJECT.items():
        require(sha((ROOT / path).read_bytes()) == digest, 'review changed criteria: ' + path)
    return dict(reviewedCommit=COMMIT, rules=rules, profiles=profiles, project=PROJECT)
