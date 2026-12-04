"""Replay a change of private subclass manuscript against the actual measured character and parent."""
from __future__ import annotations

from contextlib import closing

from .basis import unpack
from .storage import read_only


def resolve(folder, scenario, *, basis_file=None,limits_file=None):
    if scenario.scenes:
        raise ValueError(('Requires a private joint encounter replay', [s.id for s in scenario.scenes]))

    values = {}
    caps = {}
    with closing(read_only(folder / 'private.sqlite3')) as raw, closing(read_only(basis_file or folder / 'private-basis.sqlite3')) as basis, closing(read_only(limits_file or folder/'private.sqlite3')) as limits_db:
        subjects = {r['key']: r['class_name'] for r in raw.execute('SELECT key,class_name FROM subject')}
        requested = {}
        for change in scenario.resources:
            key = change.id.removeprefix('private:')
            if not change.id.startswith('private:') or key not in subjects:
                raise ValueError(('A matched private character or an executable new resource is required', change.id))
            if change.op == 'ban':
                requested[key] = None
            elif change.op == 'modify' and set(change.parameters) == {'replace_with_version'}:
                other = change.parameters['replace_with_version'].removeprefix('private:')
                if other not in subjects or subjects[other] != subjects[key]:
                    raise ValueError(('No matched same-class alternative', key, other))
                requested[key] = other
            else:
                raise ValueError(('New action or scene evidence is required', change.op, change.id))

        for key in requested:
            source = key
            visited = set()
            while source in requested and requested[source] != source:
                if source in visited:
                    raise ValueError(('Circular manuscript replacement', key))
                visited.add(source)
                source = requested[source]
            if source is None:
                points = basis.execute('SELECT level,team,parent_f64le FROM points WHERE subject=?', (key,))
                limits = limits_db.execute('SELECT tier,cap_start_score FROM parent_stage WHERE class_name=?', (subjects[key],))
            else:
                points = basis.execute('SELECT level,team,values_f64le FROM points WHERE subject=?', (source,))
                limits = limits_db.execute('SELECT tier,cap_start_score FROM stage WHERE subject=?', (source,))
            for lv, team, blob in points:
                values[key, lv, team] = unpack(blob)
            for stage, cap in limits:
                caps[key, stage] = cap
    return values, caps
