"""Project the two measured parties through the frozen official scale; choose a whole-career environment once."""
from collections import Counter,defaultdict
from statistics import mean
from functools import cache,lru_cache
from math import isclose
from pathlib import Path
import argparse,csv,gzip,itertools,json,sys
from library import HERE,ROOT,TMP,CORE,catalogue,read,write
from settings import families,fraction
from prepare import FIELD,TRIAL,readzip,evidence_identity,paid_baseline,SHARES
sys.path.insert(0,str(FIELD))
from reference import FIELDS,LANES as WINDOWS
from missions import duties,ref_damage,WEIGHTS,CASES,EXPEND,guard_margin
from panels import AXES
from calibrate import project
from dpr.resource_matrix.model import LANES,CN,TIER_LEVELS,tier
from strength.function.gates import civil_independent
GROUPS=('五日','伤害','五轮守闸','先攻与豁免','其余战斗','情报','交涉','探索','补给','战役')
FTG={**{i:'五轮守闸' for i in range(3)},**{i:'先攻与豁免' for i in (3,4,5)},**{i:'其余战斗' for i in range(6,12)},
     12:'情报',13:'交涉',14:'探索',15:'补给',16:'战役'}
AXG=['其余战斗']*6+['情报','交涉','探索','补给','战役']
HIGHS=('常态伤害','第二个独立岗位','同回合双重见证')
def pair(o,alt,bard):
    q,b,h=duties(min(1,max(0,o)),min(1,max(0,alt)),min(1,max(0,bard)))
    return (q+b)/2,(q+h)/2
def samplepair(x,b,h,rep=None):
    a=[]
    for i in range(2):
        j=1-i;busy=x[i]-b[i]
        free=(x[i] if x[j]>b[j] else b[i])-b[i]
        bard=(x[i] if x[j]>h[j] else h[i])-(b[i] if b[j]>h[j] else h[i])
        a.append((50*(busy+free),50*(busy+bard)))
    return tuple(map(mean,zip(*a))) if rep is None else a[rep]
def add(out,group,p,w):
    for i in range(2):out[group][i]+=w*p[i]
def step2(x,y,f):return [a+f*(b-a) for a,b in zip(x,y)]
@cache
def setting_damage_differences(path=None):
    """One eight-window A minus G bridge, in team seat percentage points, for each eligible subject and site."""
    rows=defaultdict(dict)
    for r in read(path or HERE/'setting-damage-seat-bridge.csv.gz'):
        index=int(r['窗口']);key=(r['身份'],int(r['等级']),r['环境'])
        if index not in range(8) or index in rows[key]:raise ValueError(('repeated local damage opportunity',key,index))
        pair=tuple(float(r['设定'+s+'净增pp'])-float(r['通用'+s+'净增pp']) for s in ('混合','诗人'))
        if any(not -200<=x<=200 for x in pair):raise ValueError(('invalid paired seat difference',key,index,pair))
        repeats=[tuple(float(r[b+s+'差pp']) for s in ('混合','诗人')) for b in ('甲','乙')]
        if any(abs((repeats[0][j]+repeats[1][j])/2-pair[j])>1e-7 for j in (0,1)):
            raise ValueError(('local damage confirmation batches do not reproduce center',key,index))
        rows[key][index]=[*pair,*(y-x for replica in repeats for x,y in zip(pair,replica))]
    incomplete=[k for k,v in rows.items() if len(v)!=8]
    if incomplete:raise ValueError(('missing local encounter window',incomplete[:5]))
    return {k:tuple(map(mean,zip(*(v[i] for i in range(8))))) for k,v in rows.items()}
def source_dpr(historic=False,levels=None,core_only=False,release=None):
    f=HERE/'dpr-levels.csv.gz';digits={}
    if not historic:
        from official_func_damage_inputs import load as signed_damage,staged
        # The signed individual lanes stay usable as the full display publishes.
        # Duplicate numeric keys must agree to their original decimal precision.
        current=staged(release) if release is not None and Path(release).resolve()!=HERE.resolve() else None
        digits,receipt=current if current is not None else signed_damage(with_partial=True)
        comparable=set(CORE) if core_only else {s.key for s in catalogue()[0].values() if s.group in ('官方','EGW对照')}
        missing=[(k,lv,CN[lane]) for k in comparable for lv in (levels or range(1,21)) for lane in LANES if (k,lv,CN[lane]) not in digits]
        if missing:raise ValueError(('尚缺已签的 N/own 分项',len(missing),missing[:3]))
        return digits
    if historic:
        parents={*CORE}
        for r in read(HERE.parent/'dpr-class-matrix/official/profiles.csv.gz'):
            if r['身份'] not in parents:continue
            k=(r['身份'],int(r['等级']),r['分项']);v=digits.setdefault(k,[0.,0.]);w=float(r['中央权重'])
            v[0]+=w*float(r['N可归因%'])/100;v[1]+=w*float(r['own可归因%'])/100
    if f.is_file():
        for r in read(f):digits[r['身份'],int(r['等级']),r['分项']]=[float(r['N可归因%'])/100,float(r['own可归因%'])/100]
    return digits
