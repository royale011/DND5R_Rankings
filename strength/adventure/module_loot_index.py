"""Locate spell-text candidates in the selected adventure chapters.

This is source discovery, not a loot grant, absence proof, probability, or score.
Prior campaign history and anthology boundaries require separate source review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CARD_PATH = 'docs/work-notes/tier-adventure-days/cards.json'
TERMS = r'spell\s*books?|spell\s*scrolls?|scrolls?\s+(?:of|containing)|grimoire|copy.{0,50}spell|spells?.{0,50}cop(?:y|ied)'
MATCH = re.compile(TERMS, re.IGNORECASE)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encoded(row) -> bytes:
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def pointer_child(parent: str, name) -> str:
    return parent + '/' + str(name).replace('~', '~0').replace('/', '~1')


def discover(root: Path) -> dict:
    root = root.resolve()
    cards_raw = (root / CARD_PATH).read_bytes()
    card_data = json.loads(cards_raw)
    gitlink = subprocess.check_output(['git', 'ls-tree', 'HEAD', '5etools-src'], cwd=root, text=True).split()
    if len(gitlink) != 4 or gitlink[:2] != ['160000', 'commit']:
        raise ValueError('expected the project-owned public rules submodule')
    source_commit = gitlink[2]
    source = root / '5etools-src'
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip() != source_commit:
        raise ValueError('source submodule does not match the project gitlink')
    documents = {}
    cases = []
    for card in card_data['cards']:
        stages = card.get('levels') or [None]
        for stage in stages:
            book = card['book']
            chapter_id = stage['chapter'] if stage else card['chapter']
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', book) or type(chapter_id) is not int or chapter_id < 0:
                raise ValueError('invalid source book/chapter identity')
            if stage and (type(stage['level']) is not int or not 1 <= stage['level'] <= 20):
                raise ValueError('invalid character-level branch')
            anchor = stage['section'] if stage else card['section']
            name = f'data/adventure/adventure-{book}.json'
            if name not in documents:
                raw = (source / name).read_bytes()
                tracked = subprocess.check_output(['git', 'show', source_commit + ':' + name], cwd=source)
                if raw != tracked:
                    raise ValueError('uncommitted source document: ' + name)
                documents[name] = (json.loads(raw), sha(raw))
            document, fingerprint = documents[name]
            chapter = document['adventureData'][0]['data'][chapter_id]
            chapter_pointer = f'/adventureData/0/data/{chapter_id}'
            found, anchors = {}, []

            def visit(obj, pointer, ancestors, nearest):
                if isinstance(obj, dict):
                    if obj.get('name'):
                        ancestors = ancestors + [obj['name']]
                        nearest = (pointer, obj)
                    if obj.get('name') == anchor:
                        anchors.append({'pointer': pointer, 'ancestors': ancestors, 'objectSha256': sha(encoded(obj))})
                    for key, value in obj.items():
                        visit(value, pointer_child(pointer, key), ancestors, nearest)
                elif isinstance(obj, list):
                    for index, value in enumerate(obj):
                        visit(value, pointer_child(pointer, index), ancestors, nearest)
                elif isinstance(obj, str) and MATCH.search(obj):
                    block_pointer, block = nearest
                    row = found.setdefault(block_pointer, {
                        'pointer': block_pointer, 'ancestors': ancestors,
                        'objectSha256': sha(encoded(block)), 'textPointers': [],
                        'status': 'unreviewed lexical candidate', 'acquired': None})
                    row['textPointers'].append(pointer)

            visit(chapter, chapter_pointer, [], (chapter_pointer, chapter))
            if not anchors:
                raise ValueError(f'card anchor not located: {book}/{chapter_id}/{anchor}')
            cases.append({'card': str(card['tier']) + card['id'], 'characterLevel': stage['level'] if stage else None,
                          'book': book, 'sourceCommit': source_commit, 'sourcePath': '5etools-src/' + name,
                          'documentSha256': fingerprint, 'chapter': chapter_id, 'chapterName': chapter.get('name'),
                          'anchor': anchor, 'anchorRefs': anchors, 'candidates': list(found.values())})
    return {'schema': 1, 'producerSha256': sha(Path(__file__).read_bytes()), 'scope': 'source-discovery-only', 'executionBound': False, 'rankingEligible': False,
            'cards': {'path': CARD_PATH, 'sha256': sha(cards_raw), 'version': card_data['version']},
            'searchTerms': TERMS, 'cases': cases,
            'limitations': [
                'Matching text is not an item, a grant, a reachable route, or a supply probability.',
                'Zero matches do not prove that no spell texts can be acquired.',
                'Selected chapters may contain later rooms, mutually exclusive towns, or other stories; source membership does not imply availability before the task.',
                'Global introductions, initial equipment, earlier campaign acquisitions, merchants, exchanges, and special sources require separate review.',
                'Do not automatically carry earlier anthology adventures into this party history.',
                'Review actual item identity, legal custody, readable content, timing, copying costs and subsequent preparation before execution.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    report = discover(args.root)
    data = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.out:
        args.out.write_text(data, encoding='utf-8')
    else:
        print(data, end='')
