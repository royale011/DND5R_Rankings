"""Write Markdown from a sealed numeric edition without parsing a previously rendered review."""
from __future__ import annotations

import json
import math
import os
from contextlib import closing
from pathlib import Path

from .policy import Policy
from .reader_dimensions import TITLES as READER_TITLES, regroup
from .readable_prose import wording
from .storage import ROOT,atomic_bytes,read_only


CORE=('Artificer','Barbarian','Bard','Cleric','Druid','Fighter','Monk','Paladin','Ranger','Rogue','Sorcerer','Warlock','Wizard')
GROUP_LABELS={'days':'五种冒险日','damage':'个人伤害','field':'独立岗位','control':'受控题'}
ENV_LABELS={'standard':'标准','setting':'设定加权'}
LANES={'close_sustained':'近距单体持续','ranged_sustained':'远程单体持续','close_burst':'近距单体爆发',
       'ranged_burst':'远程单体爆发','close_aoe':'近距范围','ranged_aoe':'远程范围'}


def table(head, rows):
    def row(values):return '| '+' | '.join(str(v).replace('|','／').replace('\n',' ') for v in values)+' |'
    return [row(head),row(['---']*len(head)),*(row(r) for r in rows)]


def shown(endpoint,bands,tier,pair=None):
    from .percentiles import displayed_position
    from .bands import label
    n=f'{endpoint.displayed_score:.3f}'
    return f'{label(tier,endpoint.continuous,pair)} · {n} · {displayed_position(tier,endpoint.continuous)}' if bands else n


def display_name(subject):
    return subject.zh if subject.en==subject.zh else f'{subject.zh} · {subject.en}'


def grades(mode):
    if mode=='current':return True
    if mode=='none':return None
    raise ValueError(('unknown display scale',mode))


def rankings(results, *, mode='current',show_related=False,paired=None):
    paired=paired or {}
    bands=grades(mode)
    visible=[v for v in results.values() if v.subject.shelf=='same']
    bases={r.subject.key:r.subject for r in visible if r.subject.kind=='base'}
    lines=['# 职业与子职的四阶段强度评分','',
           '分数来自两支队伍在同等预算下的任务交付。每个身份按已出版等级比较两套环境，再为整段生涯选一次主版本。空白阶段以长横线表示。','',
           '## 十三个基础职业','']
    def four(s):
        return tuple(shown(results[s.key,t].primary,bands,t,paired.get((s.key,t))) if (s.key,t) in results else '—' for t in range(1,5))
    lines+=table(('本职','T1','T2','T3','T4'),((display_name(bases[k]),*four(bases[k])) for k in sorted(set(CORE)&bases.keys())))
    lines+=['','## 扩展本职与协力者','']
    lines+=table(('本职','来源','T1','T2','T3','T4'),((display_name(s),s.source,*four(s)) for s in sorted(bases.values(),key=lambda s:(s.en,s.key)) if s.key not in CORE))
    for t in range(1,5):
        ordered=sorted((r for r in visible if r.tier==t and r.subject.kind=='subclass'),
                       key=lambda r:(-r.primary.continuous,-r.primary.net_pp,r.subject.key))
        lines+=['',f'## T{t} 子职','']
        from .band_sections import sections,split_bands
        from .bands import band
        def render(group):
            return table(('子职','本职','出版来源','综合分','主环境','混合队净增 pp','诗人队净增 pp'),
                         ((display_name(r.subject),r.subject.class_name,r.subject.source,shown(r.primary,bands,r.tier,paired.get((r.subject.key,r.tier))),
                           ENV_LABELS[r.primary.environment],f'{r.primary.party_pp[0]:.3f}',f'{r.primary.party_pp[1]:.3f}') for r in group))
        lines+=sections(split_bands(ordered,lambda r:band(r.tier,r.primary.continuous)),render) if bands else render(ordered)
    if show_related:
        secondary={r.subject.key:r.subject for r in results.values() if r.subject.shelf!='same'}
        lines+=['','## 关联出版物配法','']
        lines+=table(('身份','书架','T1','T2','T3','T4'),((display_name(s),s.shelf,*four(s)) for s in sorted(secondary.values(),key=lambda s:s.key)))
    return '\n'.join(lines)+'\n'


def term_label(key,labels):
    if key in labels:return labels[key]
    if key.startswith('damage.common.'):
        _,_,lane,view=key.split('.')
        return LANES.get(lane,lane)+'（'+('日常' if view=='N' else '本人追加')+'）'
    if key.startswith('damage.tier.'):
        _,_,t,i=key.split('.');return f'T{t} 的第 {int(i)+1} 个伤害窗口'
    return key


