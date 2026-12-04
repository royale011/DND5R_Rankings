"""Re-certify Holy Nova with the paid SCC Bard card and an independent physical dice store."""
import argparse,csv,gzip,json,math,os,sqlite3,subprocess,sys,time
from pathlib import Path
from official_damage import ROOT
sys.path.insert(0,str(ROOT))
from official_damage_nova_pair import SUBJECTS,obsolete_spell_off
from official_damage_barbs_inputs import entry,key_digest,original as prior_levels,OLD_RULES,OLD_DICE
from official_damage_barbs_actions import patched
from official_damage_barbs_kernel import Stream,program
import official_damage_barbs_run as physical
from official_damage_personal import evaluate
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import CN,LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.deployment import preparation
from barbs_inputs import WORK,packed,save
from barbs_named_jobs import jdump
from library import HERE,write
DEST=WORK/'nova-personal'

def input_menus(lv,mode):
    if mode=='off':obsolete_spell_off()
    original={q:engine.native('Bard',lv,q) for q in LANES}
    for opt,w in probabilities('Bard',lv,None).items():
        if not w:continue
        ports=measure.make_portfolios('Bard',lv,None,opt,original);scope=preparation('Bard',lv,None,opt)
        signs=measure.lane_keys(ports,scope)
        values={l:key_digest([repr(signs[l]),repr(signs[l.replace('aoe','burst')]) if l.endswith('aoe') else '']) for l in LANES}
        yield opt,w,ports,scope,values

def signatures(lv,mode):
    out={opt:{'weight':w,'lanes':sign} for opt,w,_,_,sign in input_menus(lv,mode)}
    jdump(DEST/'inputs'/f'{mode}-{lv}.json',out)

def outside_values(lv,rules,dice):
    stage=DEST/(rules[:16]+'-'+dice[:16])
    output=stage/f'off-only-{lv}.json.gz'
    if output.is_file():return packed(output)
    path,iv=program()
    if physical.stamp()!=rules or iv!=dice:raise ValueError('出生证明与当前SCC程序不同')
    signed={m:json.loads((DEST/'inputs'/f'{m}-{lv}.json').read_text('utf8')) for m in ('on','off')}
    pool={};stream=Stream(path);original=physical.SCRATCH
    try:
        physical.SCRATCH=stage/'local-dice';store=physical.Store('Bard',lv,stream,dice)
    finally:physical.SCRATCH=original
    donor=original/('dice-'+dice[:16])/f'Bard-{lv}.sqlite3'
    if donor.is_file():store.priors.append(sqlite3.connect(donor.as_uri()+'?mode=ro',uri=True,timeout=90))
    try:
        for opt,w,ports,scope,offsign in input_menus(lv,'off'):
            for lane in LANES:
                h=offsign[lane];assert h==signed['off'][opt]['lanes'][lane]
                if h==signed['on'][opt]['lanes'][lane]:continue
                key=lane+'|'+h
                if key not in pool:
                    with patched('Bard',lv,True,'Dissonant Whispers'):pool[key]=evaluate('Bard',lv,lane,ports,scope,store)
    finally:store.close();stream.close()
    save(output,{'rules':rules,'dice':dice,'values':pool})
    return {'rules':rules,'dice':dice,'values':pool}

def paid_source(lv,rules,dice):
    name=key_digest('Bard')[:18]+f'-{lv}.json.gz'
    folder='personal-'+rules[:16]
    main=physical.SCRATCH/folder/name
    other=DEST/(rules[:16]+'-'+dice[:16])/'private-on'/folder/name
    while not main.is_file() and not other.is_file():time.sleep(30)
    if main.is_file() and other.is_file():
        a,b=packed(main),packed(other)
        fields=lambda p:{(o,lane):(w,old,new,signature) for o,w,lane,old,new,kind,signature in p['parts']}
        if a['levels']!=b['levels'] or fields(a)!=fields(b):raise ValueError(('两次正式开术测量不同',lv))
    return main if main.is_file() else other