def official_scores(historic,damage,tiers=None,core_only=False,updated=None):
    path=updated or HERE/'official-functional.csv'
    if not path.is_file() and not historic:raise ValueError('待完整官职企划 official-functional.csv')
    if path.is_file() and (not historic or (HERE/'dpr-levels.csv.gz').is_file()):
        from official_func_summary import damage_weights
        raw={};witness={}
        for row in read(path):
            k=row['身份'];t=int(row['Tier'])
            if (tiers is not None and t not in tiers) or (core_only and k not in CORE):continue
            vals=damage_weights(k,t,damage)
            groups={'五日':tuple(float(row['五日'+who+'贡献pp']) for who in ('混合','诗人')),
                '伤害':tuple(vals),'现场':tuple(float(row['十七岗位'+who+'贡献pp']) for who in ('混合','诗人')),
                '受控题':tuple(float(row['控制题'+who+'贡献pp']) for who in ('混合','诗人'))}
            raw[k,t]=groups;witness[k,t]=(row['资格上限'],row['高档见证'])
        return raw,witness
    rows=list(read(FIELD/'scores.csv'));raw={};gates={}
    for r in rows:
        t=int(r['Tier']);k=r['身份']
        raw[k,t]={'历次官方核算':tuple(float(r[v+'队净增pp']) for v in ('混合','诗人'))}
        gates[k,t]=r['资格上限'],r['高档见证']
    return raw,gates
def field_rows(data):return {(x[0],x[2],x[3],x[4]):tuple(x[-2:]) for x in data['data']}
def day_rows(raw):
    return {(r['key'],r['day'],r['shell']):r for r in raw['rows']}
def bunch(batch,region,lv):
    p=batch/region
    return [day_rows(readzip(p/f'day{n}'/f'level-{lv}.json.gz')) for n in (0,1)],field_rows(readzip(p/'field0'/f'level-{lv}.json.gz'))
@cache
def cleave_options():
    path=HERE/'cleave-published-cases.csv';out=defaultdict(list)
    if path.exists():
        for r in read(path):out[r['身份'],int(r['等级'])].append(r)
    return out
@lru_cache(maxsize=4)
def harm_samples(batch,lv):
    return [{(v[0],v[1]):v[2:4] for v in readzip(batch/'standard'/f'harm{i}'/f'level-{lv}.json.gz')['all']} for i in (0,1)]
@cache
def harm_parent_shares(batch,lv):
    shares=[readzip(batch/'standard'/f'harm{i}'/f'level-{lv}.json.gz').get('parentShares',{}) for i in (0,1)]
    if shares[0]!=shares[1]:raise ValueError(('different comparator careers between confirmations',lv))
    return shares[0]
def harm_cases(batch,lv,source,rep=None,expansion=None):
    h=harm_samples(batch,lv)
    shares=harm_parent_shares(batch,lv) if expansion is not None else {}
    inherited_sheets={}
    if shares and lv<3:
        from parity_preclass import inherited
        inherited_sheets=inherited()
    def actual(who,lane):
        if rep is not None:return list(h[rep][who,lane])
        return [mean((h[0][who,lane][j],h[1][who,lane][j])) for j in (0,1)]
    ss=catalogue()[0];out={}
    for k,lane in h[0]:
        raw=actual(k,lane)
        if expansion is not None and (k,lv,CN[lane]) in expansion:
            # Directly solved on the full character. These values already include
            # mastery, eligible book choices, and ownership of deployed attacks.
            out[k,lane]=expansion[k,lv,CN[lane]]
            continue
        who=evidence_identity(k);s=ss.get(who)
        if expansion is not None and k==who and (k,lv,CN[lane]) in source:
            out[k,lane]=source[k,lv,CN[lane]]
            continue
        if (lv,k) in inherited_sheets:
            out[k,lane]=source[inherited_sheets[lv,k],lv,CN[lane]]
            continue
        if s and s.cls in CORE:
            # Do not transfer a weapon rider to a stronger, incompatible spell route.
            # Preserve the verified parent route when a new independent route loses.
            inherited=source[s.cls,lv,CN[lane]]
            if k==s.cls:raw=list(inherited)
            else:
                parent=actual(s.cls,lane)
                if s.cls in shares:
                    from parity_branch_harm import NORMAL,PAID
                    price=shares[s.cls];parent=actual(s.cls+NORMAL,lane)
                    if price:parent=step2(parent,actual(s.cls+PAID,lane),price)
                raw=[min(1,max(base,new)) if new>p+1e-10 else max(0,base+min(0,new-p)) for base,new,p in zip(inherited,raw,parent)]
        if s and lane=='close_aoe':
            increment=[0.,0.]
            from casting_book import base_subject
            cleave_owner=base_subject(s.cls).key if s.group=='同书本职配对对照' else who
            for r in cleave_options().get((cleave_owner,lv),()):
                share=float(r['重武路径份额'])*float(r['可兑现阵形份额'])
                bare=float(r['无子职附伤%'])/100 if s.cls in CORE else 0.
                for i,field in enumerate(('N第二目标%','own第二目标%')):
                    added=float(r[field])/100
                    increment[i]+=share*(max(raw[i],added)-max(raw[i],min(added,bare)))
            raw=[min(1.,a+b) for a,b in zip(raw,increment)]
        out[k,lane]=raw
    return out
