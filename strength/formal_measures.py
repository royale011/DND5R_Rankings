"""Read measured tiers and their references for an individual formal manuscript."""
from collections import defaultdict
from contextlib import ExitStack, closing
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
from statistics import fmean
import zlib

from .contracts import LEVELS
from .editorial import scored_position
from .function.core import AXES, CASE_W, FIELDS
from .policy import Policy
from .report import ENV_LABELS,GROUP_LABELS,LANES,table,term_label
from .review_facets import controlled_text
from .storage import read_only
from .reader_dimensions import TITLES as DIMENSION_TITLES, AXIS_TITLES, FIELD_TITLES, contribution, regroup


FILES=('public-scope.csv','score-update.json','review-index.sqlite3','design-edits.sqlite3',
       'resource-index.sqlite3','resource-manifest.json','damage-tiers.sqlite3','damage-manifest.json',
       'function-class-facets.sqlite3','function-class-facets.json','function-builds.sqlite3',
       'build-roster.sqlite3','build-score-basis.sqlite3','build-score-ready.json')


def minimum_folder(version=None):
    from .runtime import data_folder
    return data_folder(None,version=version,extra=FILES)


def percent_position(tier,endpoint,*,include_band=True,pair=None):
    from .bands import label
    val,p,bound=scored_position(tier,endpoint.displayed_score,endpoint.continuous)
    return (label(tier,endpoint.continuous,pair)+' · ' if include_band else '')+val+' · '+p+(f'（{bound}）' if bound!='—' else '')