def measure_off(lv,rules,dice):
    if physical.stamp()!=rules:raise ValueError(('个人规则修订已变化',physical.stamp(),rules))
    path,iv=program()
    if iv!=dice:raise ValueError(('个人骰核修订已变化',iv,dice))
    stage=DEST/(rules[:16]+'-'+dice[:16]);old_root=physical.SCRATCH
    full=paid_source(lv,rules,dice)
    official=packed(full)
    if (official['rules'],official['dice'],official['who'],official['payer'])!=(rules,dice,'Bard','Dissonant Whispers'):raise ValueError(('上游不是指定本职付费分片',full))
    high={(o,l):(w,old,new) for o,w,l,old,new,kind,h in official['parts']}
    signed={m:json.loads((DEST/'inputs'/f'{m}-{lv}.json').read_text('utf8')) for m in ('on','off')}
    if signed['on'].keys()!=signed['off'].keys():raise ValueError(('开关影响了生涯选择',lv))
    prefile=stage/f'off-only-{lv}.json.gz';pre=packed(prefile) if prefile.is_file() else {}
    if pre and (pre['rules'],pre['dice'])!=(rules,dice):raise ValueError(prefile)
    cells={};cache={tuple(k.split('|',1)):value for k,value in pre.get('values',{}).items()};stream=Stream(path)
    try:
        physical.SCRATCH=stage/'local-dice';store=physical.Store('Bard',lv,stream,dice)
    finally:physical.SCRATCH=old_root
    parent=old_root/('dice-'+dice[:16])/f'Bard-{lv}.sqlite3'
    if parent.is_file():store.priors.append(sqlite3.connect(parent.as_uri()+'?mode=ro',uri=True,timeout=90))
    try:
        for opt,w,ports,scope,offsign in input_menus(lv,'off'):
            for lane in LANES:
                pick=(opt,lane);weight,old,new_on=high[pick]
                assert weight==w==signed['on'][opt]['weight']==signed['off'][opt]['weight']
                h=offsign[lane];assert h==signed['off'][opt]['lanes'][lane]
                if h==signed['on'][opt]['lanes'][lane]:
                    without=new_on;basis='关闭后本栏、同目标动作及部署候选完全同形'
                else:
                    k=lane,h
                    if k not in cache:
                        with patched('Bard',lv,True,'Dissonant Whispers'):
                            cache[k]=evaluate('Bard',lv,lane,ports,scope,store)
                    without=cache[k];basis='关闭新星后独立生成本人和拟像菜单；同一SCC规则与8192次入围投骰'
                cells.setdefault(lane,[]).append([opt,w,old,new_on,without,basis,signed['on'][opt]['lanes'][lane],h])
    finally:store.close();stream.close()
    values={}
    for l,parts in cells.items():
        on=[math.fsum(p[1]*p[3][j] for p in parts) for j in range(4)]
        off=[math.fsum(p[1]*p[4][j] for p in parts) for j in range(4)]
        if on!=official['levels'][l]['conditional']:raise ValueError(('不能精确还原正式SCC端点',lv,l,on,official['levels'][l]['conditional']))
        values[l]={'on':on,'off':off,'n':len(parts),'rematched':sum(p[6]!=p[7] for p in parts)}
    save(stage/f'Bard-{lv}.json.gz',{'rules':rules,'dice':dice,'source':str(full.relative_to(ROOT)),'share':official['share'],'cells':cells,'lanes':values})

def bard_summary(rules,dice):
    stage=DEST/(rules[:16]+'-'+dice[:16]);out=[];signs={};rechecks=0
    from barbs_named_engine import sha
    for lv in range(10,21):
        file=stage/f'Bard-{lv}.json.gz';sig=sha(file);signs[str(lv)]=sig;data=packed(file)
        if (data['rules'],data['dice'])!=(rules,dice):raise ValueError(file)
        for lane,v in data['lanes'].items():
            a,b=v['on'][:2];x,y=v['off'][:2]
            out.append(['Bard',lv,lane,data['share'],a,b,x,y,a-x,b-y,v['rematched'],sig]);rechecks+=v['rematched']
    f=HERE/'official-barbs-nova-bard.csv.gz'
    write(f,['身份','等级','lane','实际选银光份额','付价N开%','付价own开%','付价N关%','付价own关%','N开减关pp','own开减关pp','候选变化的固定构筑 / 重投','分级收据SHA256'],out)
    jdump(HERE/'official-barbs-nova-bard-run.json',dict(rules=rules,dice=dice,levels=list(range(10,21)),observations=len(out),
        changed_card_lane_inputs=rechecks,max_n_own_delta=max(max(abs(r[8]),abs(r[9])) for r in out),table=f.name,table_sha256=sha(f),
        parts=signs,source_pattern='tmp/published-coverage/barbs/nova-personal/'+stage.name+'/Bard-{lv}.json.gz'))

def original_asset(name):
    try:
        from official_damage_barbs_parent import asset
    except ModuleNotFoundError as exc:
        if exc.name!='official_damage_barbs_parent':raise
        return HERE/name
    return Path(asset(name))

