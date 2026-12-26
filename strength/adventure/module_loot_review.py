"""Validate reviewed module supply candidates against committed public sources.

This produces evidence, never inventory, encounter probabilities, or ratings.
The catalogue is a human source review. Hash validation does not substitute for
that review and does not turn a printed acquisition example into an exclusive
runtime route.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = 'docs/work-notes/adventure-policy-evidence/module-loot-reviewed.json'
TERMS = re.compile(r'spell\s*books?|spell\s*scrolls?|scrolls?\s+(?:of|containing)|grimoire|copy.{0,50}spell|spells?.{0,50}cop(?:y|ied)', re.I)
BARE = re.compile(r'\bscrolls?\b', re.I)
TABLE = re.compile(r'Magic Item Table [A-I]\b|Treasure Hoard: Challenge|(?:Relics|Implements|Arcana) tables', re.I)
HEX = re.compile(r'[0-9a-f]{64}')


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def child(pointer: str, key) -> str:
    return pointer + '/' + str(key).replace('~', '~0').replace('/', '~1')


def at(document, pointer: str):
    if not isinstance(pointer, str) or not pointer.startswith('/'):
        raise ValueError('absolute JSON pointer required')
    value = document
    for part in pointer.split('/')[1:]:
        part = part.replace('~1', '/').replace('~0', '~')
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


class Sources:
    """Only committed, in-bound public 5etools source blobs may be read."""

    def __init__(self, root: Path, commit: str):
        self.root = root.resolve()
        self.source = (self.root / '5etools-src').resolve()
        if not self.source.is_relative_to(self.root):
            raise ValueError('source directory escapes project boundary')
        fields = subprocess.check_output(
            ['git', 'ls-tree', 'HEAD', '5etools-src'], cwd=self.root, text=True).split()
        if len(fields) != 4 or fields[:2] != ['160000', 'commit'] or fields[2] != commit:
            raise ValueError('project public source gitlink differs from review')
        actual = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=self.source, text=True).strip()
        if actual != commit:
            raise ValueError('source HEAD differs from project gitlink')
        self.commit = commit
        self.documents = {}
        self.document_hashes = {}

    def read(self, relative: str):
        parts = PurePosixPath(relative).parts
        if (len(parts) < 3 or parts[:2] != ('5etools-src', 'data')
                or any(p in ('.', '..') for p in parts) or '\\' in relative):
            raise ValueError('not an in-bound public data path')
        target = (self.root / relative).resolve()
        if not target.is_relative_to(self.source):
            raise ValueError('source file escapes public source boundary')
        if relative not in self.documents:
            raw = target.read_bytes()
            tracked = subprocess.check_output(
                ['git', 'show', self.commit + ':' + '/'.join(parts[1:])], cwd=self.source)
            if raw != tracked:
                raise ValueError('uncommitted public source: ' + relative)
            self.documents[relative] = json.loads(raw)
            self.document_hashes[relative] = sha(raw)
        return self.documents[relative]


def discover_texts(document, chapter: int) -> tuple[dict, set]:
    """Recompute the old lexical blocks and every additional bare-scroll text."""
    start = f'/adventureData/0/data/{chapter}'
    blocks, bare = {}, set()

    def visit(obj, pointer, nearest):
        if isinstance(obj, dict):
            if obj.get('name'):
                nearest = pointer
            for key, value in obj.items():
                visit(value, child(pointer, key), nearest)
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                visit(value, child(pointer, i), nearest)
        elif isinstance(obj, str):
            if TERMS.search(obj):
                blocks.setdefault(nearest, set()).add(pointer)
            elif BARE.search(obj):
                bare.add(pointer)

    visit(at(document, start), start, start)
    return blocks, bare


def discover_table_refs(document, chapter: int) -> list[dict]:
    """Keep explicit table references; do not confuse 'scroll' with 'roll'.

    The selected chapter and the module's first introduction are both searched.
    This is still discovery, not a claim to have simulated every table result or
    reconstructed all prior chapters.
    """
    found = []

    def visit(obj, pointer):
        if isinstance(obj, dict):
            for key, value in obj.items():
                visit(value, child(pointer, key))
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                visit(value, child(pointer, i))
        elif isinstance(obj, str) and TABLE.search(obj):
            found.append({'pointer': pointer, 'text': obj, 'objectSha256': sha(encoded(obj))})

    for number in dict.fromkeys([0, chapter]):
        ptr = f'/adventureData/0/data/{number}'
        visit(at(document, ptr), ptr)
    return found


def _all_refs(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == 'sourceRefs':
                if not isinstance(value, list):
                    raise ValueError('sourceRefs must be an array')
                yield from value
            else:
                yield from _all_refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from _all_refs(value)


def validate_structure(catalogue: dict) -> None:
    if (catalogue.get('schema') != 1 or catalogue.get('executionBound') is not False
            or catalogue.get('rankingEligible') is not False):
        raise ValueError('only source evidence is supported')
    policy = catalogue['reviewPolicy']
    if (policy['defaultInventory'] is not None or policy['acquisitionProbability'] is not None
            or policy['printedRoutesAreNotExclusive'] is not True):
        raise ValueError('review cannot invent inventory, probabilities, or exclusive routes')
    records = catalogue['records']
    ids = [r['id'] for r in records]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate record identity')
    by_id = {r['id']: r for r in records}
    for record in records:
        if (record.get('acquired') is not None or record.get('executionBound') is not False
                or record.get('rankingEligible') is not False):
            raise ValueError('candidate is not a grant or rating')
        if not record['sourceRefs'] or not record['printedAcquisitionConditions']:
            raise ValueError('candidate needs source and acquisition review')
        alias = record.get('quantityAccountedBy')
        if alias is not None:
            if alias not in by_id or alias == record['id'] or record['objects']:
                raise ValueError('quantity alias cannot create new physical stock')
            seen = {record['id']}
            while alias is not None:
                if alias in seen or alias not in by_id:
                    raise ValueError('cyclic or missing quantity account')
                seen.add(alias)
                alias = by_id[alias].get('quantityAccountedBy')
        for item in record['objects']:
            count = item.get('physicalCount')
            if count is not None and (type(count) is not int or count < 1):
                raise ValueError('physical count is positive integral or unknown, never fabricated zero')
        for related in record.get('relatedRecords', []):
            if related not in by_id:
                raise ValueError('missing related record')
    for record in catalogue['openingResourceReview']:
        if record.get('acquired') is not None or record.get('priorInventoryStatus') != 'not-reconstructed':
            raise ValueError('unreconstructed history is not granted or absent inventory')
    for key in _all_refs({k:v for k,v in catalogue.items() if k != 'sourceRefs'}):
        if key not in catalogue['sourceRefs']:
            raise ValueError('unknown source reference: ' + str(key))
    for row in catalogue['lexicalCoverage'] + catalogue['bareTextCoverage']:
        if row['recordId'] not in by_id:
            raise ValueError('unreviewed discovery record')


def review(root: Path, catalogue: dict) -> dict:
    validate_structure(catalogue)
    root = root.resolve()
    cards_path = catalogue['cards']['path']
    if cards_path != 'docs/work-notes/tier-adventure-days/cards.json':
        raise ValueError('unexpected project cards path')
    cards_raw = (root / cards_path).read_bytes()
    if sha(cards_raw) != catalogue['cards']['sha256']:
        raise ValueError('review belongs to different cards')
    source = Sources(root, catalogue['sourceCommit'])
    refs = catalogue['sourceRefs']
    for key, ref in refs.items():
        if key != ref['path'] + '#' + ref['pointer']:
            raise ValueError('source reference key mismatch')
        for field in ('documentSha256', 'objectSha256'):
            if not HEX.fullmatch(ref[field]):
                raise ValueError('invalid source fingerprint')
        document = source.read(ref['path'])
        if source.document_hashes[ref['path']] != ref['documentSha256']:
            raise ValueError('source document fingerprint mismatch: ' + key)
        if sha(encoded(at(document, ref['pointer']))) != ref['objectSha256']:
            raise ValueError('source object fingerprint mismatch: ' + key)
    expected_cases = []
    for card in json.loads(cards_raw)['cards']:
        for stage in card.get('levels') or [None]:
            expected_cases.append((str(card['tier']) + card['id'], stage['level'] if stage else None,
                                   card['book'], stage['chapter'] if stage else card['chapter'],
                                   stage['section'] if stage else card['section']))
    cases = catalogue['caseScopes']
    actual_cases = [(c['card'], c['characterLevel'], c['book'], c['chapter'], c['anchor']) for c in cases]
    if actual_cases != expected_cases:
        raise ValueError('case scope differs from cards')
    opening_cases = [(c['card'], c['characterLevel']) for c in catalogue['openingResourceReview']]
    if len(set(opening_cases)) != len(opening_cases) or set(opening_cases) != {c[:2] for c in expected_cases}:
        raise ValueError('missing/duplicate opening review')
    lexical = catalogue['lexicalCoverage']
    declared = {}
    for c in lexical:
        ref = refs[c['sourceRef']]
        key = (c['card'], c['characterLevel'], ref['path'], ref['pointer'])
        if key in declared:
            raise ValueError('duplicate lexical coverage')
        declared[key] = {refs[r]['pointer'] for r in c['textRefs']}
    found, bare_found, table_refs = {}, set(), []
    for case in cases:
        document = source.read(case['sourcePath'])
        for anchor in case['anchorRefs']:
            obj = at(document, anchor['pointer'])
            if obj.get('name') != case['anchor'] or sha(encoded(obj)) != anchor['objectSha256']:
                raise ValueError('case anchor changed')
        blocks, bare = discover_texts(document, case['chapter'])
        for pointer, texts in blocks.items():
            found[(case['card'], case['characterLevel'], case['sourcePath'], pointer)] = texts
        bare_found.update(case['sourcePath'] + '#' + p for p in bare)
        for row in discover_table_refs(document, case['chapter']):
            table_refs.append({'card': case['card'], 'characterLevel': case['characterLevel'],
                               'path': case['sourcePath'], **row})
    if found != declared:
        raise ValueError('lexical coverage changed or incomplete')
    declared_bare = [r['textRef'] for r in catalogue['bareTextCoverage']]
    if len(set(declared_bare)) != len(declared_bare) or set(declared_bare) != bare_found:
        raise ValueError('bare-scroll text coverage changed or incomplete')
    # Keep the review catalogue intact. The receipt adds validation metadata;
    # it does not create item instances or silently promote candidates.
    return {'schema': 1, 'scope': 'validated-module-supply-evidence',
            'executionBound': False, 'rankingEligible': False,
            'catalogueSha256': sha(encoded(catalogue)),
            'producerSha256': sha(Path(__file__).read_bytes()),
            'projectHead': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
            'sourceCommit': source.commit,
            'counts': {'cards': len({c['card'] for c in cases}), 'cases': len(cases),
                       'lexicalBlocks': len(found), 'bareTexts': len(bare_found),
                       'records': len(catalogue['records']), 'openingReviews': len(opening_cases),
                       'sourceObjects': len(refs), 'sourceDocuments': len(source.documents)},
            'tableReferenceDiscovery': table_refs,
            'limitations': catalogue['unbound']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--catalogue', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    catalogue_path = args.catalogue or args.root / CATALOGUE
    result = review(args.root, json.loads(catalogue_path.read_text(encoding='utf-8')))
    output = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.out:
        args.out.write_text(output, encoding='utf-8')
    else:
        print(output, end='')
