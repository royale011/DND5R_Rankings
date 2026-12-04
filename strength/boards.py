"""Project class and ecosystem leaderboards from the same edition as each individual review."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
import hashlib
import json
import os

from .policy import Policy
from .release import SCORE_FILES, hydrate
from .report import CORE, grades, shown, stage_reason, table, task_contributions
from .scope import public_keys
from .scoring import Scores
from .storage import ROOT, atomic_bytes, checksum, read_only, write_json


START = '<!-- strength_leaderboards:start -->'
END = '<!-- strength_leaderboards:end -->'
MAIN = '分阶段子职排行榜'
EXPANDED = 'UA/合作方/第三方子职分阶段排行榜'
FIRST_PARTY = {'wotc_official', 'wotc_official_digital'}


class Boards:
    def __init__(self, folder, matrix, results, bands, *, build_data=None,assessments=None):
        self.folder = folder
        self.bands = bands
        if assessments is None:
            from .formal_assessments import notes
            assessments=notes()
        self.assessments=assessments
        self.policy = Policy()
        self.named = {}
        self.stages = {}
        self.all_results = {}
        self.source = {}
        self.reasons = {}
        self.classes = defaultdict(list)
        eligible = public_keys(folder)
        with closing(read_only(folder / 'review-index.sqlite3')) as db:
            self.docs = {r['identity']: dict(r) for r in db.execute('SELECT * FROM document')}
        for k,row in self.docs.items():
            note=self.assessments.get(k,{})
            if 'title' in note:row['title']=note['title']
            if 'path' in note:
                path=Path(note['path'])
                if path.parent!=Path(row['path']).parent or path.suffix!='.md':raise ValueError(('incorrect review path override',k,path))
                row['path']=path.as_posix()
        sources = [(matrix, results)]
        if build_data is not None:
            sources.append(build_data)
        for bank, scores in sources:
            with closing(read_only(bank.path)) as db:
                labels = dict(db.execute('SELECT term_id,label FROM term_description'))
            for (key, tier), result in scores.items():
                sub = result.subject
                if sub.shelf != 'same' or (sub.kind != 'build' and sub.identity_key not in eligible):
                    continue
                row = self.docs[sub.identity_key]
                self.named[key] = Path(row['path'])
                self.stages[key, tier] = result
                self.all_results[key] = sub
                self.source[key] = bank, labels
                if tier == 1 and sub.kind == 'subclass':
                    self.classes[sub.class_name].append(key)

    def link(self, key, current):
        name = self.all_results[key]
        dest = self.named[key]
        label = dest.stem if name.kind != 'base' else name.zh
        if dest.parent.name == '神圣奇术':
            label = '神圣奇术 · ' + label
        relative = os.path.relpath(dest, current.parent).replace('\\', '/')
        return '[' + label.replace(']', '\\]') + '](' + quote(relative, safe='/().-_') + ')'

    def reason(self, result):
        key = result.subject.key, result.tier
        if key not in self.reasons:
            bank, labels = self.source[key[0]]
            contributions = task_contributions(bank, result, self.policy)
            note=self.assessments.get(result.subject.identity_key,{})
            words=note.get('tiers',{}).get(str(result.tier),'')
            if words:
                from .formal_measures import numerical_reason
                parent=next((s for s in self.all_results.values() if s.kind=='base' and s.class_name==result.subject.class_name),None) if result.subject.kind=='subclass' else None
                peer=self.stages[parent.key,result.tier] if parent else None
                self.reasons[key]=words.strip()+' '+numerical_reason(bank,result,labels,peer)
            else:self.reasons[key]=stage_reason(result,contributions,labels)
        return self.reasons[key]

    def partition(self, keys, *, parent_is_expanded=False):
        first, expanded = [], []
        for key in keys:
            s = self.all_results[key]
            official = self.docs[s.identity_key]['authority'] in FIRST_PARTY
            guest = s.category == 'EGW对照'
            if official or guest or parent_is_expanded or s.kind == 'build':
                first.append(key)
            if s.kind == 'subclass' and (not official or guest):
                expanded.append(key)
        return first, expanded

    def tier_board(self, title, keys, current, *, include_class=False):
        from tools.ranking_scale import TIER_LABELS
        from .formal_measures import percent_position
        if not keys:
            return ''
        out = ['## ' + title]
        for t, title in enumerate(TIER_LABELS, 1):
            rows = sorted((self.stages[k, t] for k in keys if (k, t) in self.stages),
                          key=lambda r: (-r.primary.continuous, -r.primary.net_pp, r.subject.key))
            if not rows:
                continue
            output = []
            for r in rows:
                key = r.subject.key
                entry = [f'T{t}', percent_position(t,r.primary)]
                if include_class:
                    entry.append('构筑' if r.subject.kind == 'build' else self.named[key].parts[1])
                output.append([*entry, self.link(key, current), self.reason(r)])
            headers = ['阶段', '综合分 · 官方同阶 P', *(['职业'] if include_class else []), '子职或构筑', '具体理由']
            out.extend(['', '### ' + title, '', *table(headers, output)])
        return '\n'.join(out)

    def class_block(self, subject):
        path = self.named[subject.key]
        parent_is_expanded = self.docs[subject.identity_key]['authority'] not in FIRST_PARTY
        first, other = self.partition(self.classes[subject.class_name], parent_is_expanded=parent_is_expanded)
        parts = [self.tier_board(MAIN, first, path), self.tier_board(EXPANDED, other, path)]
        return '\n\n'.join([START, *(p for p in parts if p), END])

    def hubs(self, root,epoch):
        from .editorial import split_document
        from tools.update_readme_toc import add_or_update_toc
        specifications=[('Wizard/Theurgy/','Rankings/法师/神圣奇术/README.md','神圣奇术的领域映射',
                         '法师的神圣奇术按实际映射的领域取用法术和特性，逐项查本职能否兑现原触发。'),
                        ('Blood Hunter/Order of the Profane Soul/','Rankings/血猎手/渎魂圣约（血猎手）.md','渎魂圣约的九种宗主',
                         '各宗主沿用同一血猎手底盘和有限契约施法，具体仪式与宗主授予决定增量。')]
        for prefix,relative,title,intro in specifications:
            keys=sorted(k for k in self.stages if k[1]==1 and k[0].startswith(prefix))
            identities=[k for k,_ in keys];path=root/relative
            if not identities:continue
            original=path.read_text('utf8') if path.is_file() else ''
            section=next((s for s in split_document(original)[2] if s.title=='兼容版原文'),None)
            parts=['# '+title,f'<!-- strength_edition: {epoch} -->',intro+' 下表链接到每个分支的正式评测。']
            if section:parts.append('## '+section.title+'\n\n'+section.body)
            parts.append(self.tier_board('分支的四阶段排序',identities,Path(relative)))
            data=add_or_update_toc('\n\n'.join(parts).rstrip()+'\n').encode('utf8')
            if not path.is_file() or path.read_bytes()!=data:atomic_bytes(path,data)

    def root(self, epoch, *, old_text='',repository=ROOT):
        from tools.update_readme_toc import add_or_update_toc
        from .editorial import split_document
        from .formal_measures import percent_position
        from .percentiles import REFERENCE_ID
        current = Path('Rankings/README.md')
        lines = ['# 职业、子职与构筑的四阶段总评', '', f'<!-- strength_edition: {epoch} -->', '',
                 '每名角色按实际出版等级比较标准和设定加权两套环境，整段生涯采用得分较高的一套。'
                 '各阶依未舍入综合分排序，先列三位小数综合分，再列官方同阶百分位。13 个本职等权，143 个正式子职构成固定参照。超出参照的格子另列距边界的分差及公开名单中的位置。', '',
                 f'[如何读分数与设计档](../README.md#分项综合分和百分位是怎样算的) · [四阶段全部公开排名](../docs/work-notes/overall-percentiles/清单/README.md) · [原始分项与来源](../strength/README.md) · [固定参照](../data/strength/percentiles/{REFERENCE_ID}.json) · [正式版承继对照](../docs/work-notes/2026-12-04-正式版取代的旧评.md)']
        def summary(title, keys, heading):
            if not keys:
                return
            rows = []
            for key in keys:
                by_tier = [percent_position(t,self.stages[key,t].primary) if (key, t) in self.stages else '—'
                           for t in range(1, 5)]
                rows.append([self.link(key, current), *by_tier])
            lines.extend(['', '## ' + title, '', *table([heading, 'T1', 'T2', 'T3', 'T4'], rows)])
        summary('十三个基础职业', sorted(k for k in self.all_results if k in CORE), '职业')
        expansion = [s for s in self.all_results.values() if s.kind == 'base' and s.key not in CORE]
        summary('扩展职业与协力者', [s.key for s in sorted(expansion, key=lambda s: (s.en, s.key))], '职业')
        builds = sorted(k for k, s in self.all_results.items() if s.kind == 'build')
        summary('构筑综合强度表', builds, '构筑')
        pool = [k for k, s in self.all_results.items() if s.kind in ('subclass', 'build')]
        first, other = self.partition(pool)
        for title, keys in ((MAIN, first), (EXPANDED, other)):
            lines.extend(['', self.tier_board(title, keys, current, include_class=True)])
        from tools.audit_design_scores import parse_design_review_text
        from .reviews.index import AXES
        design_rows=[]
        for key in sorted(k for k,s in self.all_results.items() if s.kind=='base'):
            p=repository/self.named[key]
            if not p.is_file():continue
            design=dict((axis,grade) for axis,grade,_ in parse_design_review_text(p.read_text('utf8'),p).axis_rows)
            design_rows.append((self.link(key,current),*(design.get(axis,'—') for axis in AXES)))
        if design_rows:
            lines+=['','## 职业设计横向比较','','下表读取各本职独立的设计判断。具体依据见对应评测。','',*table(('职业',*AXES),design_rows)]
        return add_or_update_toc('\n'.join(lines).rstrip() + '\n')


def published_boards(part, *, root=ROOT, folder=None, build_data=None):
    """Normal maintenance entry point. A reader can hydrate only the score, editorial index and build bank."""
    from tools.update_readme_toc import add_or_update_toc
    if part not in ('root', 'classes'):
        raise ValueError(part)
    folder = folder or hydrate(root / 'data/strength', (*SCORE_FILES, 'public-scope.csv', 'review-index.sqlite3', 'build-*.sqlite3'))
    edition = json.loads((folder / 'release.json').read_text('utf8'))['version']
    if build_data is None and part=='root':
        from .build_careers import load
        build_data=load(folder)
    bank = Scores(folder)
    boards = Boards(folder, bank, bank.evaluate(), grades('current'), build_data=build_data)
    if part == 'root':
        path = root / 'Rankings/README.md'
        if any(r['role'] == 'build' for r in boards.docs.values()) and not any(s.kind == 'build' for s in boards.all_results.values()):
            raise ValueError('The independently measured builds are required for the root ecosystem leaderboard')
        previous = path.read_text('utf8') if path.exists() else ''
        atomic_bytes(path, boards.root(edition, old_text=previous,repository=root).encode('utf8'))
        boards.hubs(root,edition)
        return
    registry = root / 'data/strength/formal-review-files.json'
    signed = json.loads(registry.read_text('utf8'))
    updates = {}
    for key, sub in boards.all_results.items():
        if sub.kind != 'base':
            continue
        rel = boards.named[key]
        path = root / rel
        receipt = Path(*rel.parts[1:]).as_posix()
        if signed.get(receipt) != checksum(path):
            raise ValueError(('Check the edited class manuscript before replacing its table', rel.as_posix()))
        old = path.read_text('utf8')
        if f'<!-- strength_edition: {edition} -->' not in old or old.count(START) != 1 or old.count(END) != 1:
            raise ValueError(('Class review needs rendering from the current numeric edition', key))
        before, rest = old.split(START, 1)
        _, after = rest.split(END, 1)
        new = add_or_update_toc(before + boards.class_block(sub) + after).encode('utf8')
        updates[path] = receipt, new
    for path, (receipt, data) in updates.items():
        if path.read_bytes() != data:
            atomic_bytes(path, data)
        signed[receipt] = hashlib.sha256(data).hexdigest()
    write_json(registry, signed)
