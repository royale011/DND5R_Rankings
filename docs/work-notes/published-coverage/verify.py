"""Fail closed on missing stages, wrong sources, resource inflation, mixed snapshots, or cross-tier cherry picking."""
import argparse,collections,csv,gzip,json,math,re
from pathlib import Path
from library import HERE,ROOT,TMP,CORE,catalogue,read,load
from books import VALDA,VALDA_UPDATE,scope,optional_shelves
from book_trials import die,roll_reconstruction,spell_access
from casting_book import base_subject,slots,branches,grant_rows,mapped_level,legal_list
from dpr.resource_matrix.model import TIER_LEVELS
from fractions import Fraction
def fixed():
    ss,missing,versions=catalogue();assert not missing
    old={a for a,b,c in versions};assert not old&set(ss)
    assert len([s for s in ss.values() if s.source=='UA2021MagesOfStrixhaven'])==13
    domains={s.key for s in ss.values() if not s.base and s.cls=='Cleric'}
    assert {s.mapped for s in ss.values() if s.mapped}==domains
    assert all(s.source=='UAWizardRevisited' for s in ss.values() if s.mapped)
    for s in ss.values():
        if s.mapped:
            for raw,f in s.features:
                if raw==6:assert mapped_level(s,raw,f['name'])==10
        if s.book=='TLotRR':assert s.limit==10
    assert len([s for s in ss.values() if s.branch and s.cls=='Blood Hunter'])==9
    p=next(s for s in ss.values() if s.name=='Pistolero' and s.cls=='Gunslinger')
    assert scope(p)=={'ValdaPlayerPack2','ValdaGunslinger'} and optional_shelves(p)=={'ValdaPlayerPack2'}
    assert VALDA_UPDATE in optional_shelves(p,True)
    magic=next(s for s in ss.values() if s.name=='Magic Missile Mage')
    assert VALDA_UPDATE not in optional_shelves(magic,True) and 'ValdaPlayerPack' in optional_shelves(magic,True)
    deliver=next(s for s in ss.values() if s.name=='Oath of Delivery')
    assert deliver.book=='ObojimaOathOfDelivery' and 'ObojimaTalesYatamon' not in optional_shelves(deliver)
    future=next(s for s in ss.values() if s.name=='Future You Patron')
    assert not spell_access(future,False,'Flawed Reconstruction',9) and spell_access(future,True,'Flawed Reconstruction',9)
    assert abs(float(roll_reconstruction(5,12,30))+5.499871399)<1e-8
    assert abs(float(roll_reconstruction(2,12,30))-4.998231739)<1e-8
    assert abs(float(roll_reconstruction(1,12,30))-7.907407407)<1e-8
    assert len(legal_list(next(s.key for s in ss.values() if s.name=='Spellslinger' and s.cls=='Gunslinger')))>=100
    resolved={x['身份'] for x in read(HERE/'source-effects-affected.csv') if int(x['具名操作'] or 0)>0}
    assert len(resolved)==64
    print(len(ss),'source-qualified identities;',len(domains),'Theurgy paths')
