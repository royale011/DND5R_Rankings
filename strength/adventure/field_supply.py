"""Exact evidence for the field desk's optional civil fragments."""
import json

from .live_pilot import ROOT, encode, sha
from .module_loot_review import at

PINS = (
    ('tribute', 'DIP', 'adventure/adventure-dip.json', '/adventureData/0/data/13/entries/1/entries/3',
     '5809395f397d4b7da845333500e0847c0987b4cd331c4b967a549479a6b507f5'),
    ('adabra-note', 'DIP', 'adventure/adventure-dip.json', '/adventureData/0/data/13/entries/1/entries/5/entries/0',
     'a2127d35f7b89c581cee9fb54641b2aae482b6d2f53197d5a30828f537bebba0'),
    ('harbin', 'DIP', 'adventure/adventure-dip.json', '/adventureData/0/data/0/entries/6/entries/5/entries/1',
     '9820d50048a9774a89cee417016dd9122a65a76df5dfafab6cc7bb050911f085'),
    ('rubble', 'DIP', 'adventure/adventure-dip.json', '/adventureData/0/data/5/entries/2/entries/3/entries/12',
     'eff8db265a1dd75bb5da2597c223797753e28ade745d79507627013cbc638ec1'),
    ('manticore-stat', 'MM', 'bestiary/bestiary-mm.json', '/monster/264',
     'd9f43d30d3aa4ac79fe008f30f8aa35c1ece4acf55f2ed47c479a17029f63580'),
    ('sentinel', 'CM', 'adventure/adventure-cm.json', '/adventureData/0/data/17/entries/6/entries/6/entries/3',
     '5b1de9e6a267cf1a34fbb9909fef368bc3b57c07e5ae630951fffc22f5d80e98'),
    ('sentinel-clue', 'CM', 'adventure/adventure-cm.json', '/adventureData/0/data/17/entries/8/entries/9/entries/7/entries/1',
     'fc6dc57adf086ea80f0c9ea92ccd2a8afcf97e15d82a7e1a8383ab0655517d21'),
    ('sentinel-stat', 'CM', 'bestiary/bestiary-cm.json', '/monster/31',
     '929e7bd5b43364becd5b74ff34c7d61137bfcc86f847b320e86d72fe0f802cf6'),
    ('minchar-release', 'ICC', 'adventure/adventure-icc.json', '/adventureData/0/data/3/entries/4/entries/2/entries/4/entries/4/entries/0',
     'ee12119760516a1a354db82cc9640a1e6e459316b1bf54f3ad938db7889c0f33'),
    ('imprisonment', 'XPHB', 'spells/spells-xphb.json', '/spell/196',
     'a9585ff361503034a986fe766da180e381d9001d72990915c583d0acae61eb06'),
    ('influence', 'XPHB', 'actions.json', '/action/27',
     '46c1d269efb45157c49374b936109d538109a97bcf92619366ee2b2cb5bae033'),
    ('social-interaction', 'XPHB', 'book/book-xphb.json', '/bookData/0/data/1/entries/14',
     '3a27db18a2a453498c3b83a35eaeba0c2564e746beb6bfa1f932b14ad60d75c3'),
    ('coins', 'XPHB', 'book/book-xphb.json', '/bookData/0/data/6/entries/2',
     'd794c5d0f3090e05202dd7296f1de690313f671870f525a414a8d840b8960fa3'),
    ('object-interaction', 'XPHB', 'book/book-xphb.json', '/bookData/0/data/1/entries/15/entries/4',
     'a8b1a033cbc35b29334cf230962d82e99bcad10856b62e3c1c174cc3ae940ec3'),
    ('movement', 'XPHB', 'book/book-xphb.json', '/bookData/0/data/1/entries/16/entries/3',
     'b0799c41b6b10736715e93e7bbb64fee5eaddeb027c5e9589b357886613f26b1'),
    ('exhaustion', 'XPHB', 'conditionsdiseases.json', '/condition/7',
     '8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
)


def evidence():
    documents, rules = {}, {}
    for key, source, file, pointer, expected in PINS:
        path = '5etools-src/data/' + file
        if path not in documents:
            raw = (ROOT/path).read_bytes()
            documents[path] = (json.loads(raw), sha(raw))
        doc, doc_sha = documents[path]
        if sha(encode(at(doc, pointer))) != expected:
            raise ValueError('changed field supply evidence: ' + key)
        rules[key] = dict(source=source, path=path, pointer=pointer,
                          documentSha256=doc_sha, objectSha256=expected)
    return rules