class Facets:
    def __init__(self,folder):
        self.stack=ExitStack();self.folder=folder
        self.damage=self.stack.enter_context(closing(read_only(folder/'damage-tiers.sqlite3')))
        self.functions=self.stack.enter_context(closing(read_only(folder/'function-class-facets.sqlite3')))
        self.named=self.stack.enter_context(closing(read_only(folder/'function-builds.sqlite3')))
        self.policy=Policy()

    def close(self):
        self.stack.close()

    def harm(self,subject):
        build=subject.kind=='build'
        shelf='manuscript' if build else subject.shelf
        variant=subject.shelf if build and subject.shelf!='same' else 'default'
        data={(r['tier'],r['lane']):r for r in self.damage.execute(
            'SELECT * FROM tier WHERE identity=? AND named=? AND shelf=? AND variant=?',
            (subject.identity_key,int(build),shelf,variant))}
        if len(data)!=6*sum(lo<=subject.level_limit for lo,_ in LEVELS):raise ValueError(('incomplete damage facets',subject.key))
        return data

    def rates(self,subject):
        if subject.kind!='build':
            data={(r['tier'],r['axis']):(r['candidate'],r['ordinary'],r['fixed_bard'],r['gap']) for r in
                  self.functions.execute('SELECT * FROM stage WHERE identity=?',(subject.identity_key,))}
            if len(data)!=len(AXES)*sum(lo<=subject.level_limit for lo,_ in LEVELS):raise ValueError(('incomplete functional facets',subject.key))
            return data
        variant='default' if subject.shelf=='same' else subject.shelf
        collected=defaultdict(list)
        for lv,payload in self.named.execute('SELECT level,controlled FROM build WHERE identity=? AND variant=? ORDER BY level',(subject.identity_key,variant)):
            t=1+(lv>=5)+(lv>=11)+(lv>=17);panel=json.loads(gzip.decompress(payload))['panel']
            for axis,values in zip(AXES,panel,strict=True):collected[t,axis].append(math.fsum(v*w for v,w in zip(values,CASE_W,strict=True)))
        if len(collected)!=44 or sum(map(len,collected.values()))!=220:raise ValueError(('incomplete build controlled rates',subject.key))
        return {k:(fmean(values),None,None,None) for k,values in collected.items()}

    def damage_block(self,subject,stages,parent=None):
        items=self.harm(subject);base=self.harm(parent) if parent is not None else {};witness=[]
        columns=('n','own','central','self','deployment','scarce','rich','ordinary_grade','stage_ex','conditional_ex')
        def different(k):
            if not base or k not in base:return True
            return any(items[k][c]!=base[k][c] for c in columns)
        lanes=[l for l in LANES if any(different((t,l)) for t in stages)]
        heading='## DPR计算差异' if parent else '## DPR计算摘要'
        out=[heading,'']
        if lanes:
            out.append('每格先列完整资源配置下的伤害档位和打掉的目标生命值比例；括号内依次是日常资源、追加自身资源时的结果。'+
                       ('只列至少一阶与本职有实测差异的分项，等同本职的格子标为「同本职」。' if parent else '范围以目标组总生命值为分母。'))
            def cell(t,l):
                r=items[t,l]
                if not different((t,l)):return '同本职'
                return f"{r['grade']} {r['central']:.2f}%（{r['n']:.2f}%／{r['own']:.2f}%）"
            out+=['',*table(('分项',*(f'T{t}' for t in stages)),((LANES[l],*(cell(t,l) for t in stages)) for l in lanes))]
        else:out.append('同出版阶段的六个分项均与本职一致，日常、本人追加与完整资源下的实值可从本职表读取。')
        deployed=[l for l in lanes if any(items[t,l]['deployment']>1e-8 and different((t,l)) for t in stages)]
        if deployed:
            out+=['','下表列出完整资源下由部署单位或获得授予行动的单位造成的伤害，占目标生命值的百分比。','',
                  *table(('部署分项',*(f'T{t}' for t in stages)),
                         ((LANES[l],*(f"{items[t,l]['deployment']:.2f}%" for t in stages)) for l in deployed))]
        for (t,lane),r in items.items():
            if not r['conditional_ex'] and not r['stage_ex']:continue
            data=json.loads(zlib.decompress(r['details']))
            for kind,title in (('stage_ex','整阶'),('conditional_ex','条件')):
                candidates=data[kind]
                if not candidates:continue
                w=min(candidates,key=lambda v:(v.get('level') or 0,v.get('required_setup_budget',0),v.get('required_gear_budget',0),-(v.get('success') or 0)))
                n=w.get('stage_lower') if kind=='stage_ex' else w.get('both_success') if lane.endswith('sustained') else None
                if n is None:n=w.get('success')
                target=w.get('enemy') or w['target'];route=w.get('route') or w['physics_route']+'。'+w['conditions']
                witness.append((f'T{t}',LANES[lane],f'{title}（{len(candidates)} 项）',w.get('level') or '全阶',target,route,'—' if n is None else f'{n:.1%}'))
        if witness:out+=['','### 具名 EX 见证','','每个分项列出一个已核实的达标例子，优先选取得较早、准备成本较低的情况。成功率只适用于该行条件。','',
                         *table(('阶段','分项','适用范围','等级','目标','成立条件','成功率或下界'),sorted(witness))]
        return '\n'.join(out)

    def function_block(self,subject,stages,parent=None,*,combat=None,heading='## 分项评分'):
        rates=self.rates(subject);base=self.rates(parent) if parent else {}
        pool=[a for i,a in enumerate(AXES) if combat is None or (i<6)==combat]
        axes=[a for a in pool if not base or any(rates[t,a]!=base.get((t,a)) for t in stages)]
        display=lambda a:AXIS_TITLES[AXES.index(a)]
        out=[heading,'']
        if subject.kind=='build':
            out+=['下表是这套人物配置在各项独立测试中的完成率。每项保留原来四种条件的比例。','',
                  *table(('能力',*(f'T{t}' for t in stages)),((display(a),*(f'{rates[t,a][0]:.1%}' for t in stages)) for a in axes))]
        elif axes:
            out+=['每格依次列档位、补足分和本角色完成率。补足分衡量对照未能完成的部分被填补了多少，100 分表示全部填平；负数表示低于对照。'+('只列至少一个阶段与本职不同的能力。' if parent else ''),'',
                  *table(('能力',*(f'T{t}' for t in stages)),
                         ((display(a),*(('同本职' if base and rates[t,a]==base.get((t,a)) else controlled_text(rates,t,a,True)) for t in stages)) for a in axes))]
        else:out.append('这些能力的完成率及对照结果都与同阶本职相同。')
        if combat is False:out+=['','战略能力指影响整段冒险的手段，例如传讯调援、远距离或跨位面转移、复活和突破关键封锁；仍须符合对应等级、资源与使用条件。']
        return '\n'.join(out)