def task_contributions(store,r,policy,replayed=None):
    return store.task_contributions(r.subject.key,r.tier,r.primary.environment,policy,replayed)


def stage_reason(result, contributions, labels):
    """One measured explanation is shared by the individual review and every leaderboard entry."""
    group, amount = max(zip(READER_TITLES, regroup(contributions)), key=lambda pair: pair[1])
    positive = [(value, key) for key, value in contributions.items() if value > 1e-10]
    if positive:
        value, key = max(positive, key=lambda pair: (pair[0], pair[1]))
        return wording(f'{term_label(key, labels)}贡献 {value:+.3f} pp。{group}合计 {amount:+.3f} pp。')
    if negative := [(value, key) for key, value in contributions.items() if value < -1e-10]:
        value, key = min(negative)
        return f'{term_label(key, labels)}较替补低 {abs(value):.3f} pp。两队平均净增 {result.primary.net_pp:+.3f} pp。'
    return '同条件下两队的各项交付均与替补持平。'


def review(store,results,subject_key,*,policy=None,mode='current',destination=None,replayed=None,paired=None):
    paired=paired or {}
    subject=store.by_key[subject_key];p=policy or Policy();bands=grades(mode)
    stages=[results[subject_key,t] for t in range(1,5) if (subject_key,t) in results]
    if not stages:raise KeyError(subject_key)
    with closing(read_only(store.path)) as db:
        labels={r['term_id']:r['label'] for r in db.execute('SELECT * FROM term_description')}
    notes=[]
    if (store.folder/'explanations.sqlite3').is_file():
        with closing(read_only(store.folder/'explanations.sqlite3')) as db:
            notes=[dict(r) for r in db.execute('SELECT * FROM note WHERE subject_key=? ORDER BY min_level,topic',(subject.identity_key,))]
    lines=['# '+display_name(subject),'',f'{subject.source} 收录于本次评测的第 1–{subject.level_limit} 级。本报告按整段生涯采用{ENV_LABELS[stages[0].primary.environment]}环境。','']
    lines+=table(('阶段','综合分','另一环境','混合队净增 pp','诗人队净增 pp'),
                 ((f'T{r.tier}',shown(r.primary,bands,r.tier,paired.get((r.subject.key,r.tier))),shown(r.alternate,bands,r.tier),f'{r.primary.party_pp[0]:.3f}',f'{r.primary.party_pp[1]:.3f}') for r in stages))
    if bands and paired:
        from .batch_review import section
        checks={r.tier:paired[subject_key,r.tier] for r in stages if (subject_key,r.tier) in paired}
        if checks:lines+=["",section(checks)]
    for n in notes:
        links=[]
        for ref in json.loads(n['evidence_json']):
            target=os.path.relpath(ROOT/ref,Path(destination).parent).replace('\\','/') if destination else (ROOT/ref).as_posix()
            links.append(f'[{Path(ref).name}](<{target}>)')
        lines+=['','## '+n['topic'],'',n['text']+' '+' · '.join(links)]
    deliveries={r.tier:task_contributions(store,r,p,replayed) for r in stages}
    lines+=['','## 分项怎样进入综合分','','下表为换入该角色后，两队平均增加的目标完成率；各项已乘当前权重，单位为百分点。按本阶线性公式换算综合分，不可替代性证据独立评价。','']
    lines+=table(('阶段',*READER_TITLES,'合计 pp'),((f'T{r.tier}',*(f'{x:+.3f}' for x in regroup(deliveries[r.tier])),f'{r.primary.net_pp:+.3f}') for r in stages))
    for r in stages:
        delivery=deliveries[r.tier]
        if not math.isclose(sum(delivery.values()),r.primary.net_pp,abs_tol=1e-7):
            raise ValueError('The explanation is not from the same policy or counterfactual as its score')
        order=sorted(delivery,key=lambda key:(-delivery[key],key))
        top=[k for k in order[:3] if delivery[k]>1e-10]
        low=[k for k in reversed(order[-2:]) if delivery[k]<-1e-10]
        lines+=['',f'### T{r.tier} 的实测任务','']
        if top:lines.append('该阶段提供最多席位净增的任务为'+'、'.join(f'{term_label(k,labels)}（{delivery[k]:+.3f} pp）' for k in top)+'。')
        if low:lines.append('在'+'、'.join(f'{term_label(k,labels)}（{delivery[k]:+.3f} pp）' for k in low)+'任务中，同一位置换回替补的交付更高。')
        if not top and not low:lines.append('本阶段各题在当前配比下与替补持平。')
    return wording('\n'.join(lines)+'\n')


def save(text,path):atomic_bytes(Path(path),text.encode('utf8'))
