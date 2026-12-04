"""Keep reusable explanations and references separate from numeric inputs and generated Markdown."""
from __future__ import annotations

import json
from pathlib import Path

from .storage import new_database


SCHEMA='''
CREATE TABLE note(
    id TEXT PRIMARY KEY, subject_key TEXT NOT NULL, min_level INTEGER NOT NULL, max_level INTEGER NOT NULL,
    topic TEXT NOT NULL, text TEXT NOT NULL, evidence_json TEXT NOT NULL, authoring_version TEXT NOT NULL,
    CHECK(min_level BETWEEN 1 AND 20 AND max_level BETWEEN min_level AND 20)
) WITHOUT ROWID;
CREATE INDEX note_subject ON note(subject_key,min_level,max_level);
'''


def build(output_dir:Path, notes_file:Path|None=None):
    source=notes_file or Path(__file__).with_name('review-notes.json')
    notes=json.loads(source.read_text('utf8'))
    with new_database(output_dir/'explanations.sqlite3',SCHEMA) as db:
        for n in notes:
            if not n.get('evidence') or not n.get('text','').strip():raise ValueError(('unattributed note',n.get('id')))
            db.execute('INSERT INTO note VALUES(?,?,?,?,?,?,?,?)',
                       (n['id'],n['subject'],n.get('min_level',1),n.get('max_level',20),n['topic'],n['text'],
                        json.dumps(n['evidence'],ensure_ascii=False,separators=(',',':')),n['version']))
    return {'notes':len(notes)}