def numerical_reason(bank,result,labels,parents=None):
    t=result.tier;end=result.primary
    items=bank.task_contributions(result.subject.key,t,end.environment,Policy())
    if not math.isclose(sum(items.values()),end.net_pp,abs_tol=1e-7):raise ValueError(('unreconciled score',result.subject.key,t))
    if parents is not None:
        parent=parents.primary if parents.primary.environment==end.environment else parents.alternate
        own=regroup(items)
        base=regroup(bank.task_contributions(parents.subject.key,t,parent.environment,Policy()))
        gaps=[v-w for v,w in zip(own,base,strict=True)]
        g=max(range(3),key=lambda k:abs(gaps[k]))
        if abs(gaps[g])>5e-7:
            return f"{DIMENSION_TITLES[g]}计入的加权提升为 {own[g]:+.3f} 个百分点，比同环境本职{('高' if gaps[g]>0 else '低')} {abs(gaps[g]):.3f}。"
        return f'三类表现的加权贡献均与同环境本职持平；两队平均看，换人后提升 {end.net_pp:+.3f} 个百分点。'
    key=max(items,key=lambda k:abs(items[k]))
    return f'{term_label(key,labels)}计入 {items[key]:+.3f} 个百分点；两队平均看，换人后提升 {end.net_pp:+.3f} 个百分点。'


def field_section(bank,stages,parent=None,*,combat=None):
    policy=Policy()
    selected=[i for i in range(len(FIELDS)) if combat is None or (i<12)==combat]
    title='场景测试' if combat is None else '战斗场景' if combat else '非战斗场景'
    def duties(subject,t,en):
        terms=bank.task_contributions(subject.key,t,en,policy)
        layout=bank.layouts[bank.tier_vectors[subject.id,t,('standard','setting').index(en),0][0][0]]
        weights=policy.weights(t,layout);rows=[]
        for i,axis in enumerate(FIELDS):
            ids=[j for j,v in enumerate(layout) if v[0].startswith(f'field.{i}.')]
            mass=math.fsum(weights[j] for j in ids)
            if not mass:raise ValueError(('missing measured field window',subject.key,t,axis))
            rows.append(math.fsum(terms[layout[j][0]] for j in ids)/mass)
        return rows
    measured={r.tier:duties(r.subject,r.tier,r.primary.environment) for r in stages}
    if parent:
        info=[]
        for r in stages:
            prior=duties(parent,r.tier,r.primary.environment)
            gaps=[(v-w,i) for i,(v,w) in enumerate(zip(measured[r.tier],prior,strict=True)) if i in selected and abs(v-w)>1e-8]
            def side(sign):
                group=[(d,i) for d,i in gaps if d*sign>0]
                if not group:return '—'
                d,i=max(group,key=lambda item:abs(item[0]))
                return f'{FIELD_TITLES[i]} {d:+.2f} pp'
            info.append((f'T{r.tier}',side(1),side(-1)))
        if all(a==b=='—' for _,a,b in info):return f'### {title}\n\n这些场景中，换人带来的提升与同环境本职一致。'
        return '\n'.join(['### '+title,'','逐阶列出相比本职提升最多和下降最多的场景。单位是百分点，两支队伍各占一半；这里未乘各场景的评分权重。','',
                          *table(('阶段','提升最多的场景','下降最多的场景'),info)])
    return '\n'.join(['### '+title,'','下表比较换入本角色后能多完成多少目标，单位是百分点，两支队伍各占一半。正值代表优于对照，负值代表低于对照；这里未乘各场景的评分权重。','',
                      *table(('场景',*(f'T{r.tier}' for r in stages)),
                             ((FIELD_TITLES[i],*(f'{measured[r.tier][i]:+.2f}' for r in stages)) for i in selected))])


def contributions(bank,stages):
    out=['## 分项理由','','换入本角色后，两支队伍各占一半。最后三列分别汇总冒险日、战斗和非战斗带来的加权提升，单位为百分点；各原始子项的权重没有改变。三列相加后，再按本阶段的换算公式得到综合分。','']
    out+=table(('阶段','混合队','诗人队',*DIMENSION_TITLES),
               ((f'T{r.tier}',*(f'{v:+.3f}' for v in (*r.primary.party_pp,*contribution(bank,r,Policy())))) for r in stages))
    if any(abs(r.primary.continuous-r.alternate.continuous)>1e-10 or r.primary.environment=='setting' for r in stages):
        out+=['','### 两种环境','',*table(('阶段','采用环境','档位、分数与官方同阶 P','对照环境','档位、分数与官方同阶 P'),
                     ((f'T{r.tier}',ENV_LABELS[r.primary.environment],percent_position(r.tier,r.primary),ENV_LABELS[r.alternate.environment],
                       percent_position(r.tier,r.alternate)) for r in stages))]
    return '\n'.join(out)
