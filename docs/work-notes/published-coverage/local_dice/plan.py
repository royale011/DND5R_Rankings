"""Strict limited save/automatic MC plans; identical u32 cutoffs for CPU and OpenCL."""
from functools import lru_cache
from array import array
import math
import struct
import sys

MASK=0xffffffff;U=1<<32;JW=16;EW=20;OW=15
JKEY=set('target turns salt boon luck head lr countWeapons actorReport report trajectory paralyzed sccNamedLR'.split())
META=set('castSpell cantrip spell selfForm ownerForm deployedActor simulacrumActor pet classCompanion'.split())
EKEY=META|set('kind dice flat dc stat half targets target scc damageMultiplier savePenaltyDie savePenaltyChance firstSaveFailProbability saveDisadv saveAdv saveReroll teamDexDisadvMask teamSaveDisadvMask teamAutoFailMask newOwnerTurn sccAutomatic'.split())
ABIL=('str','dex','con','int','wis','cha')

def ok(j):
    turns=j.get('turns',());t=j.get('target',{});ev=[e for tr in turns for e in tr]
    if set(j)-JKEY or not 1<=len(turns)<=3 or not ev or any(len(x)>64 for x in turns):return False
    for field in ('boon','luck','head','countWeapons','actorReport','report','trajectory','paralyzed','sccNamedLR'):
        if field in j and (type(j[field]) not in (bool,int) or j[field] not in (0,1)):return False
    if type(j.get('salt')) is not int or not 0<=j['salt']<=MASK or type(j.get('lr',0)) is not int or not 0<=j.get('lr',0)<=255:return False
    if not 1<=t.get('count',0)<=3 or type(t.get('hp')) is not int or not 1<=t['hp']<=100000:return False
    if type(t.get('count')) is not int or any(type(t.get('saves',{}).get(a)) not in (int,float) or not -256<=t['saves'][a]<=256 or t['saves'][a]*2!=int(t['saves'][a]*2) for a in ABIL):return False
    if any(e.get('kind') not in ('auto','save') or set(e)-EKEY for e in ev):return False
    if len(turns)==len(ev)==1 and not ev[0].get('scc'):return False # Original uses an exact PMF.
    for e in ev:
        if e['kind']=='save' and (e.get('stat') not in ABIL or type(e.get('dc')) not in (int,float) or not math.isfinite(e['dc'])):return False
        if e['kind']=='save' and (not -256<=e['dc']<=256 or e['dc']*2!=int(e['dc']*2)):return False
        if any(isinstance(e[k],(list,dict)) for k in META|{'half','newOwnerTurn','sccAutomatic','saveAdv','saveDisadv','saveReroll'} if k in e):return False
        if not isinstance(e.get('dice',[]),list) or len(e.get('dice',[]))>12:return False
        for d in e.get('dice',[]):
            if not isinstance(d,list) or len(d) not in (2,3) or any(type(i) is not int for i in d):return False
            if not (0<=d[0]<=80 and 1<=d[1]<=64 and (len(d)==2 or 1<=d[2]<=d[1])):return False
        if sum(d[0] for d in e.get('dice',()))>48 or sum(d[0]*d[1] for d in e.get('dice',()))>384:return False
        if any(type(e[k]) not in (int,float) or not 0<=e[k]<=1 for k in ('savePenaltyChance','firstSaveFailProbability') if k in e):return False
        if any(type(e.get(k,0)) is not int or not 0<=e.get(k,0)<=7 for k in ('teamAutoFailMask','teamDexDisadvMask','teamSaveDisadvMask')):return False
        if any(type(e.get(k,v)) is not int or not lo<=e.get(k,v)<=hi for k,v,lo,hi in
            [('flat',0,0,100000),('target',0,0,2),('targets',1,1,3),('damageMultiplier',1,1,8),('savePenaltyDie',0,0,20)]):return False
        if e.get('scc'):
            p=e['scc'];stock=p.get('stock')
            if set(p)!={'mask','stock'} or not isinstance(stock,list) or not 1<=len(stock)<=4 or any(type(x) is not int or not 0<=x<=255 for x in stock) or type(p['mask']) is not int or not 0<=p['mask']<16:return False
    return True

