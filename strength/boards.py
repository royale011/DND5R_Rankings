"""Project class and ecosystem leaderboards from the same edition as each individual review."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
import hashlib
import json
import os

from .bands import display, order_key
from .band_sections import navigation, sections, split_bands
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
BUILD_BOARD = '构筑分阶段排行'
TIER_SECTIONS = ('官方子职', '扩展子职')
TIER_PREFIXES = ('official', 'expanded')


def training_description(variants,class_names):
    rows=[]
    for variant,(first,switch) in sorted(variants.items(),key=lambda x:(x[0]!='default',x[0])):
        route=('原稿主线' if variant=='default' else '战士 2 级爆发变体' if variant=='Fighter2_turret' else variant)+'从'
        end=f'{switch[0]} 级兼{class_names[switch[1]]}' if switch else '全程单职'
        rows.append(f'{route}{class_names[first]}起步，{end}')
    return '<br>'.join(rows)


class Boards:
    def __init__(self, folder, matrix, results, bands, *, build_data=None,assessments=None):
        from .repeatability import reviews as pairs
        self.pairs=pairs(folder)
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
            if s.kind != 'subclass':
                raise ValueError(('subclass board received a different kind of character',key))
            official = self.docs[s.identity_key]['authority'] in FIRST_PARTY
            guest = s.category == 'EGW对照'
            if official or guest or parent_is_expanded:
                first.append(key)
            if not official or guest:
                expanded.append(key)
        return first, expanded

    def grade(self, result):
        return display(result,self.pairs)

    def cell(self, result):
        from .formal_measures import percent_position
        return self.grade(result)+' · '+percent_position(result.tier,result.primary,include_band=False)

    def ordered(self, keys, t):
        return sorted((self.stages[k,t] for k in keys if (k,t) in self.stages),
                      key=order_key)

    def tier_entries(self, rows, current, *, include_class=False, item='子职'):
        from .formal_measures import percent_position
        headers=['阶段','综合档位','综合分 · 官方同阶 P',*(['职业'] if include_class else []),item,'具体理由']
        return table(headers,([f'T{r.tier}',self.grade(r),percent_position(r.tier,r.primary,include_band=False),
                               *([self.named[r.subject.key].parts[1]] if include_class else []),
                               self.link(r.subject.key,current),self.reason(r)] for r in rows))

    def tier_board(self, title, keys, current, *, item='子职'):
        from tools.ranking_scale import TIER_LABELS
        if not keys:
            return ''
        out = ['## ' + title]
        for t, title in enumerate(TIER_LABELS, 1):
            rows = self.ordered(keys,t)
            if not rows:
                continue
            groups = split_bands(rows, self.grade)
            out.extend(['', '### ' + title, '', *sections(groups, lambda group: self.tier_entries(group,current,item=item))])
        return '\n'.join(out)

    def subclass_groups(self):
        return self.partition(k for k,s in self.all_results.items() if s.kind=='subclass')

    def stage_page(self, epoch, t):
        """One portable, complete pair of publication lists; parent-class and full-book limits still apply."""
        from tools.ranking_scale import TIER_LABELS
        from tools.update_readme_toc import add_or_update_toc
        if not 1<=t<=len(TIER_LABELS):raise ValueError(('unpublished tier',t))
        current=Path(f'Rankings/Tier-{t}.md')
        stages=' · '.join(f'**T{x}**' if x==t else f'[T{x}](Tier-{x}.md)' for x in range(1,5))
        parts=[f'# {TIER_LABELS[t-1]} 子职完整排行','',f'<!-- strength_edition: {epoch} -->','',
               '[返回总榜](README.md) · '+stages+f' · [跨来源的本阶子职总表](../docs/work-notes/overall-percentiles/清单/T{t}-子职.md) · [具名构筑另表](构筑/README.md)','',
               '两张表分十二档，档名旁是人数。点击有成员的档位可跳到该组。组内按未舍入综合分排列，细小分差不代表稳定的先后。点开单篇的“两批复核”可看 A、B 两批的分数和相对位置。单篇另列不可替代性与场景敏感性。[怎样读相邻名次](../docs/work-notes/score-interpretation.md)。官方表含 EGW 的三个对照子职，在扩展表也可以找到。'
               '展开单篇可见该阶段实际覆盖的等级、依据与限制。']
        for title,prefix,keys in zip(TIER_SECTIONS,TIER_PREFIXES,self.subclass_groups(),strict=True):
            rows=self.ordered(keys,t)
            groups=split_bands(rows,self.grade)
            parts+=['','## '+title,'',f'本阶有 {len(rows)} 项。','',
                    *sections(groups,lambda group:self.tier_entries(group,current,include_class=True),prefix=prefix)]
        return add_or_update_toc('\n'.join(parts).rstrip()+'\n')

    def build_hub(self,epoch,*,repository=ROOT):
        from tools.update_readme_toc import add_or_update_toc
        from .reviews.original import source_path
        from .formal_measures import percent_position
        from .build_careers import first_multiclass
        current=Path('Rankings/构筑/README.md')
        keys=sorted(k for k,s in self.all_results.items() if s.kind=='build')
        routes=first_multiclass(self.folder)
        if set(routes)!=set(keys):raise ValueError('different manuscript and class progression rosters')
        names={k:s.zh for k,s in self.all_results.items() if s.kind=='base'}
        items=[]
        for key in keys:
            original=source_path(key,directory=repository/'data/strength/inputs/build-manuscripts').relative_to(repository)
            href=quote(os.path.relpath(original,current.parent).replace('\\','/'),safe='/-._()')
            items.append((self.link(key,current),training_description(routes[key],names),f'[已核成长原稿]({href})'))
        example='build:战士 ／ 游侠：远程武器专家'
        parts=['# 具名构筑的四阶段评测','',f'<!-- strength_edition: {epoch} -->','',
               '[返回职业与子职总榜](../README.md) · [构筑四阶综合分速查](../README.md#构筑综合强度表)','',
               '这里收录升至 20 级的兼职构筑。到达子职等级的每个职业都须选定子职。仅兼一两级、尚未获得子职的职业可以保留。起源、逐级职业、购点、专长与装备按各自原稿核定，因此起源本身带来的收益也在综合分内。'
               '每阶 P 沿用固定的官方子职参照，构筑不会加入参照样本。','',
               '## 选了这套配法，改变的是什么','',
               '构筑页列出规则来源、实际采用的路线及可另查的实测变体。未定子职的思路可查[原稿目录](../../data/strength/inputs/build-manuscripts/README.md)。表中的原稿保存当时的成长选择，现行成绩见对应评测。']
        standard='Fighter/Battle Master/XPHB'
        if example in keys and (standard,1) in self.stages:
            first,switch=routes[example]['default']
            if first=='Fighter' and switch and switch[1]=='Ranger' and switch[0]>4:
                n=switch[0]-1
                parts+=['',f'{self.link(example,current)}前 {n} 级全升战士，第 {n+1} 级才兼游侠。T1 的固定配卡为 '
                         f'{percent_position(1,self.stages[example,1].primary)}，{self.link(standard,current)}的常规配卡为 '
                         f'{percent_position(1,self.stages[standard,1].primary)}。此时两张卡的差距不能计作兼职收益。'
                         '若前几级的所有选择和任务都相同，可以沿用同一人物的实测。首次兼职后，须另测同种族、同背景、同购点、同起源专长、同物资和同队伍的纯职路线。该对照尚未签收。']
        parts+=['','## 评测与成长原稿','',*table(('现行评测','逐级路线与首次兼职','成长来源'),items),'',self.tier_board(BUILD_BOARD,keys,current,item='构筑')]
        return add_or_update_toc('\n'.join(parts).rstrip()+'\n')

    def class_block(self, subject):
        from .reader_guides import overview_class
        path = self.named[subject.key]
        parent_is_expanded = self.docs[subject.identity_key]['authority'] not in FIRST_PARTY
        first, other = self.partition(self.classes[subject.class_name], parent_is_expanded=parent_is_expanded)
        parts = [overview_class(self,subject,path),self.tier_board(MAIN, first, path), self.tier_board(EXPANDED, other, path)]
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
        from tools.ranking_scale import TIER_LABELS
        from .formal_measures import percent_position
        from .percentiles import REFERENCE_ID
        current = Path('Rankings/README.md')
        lines = ['# 职业、子职与构筑的四阶段总评', '', f'<!-- strength_edition: {epoch} -->', '',
                 '每名角色按实际出版等级比较标准和设定加权两套环境，整段生涯采用得分较高的一套。'
                 '只在同一阶段比较。各阶榜单按十二档分组。组内用未舍入分排列，阅读时优先比较档位和具体解法。各格保留综合分和官方同阶 P。各阶只列一个主档。D 表示低于官方下沿，D+ 从官方下沿开始。单篇“两批复核”分别列出固定档和相对位置的变化。综合 EX 使用各阶独立分数线。单篇列不可替代性、微调范围与关键冒险日，证据不另加减分。13 个本职等权，143 个正式子职构成固定参照。超出参照的格子另列距边界的分差及公开名单中的位置。', '',
                 f'[两批复算与名次波动](../docs/work-notes/score-interpretation.md) · [如何读分数与设计档](../README.md#分项综合分和百分位是怎样算的) · [四阶段跨来源分档](../docs/work-notes/overall-percentiles/清单/README.md) · [原始分项与来源](../strength/README.md) · [固定参照](../data/strength/percentiles/{REFERENCE_ID}.json) · [正式版承继对照](../docs/work-notes/2026-12-04-正式版取代的旧评.md)']
        def summary(title, keys, heading):
            if not keys:
                return
            rows = []
            for key in keys:
                by_tier = [self.cell(self.stages[key,t]) if (key, t) in self.stages else '—'
                           for t in range(1, 5)]
                rows.append([self.link(key, current), *by_tier])
            lines.extend(['', '## ' + title, '', *table([heading, 'T1', 'T2', 'T3', 'T4'], rows)])
        from .reader_guides import overview_root
        lines += ['',overview_root(self,current)]
        lines += ['', '以下本职表不含子职，用于核对本职能力和子职增量；选择完整人物时可先看上面的子职概览。']
        summary('十三个基础职业', sorted(k for k in self.all_results if k in CORE), '职业')
        expansion = [s for s in self.all_results.values() if s.kind == 'base' and s.key not in CORE]
        summary('扩展职业与协力者', [s.key for s in sorted(expansion, key=lambda s: (s.en, s.key))], '职业')
        builds = sorted(k for k, s in self.all_results.items() if s.kind == 'build')
        summary('构筑综合强度表', builds, '构筑')
        lines+=['','[具名构筑的收录范围、成长原稿和各阶分档](构筑/README.md)。固定起源与逐级选择会影响成绩。']
        for title,section,prefix,keys in zip((MAIN,EXPANDED),TIER_SECTIONS,TIER_PREFIXES,self.subclass_groups(),strict=True):
            lines+=['','## '+title,'',
                    ('官方表含正式子职和 EGW 的三个既定对照。' if section==TIER_SECTIONS[0] else
                     '扩展表含 UA、合作方、独立出版第三方和 EGW 对照。神圣奇术领域按法师、跨职子职按实际职业列出。')+
                    '各阶段列出十二档人数，预览最高非空档的全部成员。点选其他档位可直接查看成员和同阶理由。']
            for t,label in enumerate(TIER_LABELS,1):
                rows=self.ordered(keys,t)
                if not rows:continue
                groups=split_bands(rows,self.grade)
                mark,top=next((mark,items) for mark,items in groups.items() if items)
                lines+=['','### '+label,'',f'[查看 T{t} {section}全表，共 {len(rows)} 项](Tier-{t}.md#{section})','',
                        navigation(groups,prefix,f'Tier-{t}.md'),'',f'#### {mark} 档（{len(top)} 项）','',
                        *table(('阶段','综合档位','综合分 · 官方同阶 P','职业','子职'),
                               ((f'T{t}',self.grade(r),percent_position(t,r.primary,include_band=False),self.named[r.subject.key].parts[1],self.link(r.subject.key,current)) for r in top))]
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
        pages={path:boards.root(edition,old_text=previous,repository=root),
               root/'Rankings/构筑/README.md':boards.build_hub(edition,repository=root),
               **{root/f'Rankings/Tier-{t}.md':boards.stage_page(edition,t) for t in range(1,5)}}
        for destination,body in pages.items():
            data=body.encode('utf8')
            if not destination.is_file() or destination.read_bytes()!=data:atomic_bytes(destination,data)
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