def results():
    ss=catalogue()[0]
    allrows=list(read(HERE/'scores.csv'))
    data={ (r['身份'],int(r['Tier'])):r for r in allrows}
    assert len(data)==len(allrows)
    wanted={(s.key,t) for s in ss.values() if s.group!='旧中文档案对照' for t,(lo,_) in enumerate(TIER_LEVELS,1) if lo<=s.limit}
    got={k for k,r in data.items() if r['书目条件']=='同书与必要依赖'};assert got==wanted,(wanted-got,got-wanted)
    curves=collections.defaultdict(list)
    for (key,t),r in data.items():
        val=float(r['综合定档分']);assert 0<=val<=70 and math.isfinite(val)
        s=ss[key.removesuffix(' [关联出版物]')]
        lo,hi=TIER_LEVELS[t-1]
        assert int(r['本阶出版等级数'])==min(s.limit,hi)-lo+1
        for fld in ('混合队净增pp','诗人队净增pp','最终扩展净增pp','标准分','设定加权分'):assert math.isfinite(float(r[fld]))
        assert abs((float(r['混合队净增pp'])+float(r['诗人队净增pp']))/2-float(r['最终扩展净增pp']))<1e-8
        curves[key].append(r)
    for key,rs in curves.items():
        n=sum(int(r['本阶出版等级数']) for r in rs)
        m={tag:sum(float(r[tag+'分'])*int(r['本阶出版等级数']) for r in rs)/n for tag in ('标准','设定加权')}
        best='设定加权' if m['设定加权']>m['标准']+1e-10 else '标准'
        assert all(r['主版本']==best and float(r['综合定档分'])==float(r[best+'分']) and r['综合档']==r[best+'档'] for r in rs)
    sums=collections.Counter()
    for r in read(HERE/'components.csv.gz'):sums[r['身份'],int(r['Tier']),r['环境']]+=float(r['中央贡献pp'])
    for key,r in data.items():assert abs(sums[(*key,r['主版本'])]-float(r['最终扩展净增pp']))<1e-8
    anchors={(r['身份'],int(r['Tier'])):r for r in read(HERE/'official-totals.csv')}
    official={q for q in wanted if ss[q[0]].group in ('官方','EGW对照')}
    assert official==set(anchors) and len(official)==604
    for k,t in official:
        r=data[k,t];ref=anchors[k,t]
        assert (r['标准档'],float(r['标准分']))==(ref['档位'],float(ref['综合定档分'])),(k,t,r,ref)
        assert abs(sums[k,t,'标准']-float(ref['两队平均pp']))<1e-8,(k,t)
    pairs={r['受评身份与真实书架'] for r in read(HERE/'matched-books.csv')}
    expect={(k,t,env) for k,t in data if k in pairs for env in ('标准','设定加权')}
    paired=set()
    for r in read(HERE/'matched-book-tiers.csv'):
        k=r['身份'],int(r['Tier']),r['环境']
        assert k not in paired;paired.add(k)
        for who in ('混合','诗人'):
            delta=float(r['完整角色'+who+'pp'])-float(r['本职'+who+'pp'])
            assert abs(delta-float(r['开书或场景'+who+'pp'])-float(r['只加入子职'+who+'pp']))<1e-8
    assert paired==expect,(expect-paired,paired-expect)
    books=list(read(HERE/'related-book-careers.csv'))
    assert len(books)==sum(r['书目条件']=='关联书对照' for r in data.values())
    for r in books:
        k=r['身份'];t=int(r['Tier'])
        use=float(r['关联配法生涯分'])>float(r['同书生涯分'])+1e-10
        kept=data[k+(' [关联出版物]' if use else ''),t]
        correct=(kept['综合档'],float(kept['综合定档分']))
        if r['温和配法生涯分'] and float(r['温和配法生涯分'])>max(float(r['同书生涯分']),float(r['关联配法生涯分']))+1e-10:
            correct=(r['温和配法档'],float(r['温和配法分']))
        assert (r['开放后择优档'],float(r['开放后择优分']))==correct
    for r in read(HERE/'valda-selective-scores.csv'):
        k,t=r['身份'],int(r['Tier'])
        if r['配置']=='selective':
            assert (k,t) not in data
            continue
        actual=data[k,t]
        assert (actual['综合档'],float(actual['综合定档分']))==(r['综合档'],float(r['综合定档分'])),(k,t)
        for col in ('混合队净增pp','诗人队净增pp'):
            assert abs(float(actual[col])-float(r[col]))<1e-8,(k,t,col)
    arc=list(read(HERE/'arcane-order-surge-scores.csv'))
    assert {int(r['Tier']) for r in arc}==set(range(1,5))
    archive_scores=data
    if (HERE/'parity-run.json').is_file():
        from parity_release import predecessor_rows
        archive_scores={(r['身份'],int(r['Tier'])):r for r in predecessor_rows('scores.csv')}
    for r in arc:
        k,t=r['身份'],int(r['Tier']);actual=archive_scores[k,t]
        assert (actual['综合档'],float(actual['综合定档分']))==(r['综合档'],float(r['综合定档分']))
        assert all(abs(float(actual[c])-float(r[c]))<1e-8 for c in ('混合队净增pp','诗人队净增pp')),(k,t)
    assert all(int(r['超过上限的配置检查'])==0 for r in read(HERE/'spell-growth-capacity-audit.csv') if r['输入组'] in ('final-production','final-shelves','valda-selective'))
    choices={row['身份']:row for row in read(HERE/'career-environments.csv')}
    for key,row in choices.items():
        reasons=set()
        for batch in ('甲','乙'):
            pick='设定加权' if float(row[batch+'批生涯设定分'])>float(row[batch+'批生涯标准分'])+1e-10 else '标准'
            assert pick==row[batch+'批主版本']
            if pick!=row['主版本']:reasons.add('确认样本')
        linked=key.removesuffix(' [关联出版物]') if key.endswith(' [关联出版物]') else key+' [关联出版物]'
        if linked in choices and choices[linked]['主版本']!=row['主版本']:reasons.add('关联书')
        assert all(q in row['选版敏感性'] for q in reasons) and bool(reasons)==bool(row['选版敏感性'])
    for fname,axis,count in [('controlled-tiers.csv.gz','分项',11),('damage-tiers.csv.gz','伤害分项',6),('field-tiers.csv.gz','岗位',34)]:
        counts=collections.defaultdict(set)
        for r in read(HERE/fname):
            k=(r['身份'],int(r['Tier']));cell=(r.get('环境',''),r[axis])
            assert cell not in counts[k];counts[k].add(cell)
        assert set(counts)==set(data) and all(len(x)==count for x in counts.values()),fname
    from model_scores import setting_damage_differences
    bridges=setting_damage_differences()
    shares={(r['人物'],int(r['等级'])):(r['环境'],float(r['场景内采用率'])) for r in read(HERE/'setting-shares.csv.gz')}
    numbers={(r['身份'],int(r['等级']),r['环境']):tuple(float(r['伤害'+s+'pp']) for s in ('混合','诗人')) for r in read(HERE/'score-level-net.csv.gz')}
    checked=0
    for (k,lv,env),x in numbers.items():
        if env!='标准' or k.endswith(' [已付款本职]'):continue
        who=k.removesuffix(' [关联出版物]');region,p=shares[who,lv]
        y=numbers[k,lv,'设定加权'];expected=bridges[k,lv,region][:2] if p else (0.,0.)
        assert all(abs(v-u-.05*p*d)<1e-7 for u,v,d in zip(x,y,expected)),('5% setting damage opportunity',k,lv)
        checked+=int(p>0)
    assert checked>=sum(p>0 for _,p in shares.values())
    printed=(HERE/'ranks.md').read_text('utf8')
    for t in range(1,5):
        text=printed.split('## T'+str(t)+' 子职\n',1)[1].split('\n## ',1)[0]
        cells=[line.strip().strip('|').split('|') for line in text.splitlines() if line.startswith('|')]
        observed=[float(m[1]) for row in cells if len(row)==8 and (m:=re.fullmatch(r'[^（）]+（([0-9.]+)）',row[4].strip()))]
        specified=sorted((float(r['综合定档分']) for (k,stage),r in data.items() if stage==t and r['书目条件']=='同书与必要依赖' and not ss[k].base),reverse=True)
        assert observed==specified,(t,len(observed),len(specified))
    assert all(r['处理依据']!='独立核对' for r in read(HERE/'ua-version-coverage.csv'))
    print('complete published tier rows',len(got),'including alternate-book profiles',len(data),'whole careers',len(curves))
    print(len(official),'independent official score matches;',len(paired),'same-book paired tier/environment cases;',checked,'verified setting damage integrations')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-only',action='store_true');a=parser.parse_args()
    fixed()
    if not a.source_only:
        results()
        if (HERE/'parity-run.json').is_file():
            from parity_release import verify_current
            print('已核验同条件复测发布',verify_current())