def common_damage(k,lv,t,harm):
    value=[0.,0.]
    for lane in LANES:
        label=CN[lane];expend=EXPEND[label[-2:]]
        vals=[pair(harm[k,lane][j],ref_damage(lv,lane),harm['Bard',lane][j]) for j in (0,1)]
        for team,amount in enumerate(step2(*vals,expend)):value[team]+=.05/6*amount
        for name,exposure,_ in WINDOWS[t-1]:
            if name==label:
                for team,amount in enumerate(vals[int(exposure)]):value[team]+=.05/8*amount
    return value
def compare_peers(x,roster,cls):
    others=sorted((v for k,v in roster.items() if k in CORE and k!=cls),reverse=True)
    return 100*(x-max(others[1],roster['Ref'],roster.get('Bard@fixed',roster['Bard'])))

def double_duty_margin(net_pp,delivery_pp,peer_net_pp):
    """All three deliveries are gains over the same party with the ordinary replacement."""
    if net_pp<25 or min(delivery_pp)<=1e-8:return 0.
    return net_pp-sorted(peer_net_pp,reverse=True)[1]
def base_cap(labels):
    if HIGHS[2] in labels and HIGHS[0] in labels and any(z in labels for z in ('三人先攻','三人豁免','关键一人豁免')):return 'S++'
    return 'S+' if labels else 'S'

def setting_grade_impacts(path,scores,decisions,scale,weighted_file=None):
    changes={(r['受评身份'],int(r['Tier'])):float(r['双队中央变化pp']) for r in read(weighted_file or HERE/'setting-damage-weighted-deltas.csv')}
    out=[]
    for k in sorted({k for k,t in changes} & set(decisions)):
        tiers=sorted(t for name,t,env in scores if name==k and env=='标准')
        standard={t:scores[k,t,'标准'] for t in tiers};local={t:scores[k,t,'设定加权'] for t in tiers}
        before={t:project(local[t]['net']-changes.get((k,t),0.),scale[t],local[t]['cap'])[1:] for t in tiers}
        n=sum(standard[t]['n'] for t in tiers)
        av_standard=sum(standard[t]['value']*standard[t]['n'] for t in tiers)/n
        av_local=sum(before[t][0]*standard[t]['n'] for t in tiers)/n
        old_env='设定加权' if av_local>av_standard+1e-10 else '标准'
        for t in tiers:
            a,band=before[t] if old_env=='设定加权' else (standard[t]['value'],standard[t]['rank'])
            last=scores[k,t,decisions[k]]
            out.append((k,t,changes.get((k,t),0.),old_env,decisions[k],before[t][0],local[t]['value'],a,band,last['value'],last['rank'],band!=last['rank']))
    write(path,['身份','Tier','当地阶段伤害对设定版净增pp','原生涯主版','实测后生涯主版','用通用窗口时设定分','配对后设定分','原主版分','原主版档','实测后主版分','实测后主版档','选定行是否换档'],out)