def cutoff(p):return min(U,max(0,math.ceil(p*U)))
def fail(dc,m):return min(1.,max(0.,(dc-m-1)/20))
def prob(e,mod,target,penalty=None):
    if e.get('teamAutoFailMask',0)&1<<target:return 1.
    if target==0 and 'firstSaveFailProbability' in e:return e['firstSaveFailProbability']
    die=(e.get('savePenaltyDie',0) if penalty is None else penalty) if target==0 else 0
    scale=max(1,die);total=0.
    for face in range(1,scale+1):
        p=min(1.,max(0.,(e['dc']-mod+(face if die else 0)-1)/20))
        if die and 'savePenaltyChance' in e:
            chance=e['savePenaltyChance'];p=chance*p+(1-chance)*fail(e['dc'],mod)
        restrained=(e.get('teamDexDisadvMask',0)|e.get('teamSaveDisadvMask',0))&(1<<target)
        if (e.get('saveDisadv') or restrained) and not (restrained and e.get('saveAdv')):p=1-(1-p)*(1-p)
        if target==0 and e.get('saveReroll'):p+=(1-p)*p
        total+=p/scale
    return total
def reactive(e,mod,t):
    d=e.get('savePenaltyDie',0) if not t else 0;den=num=0.
    for f in range(1,max(1,d)+1):
        m=mod-(f if d else 0);p=fail(e['dc'],m);before=prob(e,m,t,0)
        num+=(1-before)*p;den+=1-before
    return num/den if den else 0.

@lru_cache(maxsize=4096)
def walker(dice):
    pmf=[1.]
    for d in dice:
        n,s=d[:2];minimum=d[2] if len(d)==3 else 1
        for _ in range(n):
            nxt=[0.]*(len(pmf)+s)
            for face in range(1,s+1):
                x=max(minimum,face)
                for i,p in enumerate(pmf):nxt[i+x]+=p/s
            pmf=nxt
    n=len(pmf);th=[x*n for x in pmf];alias=[0]*n
    small=[i for i,p in enumerate(th) if p<1];large=[i for i,p in enumerate(th) if p>=1]
    while small and large:
        a,b=small.pop(),large.pop();alias[a]=b;th[b]+=th[a]-1
        (small if th[b]<1 else large).append(b)
    for i in [*small,*large]:th[i]=1.
    return tuple((cutoff(t)&MASK,int(cutoff(t)==U),a) for t,a in zip(th,alias))

def advance(x):
    x^=(x<<13)&MASK;x^=x>>17;x^=(x<<5)&MASK;return x&MASK
@lru_cache(maxsize=128)
def jump_table(n):
    basis=[]
    for i in range(32):
        x=1<<i
        for _ in range(n):x=advance(x)
        basis.append(x)
    tables=[]
    for k in range(4):
        ts=[0]*256
        for x in range(1,256):ts[x]=ts[x&(x-1)]^basis[k*8+(x&-x).bit_length()-1]
        tables.append(ts)
    return tables

@lru_cache(maxsize=256)
def block_pattern(trials,seed,salt,stride,block):
    state=(seed^((salt*2654435761)&MASK))&MASK or 17;tabs=jump_table(stride*block);pattern=array('I')
    for first in range(0,trials,block):
        pattern.extend((0,first,min(block,trials-first),state))
        state=tabs[0][state&255]^tabs[1][(state>>8)&255]^tabs[2][(state>>16)&255]^tabs[3][state>>24]
    return pattern

