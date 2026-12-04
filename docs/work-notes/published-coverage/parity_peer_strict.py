"""Check the final living-target and workshop-turn ruling against the actual peer-only coordinates."""
import json
from collections import Counter
from pathlib import Path
from library import HERE,TMP,read,write
from parity_peer_inputs import WHO,WORK,frozen_packet,from_archive,public
from run_trial import digest

def workshop():
    source=HERE/'barbs-official-workshop-endpoints.csv';rows=list(read(source))
    assert {(int(r['等级']),r['身份'],int(r['队伍']),int(r['确认'])) for r in rows}=={
        (l,k,j,n) for l in (17,18,19,20) for k in WHO for j in (0,1) for n in (0,1)}
    measured={};rolls=Counter();maximum=0.;used_difference=0.;different=[]
    for l in (17,18,19,20):
        arc=frozen_packet(f'source/standard/level-{l}.json.gz')
        for row in arc:
            if row[0]=='day' and row[1] in WHO and row[2]==18:
                for j in (0,1):measured[l,row[1],row[3],j]=row[4+j]
    fields=('总达成','战斗','民事','主岗','副岗','双岗')
    for r in rows:
        lv,k,sh,n=int(r['等级']),r['身份'],int(r['队伍']),int(r['确认'])
        old=measured[lv,k,sh,n]
        assert max(abs(x-float(r['原'+key])) for x,key in zip(old,fields))<1e-10
        err=max(abs(x-float(r['现'+key])) for x,key in zip(old,fields));maximum=max(maximum,err)
        used_difference=max(used_difference,abs(old[0]-float(r['现总达成'])))
        if err>1e-12:different.append((lv,k,sh,n,err))
        rolls[lv]+=int(float(r['本原始构筑实际银光次数']))
    for lv in (17,18,19,20):
        z=from_archive(lv)['day']
        for k in WHO:
            for sh in (0,1):
                both=[float(r['现总达成']) for r in rows if int(r['等级'])==lv and r['身份']==k and int(r['队伍'])==sh]
                ref=[float(r['现总达成']) for r in rows if int(r['等级'])==lv and r['身份']=='Ref' and int(r['队伍'])==sh]
                assert len(both)==len(ref)==2
                recon=50*(sum(both)-sum(ref));assert abs(recon-z[k,18,sh])<1e-9
    return {'source':source.name,'sha256':digest(source),'levelRepetitionSeats':len(rows),'confirmedNumbers':len(rows)*6,
        'actualObservedBarbsPaymentsAcrossPrintedRows':dict(rolls),'largestDifferenceInAnyOfSix':maximum,'largestUsedCompletionDifference':used_difference,
        'changed':different}

def local_inputs():
    from prepare import readzip
    from setting_damage import STANDARD_DAY
    profiles=Counter();forms=Counter();types=Counter();world=readzip(WORK/'actors/world.json.gz')
    for lv in range(1,21):
        f=f'level-{lv}.json.gz'
        for g in ('actors','fixed-native'):
            data=readzip(WORK/g/f)
            ids={i for windows in data['families'].values() for win in windows for gear in win for chosen,p in gear for i in chosen}
            for i in ids:
                p=data['profiles'][i];profiles[g]+=1
                if p.get('short'):forms[p['short']]+=1
                if p.get('publication'):forms['publication: '+p['cls']]+=1
    assert not forms
    plan=json.loads((WORK/'plan.json').read_text('utf8'))
    def targets(lv,env):
        ix=sum(int(lv)>=gate for gate in (5,11,17))
        native=world['settingThreats'].get(env,[[]]*4)[ix]
        return native if native else STANDARD_DAY[ix]
    names={n for key in plan for lv,env in [key.split('/',1)] for n in targets(lv,env)}
    types.update(world['monsters'][k]['type'] for k in names);assert 'object' not in types
    certificate=HERE/'barbs-official-local-living-rolls.csv'
    checks=list(read(certificate));actual=set()
    for r in checks:
        lv,env,day=int(r['实际等级']),r['地方'],int(r['双岗日']);f=f'level-{lv}.json.gz'
        assert r['第一输入SHA256']==digest(WORK/'actors'/f)
        assert r['第二输入SHA256']==digest(WORK/'fixed-native'/f)
        assert int(r['冒险日付款与结果变化确认甲'])==int(r['冒险日付款与结果变化确认乙'])==0
        assert r['唯一敌方数据块']==targets(lv,env)[day%5]
        actual.add((lv,env,day))
    expected={(int(key.split('/',1)[0]),key.split('/',1)[1],day) for key,row in plan.items() for day in row['days']}
    assert actual==expected and len(checks)==len(actual)==498
    return {'localGroups':len(plan),'trueProfilesBySource':dict(profiles),'subclassFeaturePackages':sum(forms.values()),'localCreatureTypes':dict(types),
            'localDistinctStatBlocks':len(names),'sourcePlan':digest(WORK/'plan.json'),'sourceWorld':digest(WORK/'actors/world.json.gz'),
            'guardedLocalQualificationDays':len(actual),'distinctStatBlocksInTheseThreeDuties':len({r['唯一敌方数据块'] for r in checks}),
            'bothConfirmationEffects':0,'localCertificate':certificate.name,'localCertificateSHA256':digest(certificate)}

def run():
    w=workshop();l=local_inputs();src=HERE/'barbs_guard_engine.py'
    stamp=public()
    import hashlib
    selected={k:v for k,v in stamp['files'].items() if k.startswith(('local/','standard/')) and k.endswith('.json.gz')}
    aggregate=hashlib.sha256(json.dumps(selected,sort_keys=True).encode()).hexdigest()
    receipt={'workshop':w,'regionalInputEligibility':l,'auditedFunctionalLevelFiles':aggregate,'numberOfFunctionalLevelFiles':len(selected),
      'scopeOfWorkshop':'standard T4 day 18 only; settingDay has no workshop',
      'independentField':{'scoredJobs':26,'fullJobs':17,'newTurnRefresh':False,'commonReactionContextsMarkedAbstractCreature':2,
        'guardedSource':src.name,'guardedSHA256':digest(src),'rules':digest(HERE/'barbs_roll_subject.mjs')}}
    path=HERE/'parity-peer-final-trigger-checks.json'
    if path.exists():receipt={**json.loads(path.read_text('utf8')),**receipt}
    path.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
    print(w['confirmedNumbers'],w['largestDifferenceInAnyOfSix'],w['largestUsedCompletionDifference'],l['localDistinctStatBlocks'],flush=True)
if __name__=='__main__':run()
