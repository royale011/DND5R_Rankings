"""Reconcile source weights over whole histories and compare the same Wizard with one open slot."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import combinations
from math import fsum, isclose
from pathlib import Path
from statistics import mean
import argparse
import gzip
import json

from . import career_wizard as wiz,career_report as study,career_replay as trial,portfolio
from ..storage import ROOT,checksum
from ..contracts import LEVELS
from ..function.core import FIELD_W,sampled_seat_batches

HERE=Path(__file__).parent


def value(observations,baseline,side,batch):
    if len(observations)!=88 or len(baseline)!=88:raise ValueError('unpaired opening')
    p=[(observations[i]-baseline[i][1])*100 for i in range(2*side+batch,20,4)]
    jobs=[sampled_seat_batches(observations[i:i+2],[r[1]for r in baseline[i:i+2]],
            [r[2]for r in baseline[i:i+2]],side)[batch]for i in range(20,88,2)]
    field=fsum(w*mean((jobs[2*i],jobs[2*i+1]))for i,w in enumerate(FIELD_W))
    return mean(p)*.5+field


def verify(out):
    meta=json.loads((out/'report.json').read_bytes())
    if meta['rankEligible'] is not False or meta['histories']!=100 or meta['distinct']!=1180:
        raise ValueError('wrong population or use')
    if set(meta['files'])|{'report.json'}!={p.name for p in out.iterdir()}:
        raise ValueError('incomplete file set')
    for root,key in [(out,'files'),(ROOT,'sources')]:
        for s,h in meta[key].items():
            if not (root/s).resolve().is_relative_to(root) or checksum(root/s)!=h:
                raise ValueError(('study fingerprint changed',s))
    return meta


def observations(parent):
    s=parent/'schools'
    plan=json.loads((parent/'plan.json').read_bytes())
    controls={l:json.loads((parent/f'results/{l}-{j}.json').read_bytes())for l,j,k,_ in plan['jobs']if k==trial.MAIN}
    if set(controls)!=set(range(1,21)):raise ValueError('missing reference')
    inputs={}; scores={}; grid=[]
    for n in range(1180):
        opening=json.loads((s/f'in/{n}.json').read_bytes())
        inputs[n]=opening
        lv=opening['level'];ref=controls[lv]
        for add in range(1+int(opening['spare'])):
            proof=json.loads((s/f'out/{n}-{add}.json').read_bytes())
            p=dict(opening['profile'])
            if add:p['known']=sorted(p['known']+['Knock'])
            if (proof['index']!=n or proof['profile']!=trial.sha(p) or proof['added']!=bool(add)
                    or proof['samples']!=ref['samples'] or len(proof['counts'])!=88 or
                    any(proof[k]!=v for k,v in opening.items() if k!='profile')):
                raise ValueError('different selection, cost or level')
            for side,team in enumerate(study.NAMES):
                for j in (0,1):
                    v=value(proof['values'],ref['rows'],side,j)
                    if add and sum(proof['counts'])==0 and abs(v-scores[n,0,team,j])>1e-9:
                        raise ValueError(('changed result with no use',lv,n))
                    scores[n,add,team,j]=v
            grid.append(proof)
    if len(grid)!=len(list((s/'out').glob('*.json'))):raise ValueError('unexpected observations')
    return inputs,scores,grid


def summarize(inputs,scores,history):
    ids=defaultdict(list)
    for r in history:ids[r['identity']].append(r)
    rows=[];individual=[]
    for who,series in sorted(ids.items()):
        tracks=defaultdict(list)
        for r in series:tracks[r['sheet'],r['mode'],int(r['paidAt'])].append(r)
        if not isclose(fsum(float(v[0]['share']) for v in tracks.values()),1):raise ValueError('inconsistent weights')
        for team,batch in study.CELLS:
            chosen=study.NAMES if team=='both'else (team,)
            draws=(0,1)if not batch else (batch-1,)
            def metric(i,add=False):
                return mean(scores[i,int(add and inputs[i]['spare']),t,j]for t in chosen for j in draws)
            for tier,(lo,hi) in enumerate(LEVELS,1):
                cfg=dict(identity=who,tier=tier,team=team,batch=batch)
                paths=[];fill=[];naive=[]
                for (sheet,mode,at),line in tracks.items():
                    mass,={float(r['share']) for r in line}
                    if [int(r['level']) for r in line]!=list(range(1,21)):raise ValueError('incomplete course')
                    ids_at=[int(r['opening']) for r in line[lo-1:hi]]
                    if any(inputs[n]['identity']!=who or inputs[n]['level']!=l for l,n in enumerate(ids_at,lo)):
                        raise ValueError('changed trajectory')
                    normal=mean(metric(n)for n in ids_at)
                    alternative=mean(metric(n,True)for n in ids_at)
                    path=json.dumps([who,sheet,mode,at],ensure_ascii=False)
                    paths.append((portfolio.Finish(sheet,path,'same',normal),mass,at))
                    fill.append(mass*alternative)
                    if team=='both' and not batch:
                        individual.append(dict(**cfg,sheet=sheet,mode=mode,paidAt=at,share=mass,
                            normal=normal,withKnock=alternative))
                # Average actual recorded openings with their prior, as an
                # independent check on reconstructing from terminal histories.
                paid=fsum(r.value*w for r,w,_ in paths)
                check=[]
                for lv in range(lo,hi+1):
                    keys=sorted({int(r['opening'])for r in series if int(r['level'])==lv})
                    check.append(fsum(inputs[n]['share']*metric(n)for n in keys))
                    naive.append(mean(metric(n)for n in keys))
                if not isclose(mean(check),paid,abs_tol=1e-8):raise ValueError('outcome differs under identical prior')
                shares=defaultdict(dict)
                for r,w,_ in paths:shares[r.style][r.path]=w
                within={k:{p:w/fsum(m.values()) for p,w in m.items()}for k,m in shares.items()}
                even,per_sheet=portfolio.score([r for r,_,_ in paths],within=within)
                unpaid=fsum(r.value*w for r,w,at in paths if at==0)/fsum(w for _,w,at in paths if at==0)
                rows.append(dict(**cfg,paths=len(paths),weighted=paid,mixed=per_sheet['混合卡'],scout=per_sheet['侦察卡'],
                     equalBooks=even,noAdept=unpaid,naive=mean(naive),withKnock=fsum(fill),knockChange=fsum(fill)-paid))
    return rows,individual


def locks(parent, inputs, grid):
    from .margin_review import classify
    lookup={(r['index'],int(r['added'])):r for r in grid}
    plans=json.loads((parent/'plan.json').read_bytes())
    baseline={l:json.loads((parent/f'results/{l}-{j}.json').read_bytes())['rows']
              for l,j,k,_ in plans['jobs']if k==trial.MAIN}
    visits=study.table(parent/'schools/roles/paired.csv')
    grouped=defaultdict(dict)
    for row in visits:
        k,lv,t,slot,seed,swap,extra=map(int,(row[n]for n in ('index','level','task','job','seed','swap','extra')))
        original=inputs[k]
        if (not original['spare'] or original['identity']!=row['identity'] or lv!=original['level']
                or float(row['mass'])!=original['share'] or slot>=20 or trial.SEEDS[slot%2]!=seed
                or row['team']!=study.NAMES[slot%4//2] or t%5!=slot//4 or int(row['samples'])!=256):
            raise ValueError('invalid lock job')
        group=grouped[t,k,row['team'],swap,extra]
        if seed in group:raise ValueError('repeated opening')
        before,after,ref=map(float,(row[n]for n in ('before','after','reference')))
        if not swap and not extra and (before!=lookup[k,0]['values'][slot] or
               after!=lookup[k,1]['values'][slot] or ref!=baseline[lv][slot][1]):
            raise ValueError(('changed control',row))
        if not int(row['casts']) and before!=after:
            raise ValueError('effect without payment')
        group[seed]=(before,after,ref,int(row['casts']),int(row['present']),int(row['self']))
    # Scope is all and only the openings with a certified unspent ordinary position.
    schedule={(t,k,side,swap,extra)for k,r in inputs.items()if r['spare']
              for t in ((8,9)if 5<=r['level']<=10 else (14,) if 11<=r['level']<=16 else ())
              for side in study.NAMES for swap in (0,1) for extra in (0,1)}
    if set(grouped)!=schedule or any(set(x)!=set(trial.SEEDS)for x in grouped.values()):
        raise ValueError('missing role contrasts')
    stats=[];directions=[]
    for t in (8,9,14):
        for side in ('both',*study.NAMES):
            for swap in (0,1):
                for extra in (0,1):
                    candidates=[(key,rows)for key,rows in grouped.items()
                         if key[0]==t and (side=='both'or key[2]==side) and key[3:]==(swap,extra)]
                    pairs=[(inputs[k[1]]['share'],r) for k,m in candidates for r in m.values()]
                    n=9*6*2*(2 if side=='both'else 1)
                    mass=fsum(w for w,r in pairs)
                    impact=fsum(100*w*(r[1]-r[0])for w,r in pairs)
                    stats.append(dict(day={8:'2D',9:'2E',14:'3E'}[t],team=side,swap=swap,extra=extra,
                        configurations=len({k[1]for k,_ in candidates}),trials=len(pairs)*256,casts=sum(r[3]for w,r in pairs),
                        present=sum(r[4]for w,r in pairs),self=sum(r[5]for w,r in pairs),
                        conditionMass=mass/n,eligiblePP=impact/mass,fullPP=impact/n))
                    if swap or side=='both':continue
                    for key,one in candidates:
                        i=key[1]
                        two=grouped[t,i,side,1,extra]
                        for j,prep in enumerate(('before','added')):
                            def gap(column):
                                value=mean(100*(two[s][column]-one[s][column]) for s in trial.SEEDS)
                                return value if abs(value)>1e-9 else 0.
                            actor,ref=gap(j),gap(2)
                            # No party is shown another party's result. The alternative is
                            # chosen on the opposite batch, not for each individual roll.
                            def transfer(column):
                                def pick(train,test):
                                    return (two if two[train][column]>one[train][column]+1e-10 else one)[test][column]
                                a,b=trial.SEEDS
                                return 50*(pick(a,b)+pick(b,a)-one[b][column]-one[a][column])
                            own_choice,ref_choice=transfer(j),transfer(2)
                            own_choice=0. if abs(own_choice)<1e-9 else own_choice
                            ref_choice=0. if abs(ref_choice)<1e-9 else ref_choice
                            if abs(own_choice-ref_choice)<1e-9:own_choice=ref_choice
                            if abs(actor-ref)<=1e-9:actor=ref
                            directions.append(dict(day=stats[-1]['day'],identity=inputs[i]['identity'],
                                level=inputs[i]['level'],family=inputs[i]['family'],team=side,extra=extra,
                                prepared=prep,actor=actor,ref=ref,net=actor-ref,
                                direction=classify((actor,actor),(ref,ref)),
                                ownSelected=own_choice,refSelected=ref_choice,netSelected=own_choice-ref_choice,
                                selectedDirection=classify((own_choice,own_choice),(ref_choice,ref_choice))))
    return visits,stats,directions

def confirm(learning, holdout, *, new_panel=False):
    from .margin_review import classify
    from .knock_roles import CONFIRM, FINAL
    def parse(rows,seeds,count):
        result=defaultdict(dict)
        for r in rows:
            key=tuple(r[k] for k in ('task','identity','level','index','team','extra'))
            pos=int(r['swap']),int(r['seed'])
            if int(r['samples'])!=count or pos[1]not in seeds or pos in result[key]:
                raise ValueError('invalid assignment trial')
            result[key][pos]=r
        if len(result)!=1596 or any(len(v)!=4 for v in result.values()):
            raise ValueError('partial assignment matrix')
        return result
    evaluation=FINAL if new_panel else CONFIRM
    if set(FINAL)&set(CONFIRM):raise ValueError("repeated holdout seeds")
    train=parse(learning,trial.SEEDS,256)
    test=parse(holdout,evaluation,1024)
    if set(train)!=set(test) or set(trial.SEEDS)&set(evaluation):
        raise ValueError('unmatched evaluation or training leak')
    result=[]
    for k,cases in train.items():
        for side in ('before','after'):
            rule={}
            for column in (side,'reference'):
                rule[column]=int(all(float(cases[1,s][column])>float(cases[0,s][column])+1.e-11 for s in trial.SEEDS))
            for method,decision in [('forced',{side:1,'reference':1}),('separate',rule)]:
                diffs={}
                for col in (side,'reference'):
                    z=mean(100*(float(test[k][decision[col],s][col])-float(test[k][0,s][col]))for s in evaluation)
                    diffs[col]=0 if abs(z)<1.e-9 else z
                a,b=diffs[side],diffs['reference']
                if abs(a-b)<1.e-9:a=b
                result.append(dict(day={'8':'2D','9':'2E','14':'3E'}[k[0]],identity=k[1],level=k[2],index=k[3],
                    team=k[4],extra=k[5],prepared=side,method=method,actorSwap=decision[side],
                    refSwap=decision['reference'],actor=a,ref=b,net=a-b,direction=classify((a,a),(b,b))))
    return result


def movement(rows,held):
    previous=ROOT/'docs/work-notes/adventure-policy-evidence/margin-shelter-20261218/summary.csv'
    source=study.table(previous)
    labels=('aligned','opposite-up','opposite-down','ref-only-up','ref-only-down','same','flat-gap','open')
    counts=Counter({k:sum(int(r[k]) for r in source)for k in labels})
    if sum(counts.values())!=sum(int(r['n'])for r in source):raise ValueError('earlier totals differ')
    def record(scope,c):
        return dict(scope=scope,n=sum(c.values()),**{k:c[k]for k in labels})
    new=Counter(r['direction'] for r in rows)
    return [record('to-shelter',counts),record('forced-roles',new),record('cumulative',counts+new),
            record('opposite-batch',Counter(r['selectedDirection']for r in rows)),
            *[record('confirmation-'+method,Counter(r['direction']for r in held if r['method']==method))
              for method in ('forced','separate')]]

def lock_checks(learning,confirmation):
    for rows in (learning,confirmation):
        ref={}
        for r in rows:
            tag=r['level'],r['team'],r['task'],r['seed']
            if r['team']=='mixed'and ref.setdefault(tag,r['reference'])!=r['reference']:
                raise ValueError('swapping two identical reference actors changed the result')
    result=[]
    for turn,rows in [('first',learning),('confirmation',confirmation)]:
        for t in ('8','9','14'):
            for swap in ('0','1'):
                for extra in ('0','1'):
                    r=[v for v in rows if v['task']==t and v['swap']==swap and v['extra']==extra]
                    if not r:raise ValueError('missing order comparison')
                    share=fsum(float(x['mass'])for x in r)
                    impact=fsum(100*float(x['mass'])*(float(x['after'])-float(x['before']))for x in r)
                    result.append(dict(day={'8':'2D','9':'2E','14':'3E'}[t],panel=turn,swap=swap,extra=extra,
                          n=sum(int(x['samples']) for x in r),casts=sum(int(x['casts']) for x in r),
                          conditionMass=share/216,eligiblePP=impact/share,fullPP=impact/216))
    return result


def assigned_effects(learning, confirmation, final):
    """Compare preparing Knock with leaving that ordinary slot empty, for each budgeted team.

    Decide using only the two initial batches for the particular party and
    preparation. The selected policy never sees the evaluation seed.
    """
    keys=('task','identity','level','index','team','extra')
    def matrix(rows):
        cases=defaultdict(dict)
        for r in rows:
            tag=tuple(r[k]for k in keys)
            cases[tag][int(r['swap']),int(r['seed'])]=r
        return cases
    train=matrix(learning)
    rows=[]
    for label,actual in [('confirmation',confirmation),('final',final)]:
        candidate=matrix(actual)
        for k,options in train.items():
            v=candidate[k];mass=float(next(iter(v.values()))['mass'])
            if any(float(x['mass'])!=mass for x in options.values()):raise ValueError('different profile share')
            use={}
            for col in ('before','after','reference'):
                use[col]=int(all(float(options[1,s][col])>float(options[0,s][col])+1e-11 for s in trial.SEEDS))
            change=0; casts=0
            for (choice,s),r in v.items():
                if choice!=use['after']:continue
                now=v[choice,s]
                earlier=v[use['before'],s]
                # The initial and supplemented cases face the SAME replacement,
                # which has no information about the other party's spell list.
                ref=float(v[use['reference'],s]['reference'])
                change+=50*((float(now['after'])-ref)-(float(earlier['before'])-ref))
                casts+=int(now['casts'])
            rows.append(dict(panel=label,task=k[0],team=k[4],extra=k[5],
                             share=mass,difference=change,casts=casts,
                             beforeRole=use['before'],afterRole=use['after']))
    grouped=[]
    for label in ('confirmation','final'):
        for t in ('8','9','14'):
            for e in ('0','1'):
                for team in ('both','mixed','bard'):
                    values=[x for x in rows if x['task']==t and x['extra']==e and x['panel']==label and
                            (team=='both'or x['team']==team)]
                    cost=sum(x['casts']for x in values)
                    mass=fsum(x['share']for x in values)
                    total=fsum(x['share']*x['difference']for x in values)
                    n=9*6*(2 if team=='both'else 1)
                    grouped.append(dict(panel=label,day={'8':'2D','9':'2E','14':'3E'}[t],team=team,extra=e,
                                  arms=len(values),casts=cost,changed=sum(v['beforeRole']!=v['afterRole']for v in values),
                                  eligiblePP=total/mass,fullPP=total/n))
    return grouped

def archive(parent,out,control):
    if out.exists() or out.is_relative_to(ROOT):raise ValueError('fresh external output required')
    source=parent/'schools'
    received=study.table(source/'paths.csv')
    a,b,grid=observations(parent)
    rows,paths=summarize(a,b,received)
    visits,stats,swaps=locks(parent,a,grid)
    confirmation=study.table(source/'confirmation/paired.csv')
    held=confirm(visits,confirmation)
    final=study.table(source/'final/paired.csv')
    held_final=confirm(visits,final,new_panel=True)
    checks=lock_checks(visits,confirmation)
    checks+=[dict(r,panel='final')for r in lock_checks(visits,final)if r['panel']=='confirmation']
    effects=assigned_effects(visits,confirmation,final)
    other=control/'schools'
    for f in ['paths.csv','histories.csv','runner/inspect.mjs']:
        if checksum(source/f)!=checksum(other/f):raise ValueError('different starting inputs')
    first=study.table(other/'roles/paired.csv')
    second=study.table(other/'confirmation/paired.csv')
    for left,right in ((visits,first),(confirmation,second)):
        if len(left)!=len(right) or [r for r in left if r['swap']=='0']!=[r for r in right if r['swap']=='0']:
            raise ValueError('unrelated changes in role experiment')
    held_order=confirm(first,second)
    if checksum(source/'roles/inspect.mjs')==checksum(other/'roles/inspect.mjs'):
        raise ValueError('missing order control')
    flips=[]
    for tier in range(1,5):
        r=[z for z in rows if z['tier']==tier and z['team']=='both' and not z['batch']]
        for i,j in combinations(r,2):
            before=i['weighted']-j['weighted']
            for k in ('naive','equalBooks','noAdept','withKnock'):
                after=i[k]-j[k]
                if before*after<0 and min(abs(before),abs(after))>1e-9:
                    flips.append(dict(tier=tier,setting=k,left=i['identity'],right=j['identity'],before=before,after=after))
    out.mkdir(parents=True)
    for name,data in [('stages',rows),('paths',paths),('movements',movement(swaps,held)),('changes',flips),('locks',stats),('reversals',[x for x in swaps if x['direction'].startswith('opposite') or x['selectedDirection'].startswith('opposite')])]:
        if data:trial.write(out/(name+'.csv'),data)
    evidence={'confirmation.csv':(source/'confirmation/paired.csv').read_bytes(),'movement.json':trial.encode(held),'observations.json':trial.encode(grid),'locks.csv':(source/'roles/paired.csv').read_bytes(),'assignment.json':trial.encode(swaps)}
    trial.write(out/'conditional.csv',checks)
    trial.write(out/'assigned.csv',effects)
    evidence['final.csv']=(source/'final/paired.csv').read_bytes()
    evidence['last-movement.json']=trial.encode(held_final)
    trial.write(out/'order.csv',[dict(method=choice,n=len(rows),**{k:sum(x['direction']==k for x in rows)
        for k in ('aligned','opposite-up','opposite-down','ref-only-up','ref-only-down','same')})
        for bank,kind in [(held,'role'),(held_order,'reordered'),(held_final,'final')] for method in ('forced','separate')
        for choice,rows in [(kind+'-'+method,[r for r in bank if r['method']==method])]])
    evidence['order-control.csv']=(other/'roles/paired.csv').read_bytes()
    evidence['order-confirmation.csv']=(other/'confirmation/paired.csv').read_bytes()
    for f in ('paths.csv','histories.csv'):evidence[f]=(source/f).read_bytes()
    for label,raw in evidence.items():
        v=gzip.compress(raw,mtime=0)
        (out/(label+'.gz')).write_bytes(v[:9]+b'\xff'+v[10:])
    files=[Path(__file__),Path(wiz.__file__),Path(portfolio.__file__),Path(trial.__file__)]
    files+=[ROOT/'docs/work-notes/adventure-policy-evidence/margin-shelter-20261218/summary.csv']
    files+=[HERE/'knock_roles.py', HERE/'lock_followup.mjs',HERE/'margin_review.py',HERE/'school_capacity.py']
    files+=[wiz.ARCHIVE/v for v in ('report.json','options.jsonl','books.json')]
    knock=[row for row in grid if row['added']]
    # A second count collapses identical assignment contrasts. Repeated
    # branches and shared seeds must not masquerade as independent evidence.
    distinct={tuple(r[k]for k in ('day','identity','level','family','team','actor','ref','ownSelected','refSelected')):r for r in swaps}
    from .knock_roles import CONFIRM,FINAL
    summary=dict(rankEligible=False, freshSeeds=CONFIRM, finalSeeds=FINAL, confirmationSize=1024,distinct=len(a),histories=len(paths)//4,inputs=len(grid),
        assignment=Counter(x['direction']for x in swaps),comparisons=len(swaps),
        distinctPairs=len(distinct),distinctDirection=Counter(r['direction']for r in distinct.values()),
        distinctSelected=Counter(r['selectedDirection']for r in distinct.values()),
        selected=Counter(x['selectedDirection']for x in swaps),
        stillOpposite=sum(x['selectedDirection'].startswith('opposite') and x['direction'].startswith('opposite')for x in swaps),
        rolesDriver=checksum(source/'roles/inspect.mjs'),orderControl=checksum(other/'roles/inspect.mjs'),conditional=len(knock),paidOpenings=sum(any(r['counts'])for r in knock),
        dayCasts=sum(sum(r['counts'][:20]) for r in knock),fieldCasts=sum(sum(r['counts'][20:])for r in knock),
        samples=grid[0]['samples'],daySeeds=trial.SEEDS,fieldSeeds=trial.FIELDS,
        driver=checksum(source/'runner/inspect.mjs'),parent=checksum(parent/'plan.json'),
        sources={f.relative_to(ROOT).as_posix():checksum(f) for f in files},
        files={f.name:checksum(f)for f in out.iterdir()})
    (out/'report.json').write_text(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    return verify(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path)
    parser.add_argument('--ordering-control',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if bool(args.parent)!=bool(args.ordering_control):parser.error('need both role experiments')
    res=archive(args.parent.resolve(),args.out.resolve(),args.ordering_control.resolve()) if args.parent else verify(args.out.resolve())
    print({k:v for k,v in res.items()if type(v) in (int,bool)})
