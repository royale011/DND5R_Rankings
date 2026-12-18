"""Generate the public score/percentile preview from the signed numerical tables."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from strength.build_careers import MATRIX
from strength.percentiles import REFERENCE_FILE, REFERENCE_ID, approved
from strength.release import hydrate
from strength.score_tables import csv_bytes
from strength.storage import PUBLIC, atomic_bytes, checksum, read_only, write_json

OUT = HERE/'清单'
FAMILIES = ('官方','UA','合作方与出版第三方')
ENVIRONMENTS = {'standard':'标准','setting':'设定加权'}
SHELVES = {'same':'原书','related':'关联出版物','selective':'选择性开放'}


def document(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def verified_files(directory, receipt):
    for name, expected in receipt['files'].items():
        if Path(name).name != name or checksum(directory/name) != expected:
            raise ValueError(('score table fingerprint', name))


def group(authority):
    if authority in ('wotc_official','wotc_official_digital'): return FAMILIES[0]
    if authority in ('wotc_ua','wotc_ua_named_mapping'): return FAMILIES[1]
    if authority == 'partnered_publication': return FAMILIES[2]
    raise ValueError(('unclassified admitted authority',authority))


@dataclass(frozen=True)
class Subject:
    key: str
    name: str
    english: str
    parent: str
    kind: str
    family: str
    source_group: str
    book: str
    cap: int


@dataclass(frozen=True)
class Entry:
    who: Subject
    route: str
    selection: str
    environment: str
    tier: int
    score: float
    display: str
    official: float
    published: float
    margin: float
    grade: str

    @classmethod
    def measured(cls, who, route, selection, environment, tier, raw, display, scale, grade=None):
        tier=int(tier);score=float(raw)
        if tier not in range(1,5) or (1,5,11,17)[tier-1]>who.cap:
            raise ValueError(('stage outside the printed progression',who.key,tier))
        official,published,margin=scale[tier].position(score)
        from strength.bands import band,label
        if grade is None:grade=label(tier,score,provisional=True)
        if grade.partition("（")[0]!=band(tier,score):raise ValueError(("incorrect band",who.key,tier))
        return cls(who,route,selection,environment,tier,score,f'{float(display):.3f}',official,published,margin,grade)

    def boundary(self):
        if self.margin==0: return ''
        distance=abs(self.margin)
        number=f'{distance:.3f}' if distance>=.0005 else '<0.001'
        return f'{"低于下沿" if self.margin<0 else "高于上沿"} {number} 分，公开 P{self.published:.1f}'

    def cell(self):
        suffix=self.boundary()
        return f'{self.grade} · {self.display} · P{self.official:.1f}'+(f'（{suffix}）' if suffix else '')


def audit_pairs(entries):
    pairs=defaultdict(list)
    for r in entries: pairs[r.who.key,r.route,r.tier].append(r)
    for k, endpoints in pairs.items():
        if (len(endpoints)!=2 or {r.selection for r in endpoints}!={'采用','对照'} or
                {r.environment for r in endpoints}!={'标准','设定加权'}):
            raise ValueError(('expected one adopted and one alternate environment',k))


def public_data(scale):
    pointer=document(PUBLIC/'current.json');version=pointer['release']
    sealed=PUBLIC/'releases'/version/'release.json'
    if checksum(sealed)!=pointer['manifest_sha256']:raise ValueError('public release fingerprint')
    release=document(sealed);tables=PUBLIC/'score-tables'/version
    manifest=document(tables/'scores-manifest.json')
    if (not release['verification']['complete'] or manifest['edition']!=version or
            release['files']['score-basis.sqlite3']['sha256']!=manifest['score_basis_sha256']):
        raise ValueError('the scores and the public release must agree')
    verified_files(tables,manifest)
    scope={r['identity']:r for r in rows(tables/'收录范围.csv') if r['status']=='included'}
    parents=rows(tables/'本职.csv');subclasses=rows(tables/'T1-子职.csv')
    # Resolve existing project names by the same signed identity. A shared manuscript may cover several patrons.
    review_dir=hydrate(PUBLIC,('review-index.sqlite3',),version=version)
    with closing(read_only(review_dir/'review-index.sqlite3')) as index:
        paths={r['identity']:r for r in index.execute('SELECT identity,path,origin_path,shared_source FROM document')}
    from strength.formal_assessments import notes as current_reviews
    names={};authored=current_reviews()
    for r in [*parents,*subclasses]:
        key=r['身份'];name=r['中文名'];item=paths.get(key)
        if name==r['英文名'] and item is not None and not item['shared_source']:
            path=Path(authored.get(key,{}).get('path') or item['path'])
            candidate=path.parent.name if scope[key]['role']=='base' and path.name=='README.md' else path.stem
            candidate=candidate.partition('（')[0]
            if (scope[key]['role']=='base' or item['origin_path']) and any('\u4e00'<=c<='\u9fff' for c in candidate):
                name=candidate
        names[key]=name
    translated={r['英文名']:names[r['身份']] for r in parents}
    subjects={}
    for r in [*parents,*subclasses]:
        key=r['身份'];s=scope[key];parent=r.get('本职',r['英文名'])
        if key in subjects:raise ValueError(('duplicate printed identity',key))
        subjects[key]=Subject(key,names[key],r['英文名'],translated.get(parent,parent),
                              {'base':'本职','subclass':'子职'}[s['role']],group(s['authority']),s['group'],s['source'],int(s['level_limit']))
    if subjects.keys()!=scope.keys():raise ValueError('missing printed identities')
    entries=[Entry.measured(subjects[r['身份']],SHELVES[r['书目']],r['主副版本'],r['环境'],r['Tier'],
                            r['未舍入综合分'],r['综合分'],scale,r['综合档位']) for r in rows(tables/'全部阶段与环境.csv')]
    audit_pairs(entries)
    main=[r for r in entries if r.route=='原书' and r.selection=='采用']
    if len(main)!=manifest['published_primary_stages'] or len(entries)!=manifest['detailed_environment_rows']:
        raise ValueError('incomplete public stage grid')

    build_version='named-builds-'+release['files'][MATRIX]['sha256'][:16]
    build_dir=PUBLIC/'score-tables'/build_version
    build_manifest=document(build_dir/'build-scores-manifest.json');verified_files(build_dir,build_manifest)
    proof=build_manifest['source']
    if not proof['complete'] or proof['matrix_sha256']!=release['files'][MATRIX]['sha256']:
        raise ValueError('named builds use another edition')
    printed={(r['身份'],r['固定路线']):r for r in rows(build_dir/'具名构筑.csv')}
    routes={'default':'原稿主线','Fighter2_turret':'战士2级爆发变体'}
    builds=[]
    for r in rows(build_dir/'具名阶段明细.csv'):
        route=routes.get(r['固定路线'],r['固定路线']);key=r['身份'];info=printed[key,route]
        who=Subject(key,info['具名构筑'],'',info['20级组成'],'具名构筑','具名构筑','具名稿','',20)
        builds.append(Entry.measured(who,route,r['主副版本'],ENVIRONMENTS[r['环境']],r['Tier'],r['未舍入综合分'],r['综合分'],scale,r['综合档位']))
    audit_pairs(builds)
    from strength.build_scope import catalog, summary
    active=summary(catalog())
    expected={(v['identity'],routes.get(v['variant'],v['variant'])) for v in active['eligible']}
    if (build_manifest.get('admission')!=active or set(printed)!=expected or
            len(builds)!=2*active['scores'] or {(r.who.key,r.route) for r in builds}!=expected):
        raise ValueError('missing or unqualified build progressions')
    return subjects,entries,main,builds,version,build_version


def as_table(headers, body):
    def line(cells):
        return '| '+' | '.join(str(x).replace('|',r'\|').replace('\n',' ') for x in cells)+' |'
    return [line(headers),line(['---']*len(headers)),*(line(cells) for cells in body)]


def careers(entries,*,extra=False):
    grouped=defaultdict(dict)
    for r in entries:
        phases=grouped[r.who.key,r.route]
        if r.tier in phases:raise ValueError(('duplicate career tier',r.who.key,r.route,r.tier))
        phases[r.tier]=r
    result=[]
    for phases in grouped.values():
        first=phases[min(phases)];w=first.who
        if set(phases)!={t for t,lv in enumerate((1,5,11,17),1) if lv<=w.cap}:
            raise ValueError(('missing published tier',w.key,first.route))
        if len({r.environment for r in phases.values()})!=1:raise ValueError(('whole-career environment',w.key))
        lead=[w.name]
        if w.kind!='本职':lead.append(w.parent)
        if extra:lead.append(first.route)
        lead += [w.book or w.source_group, first.environment]
        result.append((w,first.route,[*lead,*(phases[t].cell() if t in phases else '—' for t in range(1,5))]))
    return result


def career_table(entries,*,base=False,extra=False):
    data=careers(entries,extra=extra)
    data.sort(key=lambda v:('' if base else v[0].parent,v[0].english.casefold() or v[0].name,
                            v[0].key,v[1]!='原稿主线',v[1]))
    parent_label='20 级组成' if data and data[0][0].kind=='具名构筑' else '本职'
    headers=['名称',*(() if base else (parent_label,)),*(('路线',) if extra else ()),'出版物或来源','环境','T1','T2','T3','T4']
    return as_table(headers,[r for _,_,r in data])


def tier_page(tier, entries, *, mixed=False):
    from strength.band_sections import sections, split_bands

    stage=sorted((r for r in entries if r.tier==tier),key=lambda r:(-r.score,r.who.key))
    title=f'T{tier} '+('公开子职与现行私设' if mixed else '公开子职')
    lines=[f'# {title}','','[返回总览](README.md)','',
           f'共 {len(stage)} 个子职。按十二档分组，点击档名可跳转。组内按未舍入分排列，精确同分不分先后。公开 P 使用固定公开收录名单。','']

    def render(group):
        body=[]
        for r in group:
            who=r.who
            name='**'+who.name+'**' if mixed and who.family=='私设' else who.name
            body.append([name,who.parent,who.source_group,who.book or '—',r.environment,r.grade,r.display,f'P{r.official:.1f}',r.boundary() or '—'])
        return as_table(('子职','本职','来源组','出版物','环境','综合档位','综合分','官方同阶 P','参照外读数'),body)
    return lines+sections(split_bands(stage,lambda r:r.grade),render,prefix=f't{tier}')


def write_md(path, lines):
    data=('\n'.join(lines).rstrip()+'\n').encode('utf8')
    if not path.is_file() or path.read_bytes()!=data:atomic_bytes(path,data)


def write_csv(path, entries):
    fields=('身份','名称','英文名','本职或构筑组成','类型','来源组','出版物','截止等级','路线','采用或对照','环境','Tier',
            '综合档位','综合分','未舍入综合分','官方同阶P','公开同阶P','超出官方边界的有符号分差','参照版本')
    data=csv_bytes(fields,((r.who.key,r.who.name,r.who.english,r.who.parent,r.who.kind,r.who.source_group,r.who.book,
                            r.who.cap,r.route,r.selection,r.environment,r.tier,r.grade,r.display,repr(r.score),repr(r.official),
                            repr(r.published),repr(r.margin),REFERENCE_ID) for r in entries))
    atomic_bytes(path,data)


def render_public():
    _,scale=approved()
    subjects,entries,main,builds,version,build_version=public_data(scale)
    base=[r for r in main if r.who.kind=='本职'];subs=[r for r in main if r.who.kind=='子职']
    tiers=[f'T{t}-子职.md' for t in range(1,5)];counts=Counter(r.tier for r in subs)
    nav=' · '.join(f'[T{t} 子职 {counts[t]} 项]({name})' for t,name in enumerate(tiers,1))
    lines=['# 全收录综合分与官方同阶百分位','','公开职业及子职按四阶段列在下方。要看某个分数由哪些实测和特性产生，请从[正式评测总榜](../../../../Rankings/README.md)进入单篇。各阶排序、其他书目和构筑另有入口。','',nav,'',
           '[关联出版物及具名构筑](其他路线.md) · [未舍入分数及双环境全表](公开全部分数.csv) · [旧版团风试算](../全收录百分位试读.csv) · [当前线性计分与百分位口径](../../score-interpretation.md)','',
           f'本版收录 {len(subjects)} 个身份、{len(main):,} 个主评阶段。每格依次为综合档位、综合分和官方同阶 P。13 个核心本职等权，本职内的正式子职均分该本职的权重，参照共 143 个子职。最高同分组与超过上沿者均为 P100，其余同分取并列权重中点。','',
           '超出参照时，同格附距官方上沿或下沿的分差和公开同阶 P。公开参照在 T1、T2 各有 559 个身份，T3、T4 各有 537 个。阶段栏的「—」表示超出出版等级。主评环境按整段生涯采用。英文名和完整身份保存在 CSV。','',
           ' · '.join(('[13 个官方基础职业](#官方基础职业)','[扩展本职与协力者](#扩展本职与协力者)','[官方子职](#官方子职)','[UA 子职](#ua-子职)','[合作方与出版第三方子职](#合作方与出版第三方子职)')),'']
    family_counts=Counter((s.family,s.kind) for s in subjects.values())
    lines += as_table(('来源','本职','子职','合计'),[(f,family_counts[f,'本职'],family_counts[f,'子职'],
                      family_counts[f,'本职']+family_counts[f,'子职']) for f in FAMILIES])
    lines += ['','官方含 TCE 协力者、EGW 与 Plane Shift 出版对照。UA 含有独立成绩的跨职映射。合作方与出版第三方沿用已签清单的合并分组，各行另列出版物。在 CSV 筛选「路线＝原书、采用或对照＝采用」可得到主榜全部阶段。','']
    for title,party,is_base in [('官方基础职业',[r for r in base if r.who.source_group=='官方'],True),
                                ('扩展本职与协力者',[r for r in base if r.who.source_group!='官方'],True),
                                *((f+'子职' if f!='UA' else 'UA 子职',[r for r in subs if r.who.family==f],False) for f in FAMILIES)]:
        lines += ['## '+title,'',*career_table(party,base=is_base),'']
    write_md(OUT/'README.md',lines)
    for t,f in enumerate(tiers,1):write_md(OUT/f,tier_page(t,subs))
    related=[r for r in entries if r.route!='原书' and r.selection=='采用'];named=[r for r in builds if r.selection=='采用']
    lines=['# 关联出版物及具名构筑','','[返回公开总览](README.md) · [逐阶双环境明细](公开全部分数.csv)','',
           '每格为综合档位、综合分和官方同阶 P。每种书目或固定构筑路线独立选择其整段生涯适用的环境。','',
           '## 关联出版物','','关联书对照采用另一套实际开放的资源。原书结果见公开总览。','']
    for typ in ('本职','子职'):
        lines+=['### '+typ,'',*career_table([r for r in related if r.who.kind==typ],base=typ=='本职'),'']
    lines+=['## 具名构筑','',f'{len({r.who.key for r in named})} 篇构筑共 {len({(r.who.key,r.route) for r in named})} 条参评路线。微元素炮台的原稿主线与战士 2 级变体分别列出。Dora、Pistolero 和微元素炮台按原稿前提补足 27 点购点。','',*career_table(named,extra=True)]
    write_md(OUT/'其他路线.md',lines)
    write_csv(OUT/'公开全部分数.csv',[*entries,*builds])
    files=['README.md',*tiers,'其他路线.md','公开全部分数.csv']
    receipt={'edition':version,'build_edition':build_version,'reference':REFERENCE_ID,'reference_sha256':checksum(REFERENCE_FILE),
             'release_manifest_sha256':checksum(PUBLIC/'releases'/version/'release.json'),
             'score_tables_sha256':checksum(PUBLIC/'score-tables'/version/'scores-manifest.json'),
             'build_score_tables_sha256':checksum(PUBLIC/'score-tables'/build_version/'build-scores-manifest.json'),
             'public_identities':len(subjects),'group_counts':dict(Counter(s.family for s in subjects.values())),
             'base_classes':len({r.who.key for r in base}),'subclasses':len({r.who.key for r in subs}),'primary_stages':len(main),
             'sorted_subclasses':dict(sorted(counts.items())),'related_careers':len({(r.who.key,r.route) for r in related}),
             'related_stages':len(related),'class_environment_rows':len(entries),'build_routes':len({(r.who.key,r.route) for r in named}),
             'build_stages':len(named),'build_environment_rows':len(builds),'files':{k:checksum(OUT/k) for k in files}}
    write_json(OUT/'manifest.json',receipt)
    return receipt


if __name__=='__main__':
    print(json.dumps(render_public(),ensure_ascii=False))
