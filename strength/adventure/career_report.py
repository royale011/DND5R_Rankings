"""Separate weighted role examples, gear conditions, and paid spell histories."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from hashlib import sha256
from math import isclose
from pathlib import Path
from statistics import mean

from . import bard_selection as selection, career_replay as trial, career_fighter as fighter
from . import portfolio, portfolio_scan
from ..build_scope import admitted
from ..contracts import LEVELS
from ..function.core import FIELD_W, sampled_seat_batches
from ..storage import ROOT, checksum

HERE=Path(__file__).parent
NAMES=('mixed','bard')
ARMS=tuple(fighter.STYLES)
ALL=('hybrid',*ARMS)
BARD_NAMES=('low_coverage','control_shared_support','adept_at8_coverage')
CELLS=(('both',0),('mixed',0),('bard',0),('both',1),('both',2))


def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def exposure(work):
    observations=table(work/'openings.csv')
    registry=portfolio_scan.roster()
    expected={(k,l) for k,(role,limit)in registry.items()for l in range(1,limit+1)}
    if len(observations)!=len(expected) or {(r['identity'],int(r['level'])) for r in observations}!=expected:
        raise ValueError('incomplete input census')
    tests={name:1 for name in ('rows','spells','loadout','ordinary','free','joint')}
    tests.update({k:0 for k in observations[0] if k.startswith(('window','stock'))})
    result={}
    for key,threshold in tests.items():
        relevant=[r for r in observations if float(r[key])>threshold]
        result[key]=dict(cells=len(relevant),people=len({r['identity'] for r in relevant}))
    result.update(total=len(observations),people=len(registry),
                  within=sum(int(r['rows'])>int(r['joint']) for r in observations))
    return result


def selected(rows,l,h,team,batch):
    return (r for r in rows if l<=int(r['level'])<=h
            and (not batch or int(r['batch'])==batch) and (team=='both' or r['team']==team))


def summarize_characters(work):
    rows=trial.summarize(work)
    groups=defaultdict(dict)
    for r in rows:
        key=(r['name'],r['team'],r['batch'])
        if r['level'] in groups[key]:
            raise ValueError('duplicate trial')
        groups[key][r['level']]=r
    entries=[]; fixed=[]; policies=[]; transitions=[]
    for team,batch in CELLS:
        sides=NAMES if team=='both' else (team,)
        draws=(1,2) if not batch else (batch,)
        for tier,(l,h) in enumerate(LEVELS,1):
            def pick(name,k,j,t):
                if k<=5:name=name.removesuffix('/reserve')
                return groups[name,t,j][k]
            def average(name,metric='value',teams=sides,batches=draws):
                return mean(pick(name,k,j,t)[metric] for k in range(l,h+1) for j in batches for t in teams)
            common=dict(tier=tier,team=team,batch=batch)
            for key,route in admitted().items():
                label=trial.MAIN if route.identity==fighter.SOURCE else route.key
                fixed.append(dict(**common,identity=route.identity,variant=route.variant,
                                  value=average(label),day=average(label,'day'),field=average(label,'field')))
            for arrows,extra in ((20,''),(40,'/spare'),(60,'/stocked'),(20,'/recover')):
                condition='recover' if extra=='/recover' else str(arrows)
                kits=tuple(fighter.KITS) if extra in ('','/spare') else ('support',)
                for kit in kits:
                    names={a:a+'/'+kit+extra for a in ALL}
                    choices=[portfolio.Finish(a,names[a],condition,average(names[a]))for a in ARMS]
                    overall,roles=portfolio.score(choices)
                    m=names['hybrid']
                    values=dict(**common,stock=condition,kit=kit,hybrid=average(m),**roles,three=overall,
                                day=average(m,'day')-average(names['archer'],'day'),
                                field=average(m,'field')-average(names['archer'],'field'))
                    if not isclose(values['day']*.5+values['field'],values['hybrid']-values['archer'],abs_tol=1e-10):
                        raise ValueError('inconsistent component sum')
                    for task in 'ABCDE':
                        values[task]=average(m,task)-average(names['archer'],task)
                    entries.append(values)
                    if extra not in ('','/spare'):continue
                    # Choose once per party, tier and purchased kit on the opposite batch.
                    # This tests a resource policy, not foresight in a specific encounter.
                    v=[]; decisions=[]
                    for t in sides:
                        for j in draws:
                            policy=max((m,m+'/reserve'),key=lambda q:average(q,'value',(t,),(3-j,)))
                            v.append(average(policy,'value',(t,),(j,)))
                            decisions.append(policy!=m)
                    policies.append(dict(**common,stock=condition,kit=kit,
                                         regular=values['hybrid']-values['archer'],
                                         reserve=average(m+'/reserve')-values['archer'],
                                         heldout=mean(v)-values['archer'],limited=sum(decisions),panels=len(v)))
            for arrows,suffix in ((20,''),(40,'/spare')):
                for change in (2,3):
                    # The spell was selected at level 1. The change happens
                    # on a class feature milestone, even with no new information.
                    locked={}
                    for style in ALL:
                        at=fighter.switch_level(style,change)
                        paths=[]
                        for lv in range(1,21):
                            key=style+('/control' if lv<at else '/support')+suffix
                            v=mean(pick(key,lv,j,t)['value']for t in sides for j in draws)
                            paths.append((style,lv,v))
                        stages=portfolio.paired(paths,[style])[style]
                        locked[style]=mean(stages[l-1:h])
                    transitions.append(dict(**common,stock=arrows,attacks=change,
                        namedAt=fighter.switch_level('hybrid',change),pureAt=fighter.switch_level('archer',change),
                        **locked,difference=locked['hybrid']-locked['archer']))
    return entries,fixed,policies,transitions


def bard_data(work):
    cells=[];pays=[]; effects=[]; book=[]
    plan=json.loads((work/'plan.json').read_bytes())
    for lv in range(1,21):
        samples={k:i for l,i,k,_ in plan['jobs'] if lv==l}
        control=json.loads((work/f'results/{lv}-{samples[trial.MAIN]}.json').read_bytes())
        branch=json.loads((work/f'bard/{lv}.json').read_bytes())
        if set(branch)!=set(BARD_NAMES):
            raise ValueError('incomplete conditional Bard choices')
        for name,q in branch.items():
            if q['prepared']!=selection.request(name,lv)['prepared']:
                raise ValueError('changed Bard history')
            book.append(dict(level=lv,path=name,count=len(q['prepared']),selection=q['proof'],profile=q['profile']))
            field=q['rows'][20:]
            if [r[1:] for r in q['rows']]!=[r[1:] for r in control['rows']]:
                raise ValueError('different Bard comparison seat')
            for mode,arm in [('hour',q),('ten',q['ten']),('noCast',q['noCast'])]:
                for side,team in enumerate(NAMES):
                    jobs=[sampled_seat_batches(*zip(*field[i:i+2]),side) for i in range(0,len(field),2)]
                    for j in (0,1):
                        fields=sum(w*mean((jobs[i*2][j],jobs[i*2+1][j])) for i,w in enumerate(FIELD_W))
                        which=range(2*side+j,20,4)
                        day=mean(100*(arm['rows'][i][0]-arm['rows'][i][1])for i in which)
                        stats=Counter()
                        for i in which:stats.update(arm['payments'][i])
                        cells.append(dict(level=lv,path=name,mode=mode,team=team,batch=j+1,day=day,field=fields,
                            value=.5*day+fields,casts=stats['respite/casts'],healed=stats['respite/regained'],
                            dice=stats['respite/spentDice'],inspiration=stats['respite/inspiration'],
                            magicActions=stats['respite/magicActions'],targets=stats['respite/recipients']))
                for family,chosen in [('day',arm['payments'][:20]),('field',arm['payments'][20:])]:
                    if not chosen:continue
                    counts=Counter()
                    for r in chosen:counts.update(r)
                    for tag,n in sorted(counts.items()):
                        if not tag.startswith('paid/'):continue
                        _,spell,route=tag.split('/')
                        if route=='slot' and spell not in q['prepared']:
                            gift=lv==20 and spell in ('Power Word Heal','Power Word Kill')
                            feat=name=='adept_at8_coverage' and lv>=8 and spell in (
                                'Chromatic Orb','Shatter','Fireball','Vitriolic Sphere','Wall of Force')
                            if not gift and not feat:raise ValueError(('unverified extra spell',lv,name,spell))
                        pays.append(dict(level=lv,path=name,mode=mode,group=family,spell=spell,route=route,count=n))
    for tier,(l,h) in enumerate(LEVELS,1):
        for team,batch in CELLS:
            for name in BARD_NAMES:
                for mode in ('hour','ten','noCast'):
                    block=[x for x in selected(cells,l,h,team,batch)if x['path']==name and x['mode']==mode]
                    effects.append(dict(tier=tier,team=team,batch=batch,path=name,mode=mode,
                        **{k:mean(v[k]for v in block)for k in ['day','field','value']},
                        casts=sum(v['casts']for v in block),healed=sum(v['healed']for v in block)))
    return cells,pays,book,effects



def verify(folder):
    receipt = json.loads((folder/'report.json').read_bytes())
    if (receipt['rankingEligible'] is not False or receipt['weightsChanged'] is not False or
        receipt['named']!=len(admitted()) or receipt['exposure']['people']!=len(portfolio_scan.roster())):
        raise ValueError('incorrect release or population')
    files=receipt['files']
    if {p.name for p in folder.iterdir()}!=set(files)|{'report.json'}:
        raise ValueError('changed evidence file set')
    for path,h in files.items():
        if Path(path).name!=path or checksum(folder/path)!=h:
            raise ValueError(('changed career evidence',path))
    for path,h in receipt['sources'].items():
        if not (ROOT/path).resolve().is_relative_to(ROOT) or checksum(ROOT/path)!=h:
            raise ValueError(('changed portfolio source',path))
    return receipt


def archive(work,scan,out):
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError('fresh external destination required')
    entries,fixed,policies,transitions=summarize_characters(work)
    cells,pays,book,effects=bard_data(work)
    report=exposure(scan)
    plan=json.loads((work/'plan.json').read_bytes())
    for engine in plan['engines'].values():
        directory=work/'engines'/engine
        meta=(directory/'adventure-engine.json').read_bytes()
        if sha256(meta).hexdigest()!=engine:raise ValueError('changed engine')
        if any(checksum(directory/k)!=h for k,h in json.loads(meta)['files'].items()):
            raise ValueError('changed executable')
    out.mkdir(parents=True)
    for label,rows in [('switch',transitions),('fighters',entries),('all',fixed),('reserve',policies),('bard-levels',cells),
                       ('bard-payments',pays),('bard-profiles',book),('bard-stages',effects)]:
        trial.write(out/(label+'.csv'),rows)
    balance=table(work/'respite.csv')
    if len(balance)!=220 or sum(int(r['samples']) for r in balance)!=220*256:
        raise ValueError('missing paid day outcomes')
    trial.write(out/'respite.csv',balance)
    split=table(work/'split.csv')
    if len(split)!=36 or any(int(r['wait-onlyTurn/deliveryChanged']) for r in split):
        raise ValueError('prior turn crossed an initiative boundary')
    trial.write(out/'split.csv',split)
    trial.write(out/'equipment.csv',[fighter.supplies(style,g,a) for style in ARMS
                                    for g,a in (('A',40),('B',20),('B',40),('B',60))])
    for file in (work/'paired.csv',work/'costs.csv',work/'plan.json',scan/'openings.csv'):
        b=gzip.compress(file.read_bytes(),mtime=0,compresslevel=9)
        (out/(file.name+'.gz')).write_bytes(b[:9]+b'\xff'+b[10:])
    sources=[HERE/n for n in ('career_replay.py','career_report.py','respite_followup.py','respite_isolation.py','career_bard.py','career_fighter.py','portfolio.py',
                              'portfolio_scan.py','revision.py','bard_respite.mjs','preparation_services.mjs',
                              'companion_skills.mjs','bard_selection/candidates.json')]
    sources+=[ROOT/'strength/function'/n for n in ('career_turn.mjs','career_rules.py','named_profiles.py','named_scenes.py')]
    sources+=[ROOT/'strength/build_scope.py',ROOT/'data/strength/inputs/build-manuscripts/sources.json']
    sources+=[ROOT/'5etools-src/data'/s for s in (
        'class/class-fighter.json','class/class-ranger.json','class/class-rogue.json','class/class-wizard.json',
        'class/class-bard.json','backgrounds.json','feats.json','items-base.json','items.json','spells/spells-xphb.json')]
    sample,={json.loads(p.read_bytes())['samples'] for p in (work/'results').glob('*.json')}
    detail=dict(edition='career-choices-v1',rankingEligible=False,weightsChanged=False,exposure=report,
        named=len(admitted()),inputs=len(plan['jobs']),engines=plan['engines'],samples=sample,
        daySeeds=trial.SEEDS,fieldSeeds=trial.FIELDS,
        bardDriver=checksum(work/'bard/instrumented.mjs'),followDriver=checksum(work/'bard/follow.mjs'),
        splitDriver=checksum(work/'bard/split-driver.mjs'),splitService=checksum(work/'bard/split.mjs'),
        sources={p.relative_to(ROOT).as_posix():checksum(p) for p in sources},
        files={p.name:checksum(p)for p in out.iterdir()})
    (out/'report.json').write_text(json.dumps(detail,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf8')
    return verify(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--work',type=Path)
    parser.add_argument('--openings',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.work and args.openings:
        result=archive(args.work.resolve(),args.openings.resolve(),args.out.resolve())
    elif args.work or args.openings:
        parser.error('both work and openings are needed')
    else:
        result=verify(args.out.resolve())
    print('verified',result['inputs'],result['named'],result['exposure']['total'])
