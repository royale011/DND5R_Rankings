"""Public sources reviewed for the 1C watch binding; byte-independent object pins."""
from __future__ import annotations

import json

from .museum_edition import BOOK, ROOT, canonical, digest

CH = '/adventureData/0/data/1/entries/'
SEC = CH + '6/entries/4/entries/'
ROOM = CH + '7/entries/2/entries/'
RULES = {
    'receiving': (BOOK, CH + '5/entries/5/entries/5', '5f405c8fb1a8760fe36549a2fa3fd0815cc4627aac5721f854d774c3031e69ef'),
    'wards': (BOOK, SEC + '5/entries/1', '85671288d15deb73f597960647fcf519f9a5708c8f5c1433fc2a6fb4c6d87334'),
    'guards': (BOOK, SEC + '5/entries/4', '6a327b8dfd0b49266eb94c1e05e59047407a4b53c42929a56ce7d2d1f1b7212e'),
    'stations': (BOOK, SEC + '6', '75e8350bc19a88660ba331e0864e2f2ac16b08749b87f7dc2a7ab466ea1b83f5'),
    'pass': (BOOK, SEC + '7', '585607e147a26c78e689a2f094c3aeaddfed8730f047f284dc33128f11a8c113'),
    'glass': (BOOK, ROOM + '10/entries/3', 'f97eabdd8ee24c6f560e2b149eb7dfe70677410e416798f936587f197c787a16'),
    'wingWard': (BOOK, ROOM + '13/entries/3', 'a6a8e22f6c10c176b1a32024c6b2f0b095fa69ab281470efa7d7c4650c27cc53'),
    'lock': (BOOK, ROOM + '14/entries/4', '557f8b65c0c2f0724ebda237c0cf7b3c1cde3f93ca660d3ed6d84ab30fa31508'),
    'box': (BOOK, CH + '8', '41d60ac2f67b48d6ad4d3b592ae284cbf7c4dc48a618327a78267be0c08eda7a'),
    'pulse': (BOOK, CH + '9', '53d96bc571ddbfd7a58441ce12bf5a48e5e9f2f90ad033f0b91e004aa3eebe17'),
    'guard': ('5etools-src/data/bestiary/bestiary-mm.json', '/monster/211', 'cfdba3087eb46f902670ce855226554faaefd3bd3658c9a744ad413c5c5637a7'),
    'alarm': ('5etools-src/data/spells/spells-phb.json', '/spell/2', '8c7741dcc85f8951f431dba41f70053f18580e975d179e1d3cdaf5d6dee71154'),
    'passive': ('5etools-src/data/book/book-xphb.json', '/bookData/0/data/2/entries/3/entries/7/entries/2/entries/3', '22609ae80fd7db4c07cb8ae5811f9a0dac837f07e2a6ed494b1d28749d91eb22'),
}


def sources():
    docs = {}
    out = {}
    for name, (path, pointer, expected) in RULES.items():
        if path not in docs:
            raw = (ROOT / path).read_bytes()
            docs[path] = (json.loads(raw), digest(raw))
        row, file_sha = docs[path]
        for token in pointer[1:].split('/'):
            row = row[int(token)] if isinstance(row, list) else row[token]
        if digest(canonical(row)) != expected:
            raise ValueError(f'unreviewed museum rule: {path}#{pointer}')
        out[name] = dict(ref=f'{path}#{pointer}', sha256=expected, documentSha256=file_sha,
                         **({'passive': row['passive'], 'speed': row['speed']['walk']} if name == 'guard' else {}))
    return out
