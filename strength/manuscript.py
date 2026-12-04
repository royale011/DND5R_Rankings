"""Combine attributable editorial judgements with archived author text, independently of strength."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote
import json
import os

from .editorial import Section
from .report import table
from .reviews.index import AXES


def source_list(ids, db, manuscript):
    by_file = {}
    for source_id in ids:
        row = db.execute('SELECT * FROM source_citation WHERE id=?', (source_id,)).fetchone()
        if not row:
            raise ValueError(('Missing cited rule object', source_id))
        file = row['locator'].split('#', 1)[0]
        title = row['title']
        by_file.setdefault(file, [])
        if title not in by_file[file]:
            by_file[file].append(title)
    links = []
    for file, titles in by_file.items():
        if file.startswith(('https://', 'http://')):
            dest = file
        else:
            dest = quote(os.path.relpath(Path(file), manuscript.parent).replace('\\', '/'), safe='/-._()')
        links.append('[' + '、'.join(titles).replace(']', '\\]') + '](' + dest + ')')
    return ' '.join(links)


def sections_for(doc, index, edits, *, require_complete=True):
    key = doc['identity']
    captured = list(index.execute('SELECT title,body,section_kind FROM section WHERE identity=? ORDER BY ordinal', (key,)))
    sections = [Section(r['title'], r['body'].strip()) for r in captured]
    old_rows = {r['axis']: dict(r) for r in index.execute(
        'SELECT * FROM design WHERE identity=? AND grade IS NOT NULL AND length(rationale)>0', (key,))}
    old = set(old_rows)
    additions = {r['axis']: r for r in edits.execute('SELECT * FROM design_addition WHERE identity=?', (key,))} if edits else {}
    if doc['shared_source']:
        old = set()
        sections = [Section('共用底盘的原有设计评语', s.body) if s.title.startswith('设计相关评分') else s for s in sections]
    if require_complete and set(AXES) - (old | additions.keys()):
        raise ValueError(('Missing independent design judgement', key, sorted(set(AXES) - old - additions.keys())))
    replacements = old & additions.keys()
    if replacements:
        from tools.audit_design_scores import DESIGN_RUBRIC_VERSIONS, validate_design_rank
        for axis in replacements:
            if not additions[axis]['review_kind'].startswith('invalid_legacy_design_scale'):
                raise ValueError(('Original design judgement must retain its authorship', key, axis))
            try:
                validate_design_rank(DESIGN_RUBRIC_VERSIONS[0], old_rows[axis]['grade'])
            except ValueError:
                continue
            raise ValueError(('Replaced an existing valid design judgement', key, axis))
    if not edits:
        return sections
    path = Path(doc['path'])
    for row in edits.execute('SELECT * FROM commentary WHERE identity=? ORDER BY section_kind', (key,)):
        sources = source_list(json.loads(row['source_ids']), edits, path)
        sections.append(Section(row['section_kind'], row['body'] + (' ' + sources if sources else '')))
    ids = []
    rows = []
    for axis in AXES:
        if axis in additions:
            r = additions[axis]
            rows.append((axis, r['grade'], r['rationale']))
            ids.extend(json.loads(r['source_ids']))
    docs = source_list(dict.fromkeys(ids), edits, path)
    content = '\n'.join(table(('项目', '评分', '具体理由'), rows))
    # A few historical manuscripts repeat an overall row, have a different section
    # title or have a three-axis table. Keep the original record and normalise
    # just their presentation using the authenticated, per-axis source entries.
    if old:
        from tools.audit_design_scores import parse_design_review_text
        text = '# 设计\n\n' + '\n\n'.join('## ' + s.title + '\n\n' + s.body for s in sections)
        try:
            parse_design_review_text(text)
        except ValueError:
            all_axes = set(old_rows) | set(additions)
            if require_complete and all_axes != set(AXES):
                raise ValueError(('Incomplete mixed-edition design table', key, sorted(all_axes)))
            original_titles = {r['title'] for r in captured if r['section_kind'] == 'design'}
            sections = [Section('原稿设计记录', s.body) if s.title in original_titles else s for s in sections]
            combined = []
            for axis in AXES:
                item = additions.get(axis, old_rows.get(axis))
                if item:
                    combined.append((axis, item['grade'], item['rationale']))
            notes = '保留原稿已有的逐项判断。'
            if additions:
                notes += '本轮按 design-rubric-v2.1 复核了' + '、'.join(a for a in AXES if a in additions) + '。'
            part = '\n'.join(table(('项目', '评分', '具体理由'), combined))
            sections.append(Section('设计相关评分', notes + '\n\n' + part + ('\n\n' + docs if docs else '')))
            return sections
    if not additions:
        return sections
    if old:
        sections.append(Section('补充设计判断', '以下项目按 design-rubric-v2.1 复核。\n\n' + content + '\n\n' + docs))
    else:
        sections.append(Section('设计相关评分', '<!-- design_rubric_version: design-rubric-v2.1 -->\n' + content + '\n\n' + docs))
    return sections