def perlevel(k,lv,legacy,days,field,harm,usages,scene='standard',bridge_file=None,*,current_peers=False):
    ss=catalogue()[0];s=ss[evidence_identity(k)];t=tier(lv);o=legacy[k];ref=legacy['Ref'];bard=legacy['Bard']
    parts=defaultdict(lambda:[0.,0.]);old=set();passed=set();functional=[];daycells=[];fieldchecks=[]
    fixed={q:legacy[q] for q in ('Ref',*CORE)}
    peers=None
    if current_peers:
        from parity_peer_inputs import load as peer_inputs
        peers=peer_inputs(lv,scene)
        fixed={q:peers['legacy'][q] for q in CORE}
        fixed.update({q:peers['legacy'][q] for q in ('Ref','Bard@fixed')})
    offsets=[[0.,0.],[0.,0.]]
    for d in range(5*(t-1),5*t):
        shells=[]
        for n in range(2):
            rows=[z[k,d,n] for z in days];shells.append(100*mean(r['gain'] for r in rows))
            for j,row in enumerate(rows):offsets[j][n]+=.1*(100*row['gain']-shells[-1])
        add(parts,'五日',shells,.1);daycells.append(shells)
    family_gaps={}
    for axis in range(11):
        name=AXES[axis];candidates=[]
        family_gaps[axis]=[]
        for j,wt in enumerate(CASES):
            x=o['panel'][axis][j];add(parts,AXG[axis],pair(x,ref['panel'][axis][j],bard['panel'][axis][j]),wt*WEIGHTS[name]/2)
            vs={q:r['panel'][axis][j] for q,r in fixed.items()}
            gap=compare_peers(x,vs,s.cls)
            family_gaps[axis].append(gap)
            candidates.append(gap if axis<6 or x>=.65 else 0)
        functional.append(sum(p*x for p,x in zip(CASES,o['panel'][axis])))
        if axis in (2,3) and sorted(candidates)[-2]>=20 or axis>=6 and sorted(candidates)[-2]>=25:old.add(name)
    parts['伤害']=common_damage(k,lv,t,harm);harms=[]
    for lane in LANES:
        phys=harm[k,lane]
        vs={x:harm[x,lane][0] for x in CORE};vs['Ref']=ref_damage(lv,lane)
        if peers is not None:
            # Every core entry in harm already carries the signed N for the
            # same personal-DPR generation as this score. The physical ledger
            # has one Bard N; the different paid solo field cards are separate.
            vs['Bard@fixed']=harm['Bard',lane][0]
        harms.append(compare_peers(phys[0],vs,s.cls))
    if scene!='standard':
        # The canonical standard task remains the common anchor. Only the
        # same-seat difference measured on the paired local and generic scenes contributes here.
        bridge=setting_damage_differences(bridge_file)
        if (k,lv,scene) not in bridge:raise ValueError(('untested local damage comparison',k,lv,scene))
        delta=bridge[k,lv,scene];add(parts,'伤害',delta[:2],.05)
        for j in (0,1):
            for n in (0,1):offsets[j][n]+=.05*delta[2+2*j+n]
    if sorted(harms)[-2]>=10:old.add(HIGHS[0]);passed.add(HIGHS[0])
    wardg=[]
    for sc in range(8):
        add(parts,'五轮守闸',pair(o['ward'][2*sc][0],ref['ward'][2*sc][0],bard['ward'][2*sc][0]),.02/8)
        vs={q:r['ward'][2*sc+1][1] for q,r in fixed.items()}
        wardg.append(compare_peers(o['ward'][2*sc+1][1],vs,s.cls))
    if guard_margin(wardg)>=10:old.add('守闸兼任')
    for j,(label,w) in enumerate((('三人先攻',.01),('三人豁免',.005),('关键一人豁免',.005))):
        margins=[]
        for wide in range(2):
            start=j*8+wide*4
            for which,share in ((0,.75),(2,.25)):
                ix=start+which;add(parts,'先攻与豁免',pair(o['alarm'][ix],ref['alarm'][ix],bard['alarm'][ix]),w*share/2)
            def m(i):return compare_peers(o['alarm'][i],{q:r['alarm'][i] for q,r in fixed.items()},s.cls)
            margins.append(.75*m(start+1)+.25*m(start+2))
        if min(margins)>=(20 if j==2 else 10):old.add(label)
    for i in range(6):
        group,w=('交涉',.005/2) if i<2 else ('战役',.005/4)
        add(parts,group,pair(o['civil'][i],ref['civil'][i],bard['civil'][i]),w)
    for label,indices,axis in (('抄签与口令',range(2),7),('连续签收',range(2,6),10)):
        independent=[compare_peers(o['civil'][i],{q:r['civil'][i] for q,r in fixed.items()},s.cls)
                     if o['civil'][i]>=.65 else 0 for i in indices]
        if civil_independent(independent,family_gaps[axis]):old.add(label)
    joint=[[],[]]
    for i in range(12):
        if not isinstance(o['joint'][i],list):continue
        margins=[compare_peers(o['joint'][i][j],{q:r['joint'][i][j] for q,r in fixed.items()},s.cls) for j in range(3)]
        joint[i//3%2].append(min(margins))
    if all(joint) and min(max(joint[0]),max(joint[1]),sorted(joint[0]+joint[1])[-2],sorted(harms)[-2])>=10:
        passed.add(HIGHS[2])
    def fd(ix,c,locked,minimum=0):
        x=mean(field[k,ix,c,locked]);vs={q:mean(field[q,ix,c,locked]) for q in (*CORE,'Ref')}
        if ('Bard@fixed',ix,c,locked) in field:vs['Bard@fixed']=mean(field['Bard@fixed',ix,c,locked])
        if peers is not None:
            for q in CORE:
                value=peers['field'][q,ix,c,locked]
                vs[q]=mean(value) if isinstance(value,(tuple,list)) else value
        return compare_peers(x,vs,s.cls) if x>=minimum else 0
    def witness(label,direct,bridge,cut,bcut,day_ok=True):
        ok=day_ok and (direct+1e-9>=cut or label in old and bridge+1e-9>=bcut)
        if ok:passed.add(label)
        fieldchecks.append((label,direct,bridge,cut,bcut,int(day_ok),int(ok)))
    for i,(f,w) in enumerate(FIELDS):
        for c in range(2):
            x=field[k,i,c,0];b=field['Ref',i,c,0];h=field.get(('Bard@fixed',i,c,0),field['Bard',i,c,0])
            central=samplepair(x,b,h);add(parts,FTG[i],central,w/2)
            for j in range(2):
                one=samplepair(x,b,h,j)
                for n in (0,1):offsets[j][n]+=w/2*(one[n]-central[n])
    shield=[[fd(i,c,1) for c in range(2)] for i in range(3)]
    direct=min(sorted(map(max,shield))[-2],max(v[0] for v in shield),max(v[1] for v in shield))
    witness('守闸兼任',direct,max(map(max,shield)),10,5)
    for i,label,cut in ((3,'三人先攻',10),(4,'三人豁免',10),(5,'关键一人豁免',20)):
        v=[fd(i,c,1) for c in range(2)];witness(label,min(v),max(v),cut,cut/2)
    ctl=[daycells[j][1] for j,i in enumerate(range(5*(t-1),5*t)) if '控反' in usages[i].get('tags',[])]
    for i,label in ((7,AXES[2]),(8,AXES[3])):
        v=[fd(i,c,0) for c in range(2)];witness(label,min(v),max(v),20,5,bool(ctl) and min(ctl)>0 and mean(ctl)>=10)
    for i,name in zip(range(12,17),AXES[6:]):
        v=[fd(i,c,0,.65) for c in range(2)];witness(name,min(v),max(v),25,5)
        if i in (13,16):witness('抄签与口令' if i==13 else '连续签收',0,max(v),25,5)
    # Both independent assignments must beat the second unrelated class in
    # each party. A separate mark is needed for the physical+passive dual role.
    dual=[]
    for j,day in enumerate(range(5*(t-1),5*t)):
        if '双岗' not in usages[day].get('tags',[]):continue
        qs=[]
        for sh in range(2):
            x=daycells[j][sh]
            competitors=(other for other in CORE if other!=s.cls)
            others=(peers['day'][other,day,sh] if peers is not None else
                    100*mean(z[other,day,sh]['gain'] for z in days) for other in competitors)
            delivered=(100*mean(z[k,day,sh]['means'][n]-z['Ref',day,sh]['means'][n] for z in days) for n in (3,4,5))
            qs.append(double_duty_margin(x,delivered,others))
        dual.append(min(qs))
    if sum(v>=10 for v in dual)>=2:passed.add(HIGHS[1])
    return dict(parts=dict(parts),fields=functional,gates=sorted(passed),proof=fieldchecks,offsets=offsets)

def run(a):
    ss,missing,_=catalogue()
    if missing:raise ValueError(missing)
    scale={int(r['Tier']):tuple(float(r[c]) for c in ('净增中心pp','档序中心','每pp斜率')) for r in read(FIELD/'conversion.csv')}
    allowed_tiers={tier(lv) for lv in a.levels}
    all_needed=[lv for n,(lo,hi) in enumerate(TIER_LEVELS,1) if n in allowed_tiers for lv in range(lo,hi+1)]
    from parity_score_inputs import expansion_lanes,published_percentages
    expansion_file=getattr(a,'extension_dpr',None)
    personal=getattr(a,"signed_personal",None)
    official_exact={};expansion_exact={};inherited_exact={}
    if personal is not None:
        if a.prior or expansion_file:raise ValueError("personal-DPR rows must come from one measured generation")
        official_exact,expansion_exact=personal
        source,extension=({k:(float(v[0])/100,float(v[1])/100) for k,v in book.items()} for book in personal)
    else:
        source=source_dpr(a.prior,all_needed,a.expanded_only,getattr(a,"official_dpr",None))
        extension=expansion_lanes(expansion_file) if expansion_file else None
        if expansion_file and not a.prior:
            from official_func_damage_inputs import load as official_physical,staged
            folder=getattr(a,"official_dpr",None)
            signed=staged(folder,raw_percentages=True) if folder else None
            official_exact=(signed or official_physical(with_partial=False,raw_percentages=True))[0]
            expansion_exact=published_percentages(expansion_file)
    if extension is not None and not a.prior:
        from parity_preclass import inherited
        inherited_exact=inherited()
    bridge_file=getattr(a,'regional_bridge',None)
    official,official_gates=official_scores(a.prior,source,allowed_tiers,a.expanded_only,getattr(a,'official_functional',None))
    uses=json.loads((TRIAL.parent/'cards.json').read_text('utf8'))['cards']
    base=Path(a.input);batch=base/'batches'/a.label
    if base.name=='final-production' and not (a.expanded_only or a.partial or a.prior):
        revisions=list(read(HERE/'spell-growth-final-inputs-production.csv'))
        if {int(r['等级']) for r in revisions if r.get('法术涌动身份数')=='1'}!=set(range(7,21)):
            raise ValueError('尚待将奥术序会共用的一次高环施法归并至最终人物与场测数据')
    levels=sorted(set(a.levels));aggregates=defaultdict(list);rawdamage=[];proof=[];axisproof=[];validation=[];via=Counter();level_nets=[]
    for lv in levels:
        t=tier(lv);legacy=readzip(base/'legacy'/f'level-{lv}.json.gz');raws=harm_cases(batch,lv,source,expansion=extension)
        damage_repeats=[harm_cases(batch,lv,source,j,extension) for j in (0,1)]
        standard,field=bunch(batch,'standard',lv)
        current=set(k[0] for k in standard[0]) - {'Ref'}
        if not a.partial:
            required={s.key for s in ss.values() if s.limit>=lv and s.group not in ('官方','EGW对照','旧中文档案对照','同书本职配对对照')}
            assert required<=current and required<=set(legacy),(lv,required-current,required-set(legacy))
        cache={'standard':(standard,field)};level={}
        for k in sorted(current,key=lambda k:(k not in CORE,k)):
            s=ss.get(evidence_identity(k))
            if not s or s.group in ('旧中文档案对照','同书本职配对对照') or k not in legacy:continue
            if a.expanded_only and s.group in ('官方','EGW对照') and s.key not in CORE:continue
            if s.limit<lv:raise ValueError(('unpublished',k,lv))
            std=perlevel(k,lv,legacy,standard,field,raws,uses,current_peers=getattr(a,'current_peers',False))
            replicas=[common_damage(k,lv,t,by_seed) for by_seed in damage_repeats]
            midpoint=tuple(map(mean,zip(*replicas)))
            region,_=families(s.key);p=fraction(s.key,lv)
            adjusted=std
            if p:
                if region not in cache:cache[region]=bunch(batch,region,lv)
                ds,fs=cache[region];adapt=perlevel(k,lv,legacy,ds,fs,raws,uses,region,bridge_file,
                                                   current_peers=getattr(a,'current_peers',False))
                blended={g:step2(std['parts'][g],adapt['parts'][g],p) for g in GROUPS}
                # Interpolate actual conditional test margins before applying cutoffs.
                gates=set()
                for u,v in zip(std['proof'],adapt['proof'],strict=True):
                    assert u[0]==v[0]
                    direct=(1-p)*u[1]+p*v[1];bridge=(1-p)*u[2]+p*v[2]
                    if u[5] and v[5] and (direct+1e-9>=u[3] or u[6] and v[6] and bridge+1e-9>=u[4]):gates.add(u[0])
                gates.update((set(std['gates'])&set(adapt['gates']))&set(HIGHS))
                adjusted=dict(parts=blended,gates=sorted(gates),fields=std['fields'],offsets=[step2(std['offsets'][j],adapt['offsets'][j],p) for j in range(2)])
                via[region]+=1
            for label,item in (('标准',std),('设定加权',adjusted)):
                shifts=[[item['offsets'][j][n]+replicas[j][n]-midpoint[n] for n in (0,1)] for j in (0,1)]
                aggregates[k,t,label].append((lv,item['parts'],set(item['gates']),shifts))
                grouped=[v for g in GROUPS for v in item['parts'][g]]
                level_nets.append((k,lv,t,label,p,*(sum(grouped[j::2]) for j in (0,1)),*grouped))
            for lane in LANES:
                exact=expansion_exact.get((k,lv,CN[lane]))
                recorded=official_exact.get((k,lv,CN[lane])) or official_exact.get((inherited_exact.get((lv,k)),lv,CN[lane]))
                values=recorded or (exact[:2] if exact else [v*100 for v in raws[k,lane]])
                rawdamage.append((k,lv,t,CN[lane],*values))
            axisproof.extend((k,lv,t,AXES[i],v) for i,v in enumerate(std['fields']))
            proof.extend((k,lv,t,*x) for x in std['proof']);level[k]=std
        validation.append((lv,len(current),len(legacy),len(field),','.join(sorted(cache))))
    scores={};archived={};blocks={}
    for (k,t,env),entries in aggregates.items():
        if k.endswith(' [已付款本职]'):continue
        s=ss[evidence_identity(k)];start,end=TIER_LEVELS[t-1]
        needed=list(range(start,min(end,s.limit)+1));actual=[z[0] for z in entries]
        if not a.partial and actual!=needed:raise ValueError((k,t,env,actual,needed))
        weights=list(zip(*[[sum(z[1][g][n] for g in GROUPS) for n in range(2)] for z in entries]))
        raw=list(map(mean,weights));parts={g:[mean(z[1][g][n] for z in entries) for n in range(2)] for g in GROUPS}
        vote=Counter(tag for z in entries for tag in z[2]);labels=set(lab for lab,n in vote.items() if n>len(entries)/2)
        cap=base_cap(labels)
        drift=[mean(mean(z[3][j]) for z in entries) for j in range(2)]
        if s.cls in CORE and (s.cls,t) in official:
            anchor=official[s.cls,t]
            paid=paid_baseline(s.cls)
            sample=aggregates[paid if k!=s.cls and (paid,t,'标准') in aggregates else s.cls,t,'标准']
            parent=[mean(sum(z[1][g][n] for g in GROUPS) for z in sample) for n in range(2)]
            revised=[sum(values[n] for values in anchor.values()) for n in range(2)]
            correction=[a-b for a,b in zip(revised,parent)];raw=[a+b for a,b in zip(raw,correction)]
            parts['官方底盘校准']=correction
            drift=[v-mean(mean(z[3][j]) for z in sample) for j,v in enumerate(drift)]
            equivalent=all(all(abs(z[1][g][n]-baseline[1][g][n])<1e-10 for n in (0,1) for g in GROUPS)
                           for z,baseline in zip(entries,sample,strict=True))
            if k in CORE or equivalent:
                cap,stored=official_gates[s.cls,t];labels={lab.strip() for lab in str(stored).split('/') if lab.strip()}
        q=mean(raw);pure,value,letter=project(q,scale[t],cap)
        scores[k,t,env]=dict(value=value,rank=letter,net=q,party=raw,cap=cap,proof='、'.join(sorted(labels)),n=len(entries),
                             repeats=[project(q+x,scale[t],cap)[1:] for x in drift] if k not in CORE else ())
        blocks[k,t,env]=parts
    for (k,t),data in official.items():
        if k not in ss or k in CORE or ss[k].group not in ('官方','EGW对照'):continue
        if not any(tier(z)==t for z in levels):continue
        shell=[sum(v[j] for v in data.values()) for j in (0,1)];q=mean(shell);cap,tags=official_gates[k,t];_,value,rank=project(q,scale[t],cap)
        for env in ('标准','设定加权'):
            if env=='设定加权' and any(fraction(k,lv)>0 for lv in range(TIER_LEVELS[t-1][0],TIER_LEVELS[t-1][1]+1)):
                if (k,t,env) not in scores:raise ValueError(('official setting curve needs its own run',k,t))
                continue
            scores[k,t,env]=dict(value=value,rank=rank,net=q,party=shell,cap=cap,proof=tags,n=TIER_LEVELS[t-1][1]-TIER_LEVELS[t-1][0]+1)
            blocks[k,t,env]=data
    decisions={};summary=[];components=[];curves=[];sensitivity=[];career_repeats={}
    for k in sorted({k for k,t,e in scores}):
        tiers=sorted({t for who,t,e in scores if who==k})
        def career(env):
            matched=[scores[k,t,env] for t in tiers];return sum(row['value']*row['n'] for row in matched)/sum(row['n'] for row in matched)
        standard=career('标准');weighted=career('设定加权')
        use='设定加权' if weighted>standard+1e-10 else '标准'
        other='标准' if use=='设定加权' else '设定加权';decisions[k]=use
        sourcekey=k.removesuffix(' [关联出版物]');s=ss[sourcekey]
        for t in tiers:
            center=scores[k,t,use];alt=scores[k,t,other]
            summary.append((k,s.cls,s.cn,s.source,s.group,t,center['n'],use,center['rank'],center['value'],center['net'],*center['party'],center['cap'],center['proof'],
                            scores[k,t,'标准']['rank'],scores[k,t,'标准']['value'],scores[k,t,'设定加权']['rank'],scores[k,t,'设定加权']['value'],standard,weighted,
                            '关联书对照' if k!=sourcekey else '同书与必要依赖'))
            for env in ('标准','设定加权'):
                q=scores[k,t,env]
                if q.get('repeats'):
                    first,second=q['repeats'];sensitivity.append((k,t,env,q['value'],q['rank'],*first,*second,first[1]!=second[1]))
                for gr,v in blocks[k,t,env].items():components.append((k,t,env,gr,*v,mean(v)))
                assert abs(mean(map(sum,zip(*blocks[k,t,env].values())))-q['net'])<1e-8
        def career_repeat(env,j):
            group=[scores[k,t,env] for t in tiers]
            return sum((q['repeats'][j][0] if q.get('repeats') else q['value'])*q['n'] for q in group)/sum(q['n'] for q in group)
        endpoints=[(career_repeat('标准',j),career_repeat('设定加权',j)) for j in (0,1)]
        career_repeats[k]=[('设定加权' if v>u+1e-10 else '标准') for u,v in endpoints]
        curves.append((k,use,standard,weighted,s.limit,*endpoints[0],career_repeats[k][0],*endpoints[1],career_repeats[k][1]))
    def choice_note(k):
        flags=[]
        if any(v!=decisions[k] for v in career_repeats[k]):flags.append('确认样本')
        alt=k.removesuffix(' [关联出版物]') if k.endswith(' [关联出版物]') else k+' [关联出版物]'
        if alt in decisions and decisions[k]!=decisions[alt]:flags.append('关联书')
        return '选版敏感（'+'、'.join(flags)+'）' if flags else ''
    curves=[(*r,choice_note(r[0])) for r in curves]
    summary=[(*r,choice_note(r[0]),scores[r[0],r[5],'标准']['cap'],scores[r[0],r[5],'设定加权']['cap']) for r in summary]
    if not a.partial:
        wanted={(s.key,t) for s in ss.values() if s.group not in ('旧中文档案对照','同书本职配对对照') and (not a.expanded_only or s.key in CORE or s.group not in ('官方','EGW对照')) for t,(lo,hi) in enumerate(TIER_LEVELS,1) if lo<=s.limit}
        got={(r[0],r[5]) for r in summary if r[21]=='同书与必要依赖'}
        if wanted!=got:raise ValueError(('published roster mismatch',wanted-got,got-wanted))
    preview=a.prior or a.partial or a.expanded_only
    destination=(a.output or (base/'preview' if preview else HERE)).resolve()
    destination.mkdir(parents=True,exist_ok=True)
    prefix=str(destination)+'/'+('preview-' if preview else '')
    write(prefix+'scores.csv','身份 本职 名称 来源 范围 Tier 本阶出版等级数 主版本 综合档 综合定档分 最终扩展净增pp 混合队净增pp 诗人队净增pp 资格上限 高档见证 标准档 标准分 设定加权档 设定加权分 生涯标准分 生涯设定加权分 书目条件 选版敏感性 标准资格上限 设定资格上限'.split(),summary)
    setting_grade_impacts(prefix+'setting-damage-grade-impact.csv',scores,decisions,scale,getattr(a,'regional_deltas',None))
    write(prefix+'components.csv.gz','身份 Tier 环境 模块 混合贡献pp 诗人贡献pp 中央贡献pp'.split(),components)
    write(prefix+'functional-levels.csv.gz','身份 等级 Tier 受控分项 实际达成比例'.split(),axisproof)
    if official_exact:
        existing={(k,lv,n) for k,lv,t,n,*v in rawdamage}
        for (k,lv,n),v in sorted(official_exact.items()):
            if (k,lv,n) not in existing and lv in levels and k in ss and ss[k].group in ('官方','EGW对照'):
                rawdamage.append((k,lv,tier(lv),n,*v))
    write(prefix+'damage-levels.csv.gz','身份 等级 Tier 分项 N可归因% own可归因%'.split(),rawdamage)
    write(prefix+'gate-evidence.csv.gz','身份 等级 Tier 见证 现场直接pp 复现pp 门槛pp 辅证pp 同日前提 通过'.split(),proof)
    write(prefix+'career-environments.csv','身份 主版本 生涯标准分 生涯设定加权分 出版等级上限 甲批生涯标准分 甲批生涯设定分 甲批主版本 乙批生涯标准分 乙批生涯设定分 乙批主版本 选版敏感性'.split(),curves)
    write(prefix+'run-cells.csv','等级 已测身份数 受控题身份数 双种子岗位单元 环境'.split(),validation)
    write(prefix+'repeatability.csv','身份 Tier 环境 综合分 档 甲批分 甲批档 乙批分 乙批档 跨档'.split(),sensitivity)
    write(prefix+'score-level-net.csv.gz',['身份','等级','Tier','环境','专属场景内份额','混合实测净增pp','诗人实测净增pp',*(g+team+'pp' for g in GROUPS for team in ('混合','诗人'))],level_nets)
    print(f'{len(summary)} tier rows, {len(decisions)} careers including separately paid book variants; settings {dict(via)}')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path);ap.add_argument('--label')
    ap.add_argument('--levels',nargs='+',type=int,default=list(range(1,21)));ap.add_argument('--prior',action='store_true');ap.add_argument('--partial',action='store_true')
    ap.add_argument('--expanded-only',action='store_true',help='Evaluate all current expansion-class stages against the 13 signed original bases.')
    ap.add_argument('--output',type=Path)
    ap.add_argument('--extension-dpr',type=Path,help='A complete same-process expansion class DPR ledger')
    ap.add_argument('--regional-bridge',type=Path)
    ap.add_argument('--regional-deltas',type=Path)
    ap.add_argument('--official-functional',type=Path,help='Updated official day/field/control terms and qualification caps')
    cli=ap.parse_args()
    current=(HERE/'parity-run.json').is_file() and not cli.prior
    if cli.input is None:
        cli.input=(TMP/'parity/production') if current else TMP/'final-production'
    if current and cli.input.resolve()==(TMP/'parity/production').resolve():
        from parity_obligations import label as current_label
        cli.label=cli.label or current_label(TMP/'parity','production')
        cli.current_peers=True;cli.official_dpr=HERE
        cli.extension_dpr=cli.extension_dpr or HERE/'extension-damage-levels.csv.gz'
        cli.regional_bridge=cli.regional_bridge or HERE/'setting-damage-seat-bridge.csv.gz'
        cli.regional_deltas=cli.regional_deltas or HERE/'setting-damage-weighted-deltas.csv'
        cli.official_functional=cli.official_functional or HERE/'official-functional.csv'
    cli.label=cli.label or 'complete'
    run(cli)