def collect(rules,dice):
    bard_summary(rules,dice)
    stage=DEST/(rules[:16]+'-'+dice[:16])
    from barbs_named_engine import sha
    source={};signed=json.loads(original_asset('dpr-run.json').read_text('utf8'))
    if (signed['rules'],signed['dice'])!=(OLD_RULES,OLD_DICE):raise ValueError('需读取指定原签个人底数')
    for n in ('dpr-levels.csv.gz','dpr-nova-off-levels.csv.gz'):
        if sha(original_asset(n))!=signed['sha256'][n]:raise ValueError(('原签个人底数哈希不符',n))
    with gzip.open(original_asset('dpr-nova-off-levels.csv.gz'),'rt',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):source[row['身份'],int(row['等级']),row['分项']]=row
    with gzip.open(original_asset('dpr-levels.csv.gz'),'rt',encoding='utf-8-sig') as f:
        enabled={(r['身份'],int(r['等级']),r['lane']):r for r in csv.DictReader(f)}
    out=[]
    for who in SUBJECTS:
        for lv in range(1,21):
            rate,payers,why=entry(who,lv)
            if rate and who!='Bard':raise ValueError(('原诺瓦见证另有实际收费卡',who,lv,rate))
            new=packed(stage/f'Bard-{lv}.json.gz') if who=='Bard' and lv>=10 else {}
            for lane in LANES:
                label=CN[lane]
                r=source.get((who,lv,label)) or source.get((who,lv,lane))
                if r is None:raise ValueError((who,lv,lane,label))
                original_on=[float(enabled[who,lv,lane][m]) for m in ('N可归因%','own可归因%')]
                original_off=[float(r[m]) for m in ('N可归因%','own可归因%')]
                val=new.get('lanes',{}).get(lane)
                if val:
                    paid_on,paid_off=val['on'][:2],val['off'][:2];factor=rate
                    m_on=[a if a==b else math.fsum(((1-factor)*a,factor*b)) for a,b in zip(original_on,paid_on)]
                    m_off=[a if a==b else math.fsum(((1-factor)*a,factor*b)) for a,b in zip(original_off,paid_off)]
                    paid_file=paid_source(lv,rules,dice)
                    central=packed(paid_file)['levels'][lane]['mixed'][:2]
                    if m_on!=central:raise ValueError(('未还原正式银光混合端点',lv,lane,m_on,central))
                    proof='已付卡逐项与当前SCC端点完全返算；'+str(val['rematched'])+'个候选签名不同的固定卡按关闭新星独立实测'
                elif who=='Bard' and rate:
                    f=paid_source(lv,rules,dice)
                    own=packed(f);assert own['rules']==rules and own['dice']==dice
                    paid_on=paid_off=own['levels'][lane]['conditional'][:2];m_on=m_off=own['levels'][lane]['mixed'][:2]
                    proof='10级魔法奥秘前本次诗人卡没有新星；使用当前已签银光个人端点，两种新星状态严格同形'
                else:
                    paid_on=paid_off=['',''];m_on=original_on;m_off=original_off;proof='当前实选SCC份额为零，原新星开关全精度证据直接复用'
                out.append([who,lv,lane,rate,*paid_on,*paid_off,*m_on,*m_off,m_on[0]-m_off[0],m_on[1]-m_off[1],proof,rules,dice])
    write('official-barbs-nova-dpr.csv',['身份','实际等级','lane','实选银光份额','已选银光N新星开%','已选银光own新星开%','已选银光N新星关%','已选银光own新星关%','混合N新星开%','混合own新星开%','混合N新星关%','混合own新星关%','N差pp','own差pp','依据','规则签名','骰核签名'],out)
    assert len(out)==600
    from io import BytesIO
    from zipfile import ZipFile,ZipInfo,ZIP_STORED
    from library import write_bytes
    import hashlib
    memory=BytesIO()
    with ZipFile(memory,'w',compression=ZIP_STORED) as archive:
        for lv in range(10,21):
            f=stage/f'Bard-{lv}.json.gz';info=ZipInfo(f'Bard/{lv}.json.gz',date_time=(1980,1,1,0,0,0));archive.writestr(info,f.read_bytes())
    blob=memory.getvalue();name='official-barbs-nova-profiles.zip';write_bytes(HERE/name,blob)
    report=HERE/'official-barbs-nova-dpr.csv'
    jdump(HERE/'official-barbs-nova-run.json',{'rules':rules,'dice':dice,'oldRules':OLD_RULES,'oldDice':OLD_DICE,'identities':list(SUBJECTS),'observations':600,
        'archive':name,'archiveSHA256':hashlib.sha256(blob).hexdigest(),'table':report.name,'tableSHA256':sha(report),
        'paidBardSummary':{'file':'official-barbs-nova-bard-run.json','sha256':sha(HERE/'official-barbs-nova-bard-run.json')},
        'originalControl':{'file':'dpr-nova-off-levels.csv.gz','sha256':signed['sha256']['dpr-nova-off-levels.csv.gz']}})
    print('五身份、600格，N/own的最大开关差',max(max(abs(r[12]),abs(r[13])) for r in out),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=('sign','prescore','off','summary','collect'));p.add_argument('--level',type=int);p.add_argument('--mode',choices=('on','off'));p.add_argument('--rules');p.add_argument('--dice');a=p.parse_args()
    if a.command=='sign':signatures(a.level,a.mode)
    elif a.command in ('prescore','off'):
        from barbs_fixed_service import lock_cell
        phase=DEST/(a.rules[:16]+'-'+a.dice[:16])
        with lock_cell(phase/'locks'/str(a.level)):
            if not (phase/f'Bard-{a.level}.json.gz').is_file():
                if a.command=='prescore':outside_values(a.level,a.rules,a.dice)
                else:measure_off(a.level,a.rules,a.dice)
    elif a.command=='summary':bard_summary(a.rules,a.dice)
    else:collect(a.rules,a.dice)