def emit(jobs,trials,seed,block=32):
    if not isinstance(trials,int) or not 1<=trials<=1048576 or not isinstance(seed,int) or not 0<=seed<=MASK or not 1<=block<=4096:raise ValueError('range of native roll')
    js=[];es=[];ps=[];bs=array('I');pools={}
    for ji,j in enumerate(jobs):
        if not ok(j):raise ValueError('unsupported full physical event')
        if trials*(j['target']['count']*j['target']['hp'])**2>2**53:raise ValueError('cannot bound the original double accumulation by an exact integer')
        target=j['target'];count=target['count'];at=len(es)//EW;ends=[];stride=0
        for row in j['turns']:
            for e in row:
                dice=tuple(tuple(d) for d in e.get('dice',[]))
                if dice not in pools:
                    p=walker(dice);pools[dice]=len(ps)//3,len(p)
                    for v in p:ps.extend(v)
                off,n=pools[dice];start=e.get('target',0);n_t=e.get('targets',1);auto=e['kind']=='auto';auto_mask=e.get('teamAutoFailMask',0)
                stride+=int(n>1)+sum(1 for t in range(start,min(count,start+n_t)) if not auto and not auto_mask&(1<<t))
                q=e.get('scc',{});stock=sum(v<<(8*i) for i,v in enumerate(q.get('stock',[])))
                unit=bool((e.get('deployedActor') or e.get('simulacrumActor') or e.get('pet') or e.get('classCompanion')) and not (e.get('selfForm') or e.get('ownerForm')))
                flags=int(unit)|(int(bool(e.get('newOwnerTurn')))<<1)|(int(bool(e.get('simulacrumActor')))<<2)|(int(bool(e.get('half')))<<3)
                fs=[];rs=[];m=target['saves'].get(e.get('stat'),0)
                for t in range(3):
                    fs.append(U if auto else cutoff(prob(e,m,t)));rs.append(0 if auto or not q else cutoff(reactive(e,m,t)))
                es.extend((int(not auto),start,n_t,e.get('flat',0),e.get('damageMultiplier',1),off,n,flags,auto_mask,
                           0 if e.get('sccAutomatic') else q.get('mask',0),stock,0,*(k&MASK for k in fs),sum((v==U)<<i for i,v in enumerate(fs)),
                           *(k&MASK for k in rs),sum((v==U)<<i for i,v in enumerate(rs))))
            ends.append(len(es)//EW)
        rounds=len(ends);ends.extend([ends[-1]]*(3-len(ends)));begin=len(bs)//4
        stamps=array('I',block_pattern(trials,seed,j['salt'],stride,block));stamps[::4]=array('I',[ji])*(len(stamps)//4);bs.extend(stamps)
        flags=int(bool(j.get('report')))|(int(bool(j.get('trajectory')))<<1)|(int(bool(j.get('actorReport')))<<2)|(int(bool(j.get('sccNamedLR')))<<3)
        js.extend((target['hp'],count,rounds,at,*ends,trials,seed,j['salt'],flags,j.get('lr',0),begin,len(bs)//4-begin,0,0))
    def packed(xs):
        a=array('I',xs)
        if sys.byteorder!='little':a.byteswap()
        return a.tobytes()
    return struct.pack('<5I',0x31505244,len(js),len(es),len(ps),len(bs))+b''.join(packed(a) for a in (js,es,ps,bs))

def results(data,jobs,trials):
    records=list(struct.iter_unpack('<15Q',data));assert len(records)==len(jobs);out=[]
    for q,job in zip(records,jobs):
        rounds=len(job['turns']);mean=q[1]/trials
        v=[q[0]/trials/rounds,mean/rounds,q[2]/trials,math.sqrt(max(0.,q[3]/trials-mean*mean)/trials)/rounds]
        if job.get('report'):v.extend(q[6+i]/trials for i in range(rounds))
        if job.get('trajectory'):v.extend(q[9+i]/trials for i in range(rounds));v.extend(q[12+i]/trials for i in range(rounds))
        if job.get('actorReport'):v.extend((q[4]/trials/rounds,q[5]/trials/rounds))
        out.append([int(x) if x==int(x) and abs(x)<1e21 else x for x in v])
    return out
