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
            out.append('各格为完整资源档位及有效削血比例，括号内依次为日常、本人追加资源的百分比。'+
                       ('只列至少一阶与本职有实测差异的分项，等同本职的格子标为「同本职」。' if parent else '范围以目标组总生命值为分母。'))
            def cell(t,l):
                r=items[t,l]
                if not different((t,l)):return '同本职'
                return f"{r['grade']} {r['central']:.2f}%（{r['n']:.2f}%／{r['own']:.2f}%）"
            out+=['',*table(('分项',*(f'T{t}' for t in stages)),((LANES[l],*(cell(t,l) for t in stages)) for l in lanes))]
        else:out.append('同出版阶段的六个分项均与本职一致，日常、本人追加与完整资源下的实值可从本职表读取。')
        deployed=[l for l in lanes if any(items[t,l]['deployment']>1e-8 and different((t,l)) for t in stages)]
        if deployed:
            out+=['','完整资源中，由部署或被授予行动的单位交付的削血百分比如下。','',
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
        if witness:out+=['','### 具名 EX 见证','','每个分项列一项已核实的战斗条件，优先列最早取得且准备代价较低的见证。成功率只适用于该行所列条件。','',
                         *table(('阶段','分项','适用范围','等级','目标','成立条件','成功率或下界'),sorted(witness))]
        return '\n'.join(out)

    def function_block(self,subject,stages,parent=None):
        rates=self.rates(subject);base=self.rates(parent) if parent else {}
        axes=[a for a in AXES if not base or any(rates[t,a]!=base.get((t,a)) for t in stages)]
        out=['## 分项评分','']
        if subject.kind=='build':
            out+=['固定人物卡在十一项受控题中的实测完成率。每项按四种题面的既定比例归并。','',
                  *table(('受控能力',*(f'T{t}' for t in stages)),((a,*(f'{rates[t,a][0]:.1%}' for t in stages)) for a in axes))]
        elif axes:
            out+=['每格依次列相对普通替补的缺口补足分和本人完成率。'+('下表列出至少一阶与本职有差异的能力。' if parent else ''),'',
                  *table(('受控能力',*(f'T{t}' for t in stages)),
                         ((a,*(('同本职' if base and rates[t,a]==base.get((t,a)) else controlled_text(rates,t,a,True)) for t in stages)) for a in axes))]
        else:out.append('十一项受控能力的本人及对照完成率都与同阶本职相同。')
        return '\n'.join(out)


def numerical_reason(bank,result,labels,parents=None):
    t=result.tier;end=result.primary
    items=bank.task_contributions(result.subject.key,t,end.environment,Policy())
    if not math.isclose(sum(items.values()),end.net_pp,abs_tol=1e-7):raise ValueError(('unreconciled score',result.subject.key,t))
    if parents is not None:
        parent=parents.primary if parents.primary.environment==end.environment else parents.alternate
        gaps={g:end.contributions[g]-parent.contributions[g] for g in GROUP_LABELS}
        g=max(gaps,key=lambda k:abs(gaps[k]))
        if abs(gaps[g])>5e-7:
            return f"{GROUP_LABELS[g]}对两队的计权贡献为 {end.contributions[g]:+.3f} 个百分点，比同环境本职{('高' if gaps[g]>0 else '低')} {abs(gaps[g]):.3f}。"
        return f'四组任务的计权贡献均与同环境本职持平，两队平均席位净增 {end.net_pp:+.3f} 个百分点。'
    key=max(items,key=lambda k:abs(items[k]))
    return f'{term_label(key,labels)}计入 {items[key]:+.3f} 个百分点，两队平均席位净增 {end.net_pp:+.3f} 个百分点。'


def field_section(bank,stages,parent=None):
    policy=Policy()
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
            gaps=[(v-w,i) for i,(v,w) in enumerate(zip(measured[r.tier],prior,strict=True)) if abs(v-w)>1e-8]
            def side(sign):
                group=[(d,i) for d,i in gaps if d*sign>0]
                if not group:return '—'
                d,i=max(group,key=lambda item:abs(item[0]))
                return f'{FIELDS[i]} {d:+.2f} pp'
            info.append((f'T{r.tier}',side(1),side(-1)))
        if all(a==b=='—' for _,a,b in info):return '十七项现场岗位的席位净增与同环境本职一致。'
        return '\n'.join(['### 现场岗位相对本职的变化','','逐阶列出差值最大的正向与负向岗位。数值是同一环境中两队平均席位净增的变化，单位为百分点。','',
                          *table(('阶段','上升最多的岗位','下降最多的岗位'),info)])
    return '\n'.join(['### 十七项现场岗位','','以下为两队平均席位净增百分点，已剥离各岗位在总分中的权重。','',
                      *table(('岗位',*(f'T{r.tier}' for r in stages)),
                             ((name,*(f'{measured[r.tier][i]:+.2f}' for r in stages)) for i,name in enumerate(FIELDS)))])


def contributions(stages):
    out=['## 分项理由','','同一阵容换入本角色后，混合队与固定诗人队各占一半。后四列是各组任务计入综合分前的席位净增，单位均为百分点。','']
    out+=table(('阶段','混合队','诗人队',*GROUP_LABELS.values()),
               ((f'T{r.tier}',*(f'{v:+.3f}' for v in (*r.primary.party_pp,*(r.primary.contributions[g] for g in GROUP_LABELS)))) for r in stages))
    if any(abs(r.primary.continuous-r.alternate.continuous)>1e-10 or r.primary.environment=='setting' for r in stages):
        out+=['','### 两种环境','',*table(('阶段','采用环境','档位、分数与官方同阶 P','对照环境','档位、分数与官方同阶 P'),
                     ((f'T{r.tier}',ENV_LABELS[r.primary.environment],percent_position(r.tier,r.primary),ENV_LABELS[r.alternate.environment],
                       percent_position(r.tier,r.alternate)) for r in stages))]
    return '\n'.join(out)
