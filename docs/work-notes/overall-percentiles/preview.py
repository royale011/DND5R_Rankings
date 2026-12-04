"""Reproduce the original calibration comparison or query the accepted per-tier reference."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from strength.changes import Scenario
from strength.edits import separate_day_mix
from strength.release import hydrate
from strength.percentiles import Reference, approved, class_weights, read_reference, lookup
from strength.scoring import Scores
from strength.storage import PUBLIC, checksum, write_json

VERSION = 'v2.41.4-strength-b79e12fca8d74aa8'
MANIFEST = 'a73736de48f550372dcdabbce7b312d7e708a6709b97476c431ea118ca256899'
OFFICIAL = {'wotc_official', 'wotc_official_digital'}


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))



def build(output):
    manifest_file = PUBLIC/'releases'/VERSION/'release.json'
    if checksum(manifest_file) != MANIFEST:
        raise ValueError('The signed reference edition has changed')
    manifest = json.loads(manifest_file.read_bytes())
    tables = PUBLIC/'score-tables'/VERSION
    receipts = json.loads((tables/'scores-manifest.json').read_bytes())
    for name in ('全部阶段与环境.csv', '收录范围.csv'):
        if checksum(tables/name) != receipts['files'][name]: raise ValueError(name)
    basis = hydrate(PUBLIC, ('score-basis.sqlite3','baseline.sqlite3'), version=VERSION)
    if receipts['score_basis_sha256'] != manifest['files']['score-basis.sqlite3']['sha256']:
        raise ValueError('Table and numerical matrix have different versions')
    bank = Scores(basis)
    scope = {r['identity']:r for r in read_rows(tables/'收录范围.csv') if r['status']=='included'}
    primary = [r for r in read_rows(tables/'全部阶段与环境.csv') if r['书目']=='same' and r['主副版本']=='采用']
    rows = {(r['身份'],int(r['Tier'])):r for r in primary}
    base = bank.evaluate()
    eligible = {k for k,r in base.items() if r.subject.shelf=='same' and r.subject.identity_key in scope}
    if (len(scope),len(eligible)) != (559,2192) or eligible!=rows.keys() or len(rows)!=len(primary):
        raise ValueError('The eligible primary publication must have one row per identity and tier')
    for k,r in rows.items():
        if float(r['未舍入综合分'])!=base[k].primary.continuous: raise ValueError(('score disagrees',k))
    core = {k for k,s in scope.items() if s['group']=='官方' and s['role']=='base'}
    classes = {k:bank.by_key[k].class_name for k,s in scope.items() if s['role']=='subclass' and s['authority'] in OFFICIAL}
    if set(classes.values())!=core or (len(core),len(classes))!=(13,143): raise ValueError('Reference roster changed')
    weights = class_weights(classes)
    frozen = {'schema':1, 'status':'proposal','reference_id':'official-subclasses-equal-class-2026-12-04-v1',
              'release':VERSION,'manifest_sha256':MANIFEST,
              'score_field':'primary.continuous','shelf':'same','class_weight':'equal; equal subclasses within each class',
              'ties':'strictly lower weight plus half the tied weight; compare unrounded scores',
              'official_subclasses':[{'identity':k,'class':classes[k],'scores':[base[k,t].primary.continuous for t in range(1,5)]} for k in sorted(classes)],
              'published_score_counts':{str(t):sorted(Counter(float(r['未舍入综合分']) for (k,lv),r in rows.items() if lv==t).items()) for t in range(1,5)}}
    output.mkdir(parents=True,exist_ok=True)
    write_json(output/'reference.json', frozen)
    scenarios = {'原标准':{}, '伤害转给冒险日':{'policy':{'groups':{'damage':0,'days':.6}}},
                 'T4第一种冒险日频率加倍':{'scenes':[{'op':'mix','id':'adventure-days','parameters':{'shares':{'T4':[2,1,1,1,1]}}}]}}
    results = {name:bank.evaluate(separate_day_mix(Scenario.from_dict(case)).policy) if case else base for name,case in scenarios.items()}
    report = {'source':MANIFEST,'classes':dict(sorted(Counter(classes.values()).items())), 'scenarios':scenarios,'tiers':{}}
    with (output/'全收录百分位试读.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['阶段','身份','名称','本职','类型','原综合分（未舍入）','现行档','官方同阶P','全收录逐身份等权P','官方逐子职等权P','官方同阶z','官方同阶偏差值','伤害转给冒险日后综合分','映射原标准P','该偏好内重新标定P','T4冒险日频率调整后综合分','映射原标准P（日频率）','该日频率内重新标定P'])
        for t in range(1,5):
            all_scores = {k:float(r['未舍入综合分']) for (k,tier),r in rows.items() if t==tier}
            refs = {name:Reference.make({k:data[k,t].primary.continuous for k in classes},weights) for name,data in results.items()}
            official=read_reference(frozen,t); flat=Reference.make({k:all_scores[k] for k in classes},dict.fromkeys(classes,1))
            all_ref=Reference.make(all_scores,dict.fromkeys(all_scores,1))
            real_ps={k:official.percentile(x) for k,x in all_scores.items()}
            normal_errors={k:abs(real_ps[k]-official.metrics(x)['normal_P']) for k,x in all_scores.items()}
            conservative=max(normal_errors,key=normal_errors.get)
            q={str(p):official.quantile(p) for p in (5,10,25,50,75,90,95,99)}
            stage={'sample':len(all_scores),'reference':len(classes),'mean':official.mean,'sd':official.sd,'q':q,
                   'min':official.scores[0],'max':official.scores[-1],
                   'outside_counts':[sum(x<official.scores[0] for x in all_scores.values()),sum(x>official.scores[-1] for x in all_scores.values())],
                   'probes':{str(x):official.metrics(x) for x in (42,45,50,55,57)},
                   'max_normal_p_error':{'id':conservative,'pp':normal_errors[conservative]},
                   'max_official_flat_pp':max(abs(real_ps[k]-flat.percentile(x)) for k,x in all_scores.items()),
                   'max_full_roster_pp':max(abs(real_ps[k]-all_ref.percentile(x)) for k,x in all_scores.items()),'examples':{}}
            report['tiers'][str(t)]=stage
            for k,x in sorted(all_scores.items(),key=lambda pair:(-pair[1],pair[0])):
                m=official.metrics(x);case=base[k,t];s=case.subject
                # Independently check the binary search against the weighted definition, including every tie.
                direct=50*sum(weights[a]*((all_scores[a]<x)+(all_scores[a]<=x)) for a in classes)/sum(weights.values())
                if direct!=m['P'] or refs['原标准'].percentile(x)!=direct:raise ValueError(('percentile disagrees',k,t))
                variants={}
                for name,data in results.items():
                    v=data[k,t].primary.continuous
                    variants[name]=[v,official.percentile(v),refs[name].percentile(v)]
                if k in ('Fighter','Wizard','Rogue','Cleric','Wizard/Chronurgy Magic/EGW','Artificer/Artillerist/EFA','Cleric/Hunt Domain/HelianasGuidetoMonsterHunting'):
                    stage['examples'][k]=variants
                writer.writerow([t,k,s.zh,s.class_name,s.kind,repr(x),rows[k,t]['现行档位'],m['P'],all_ref.percentile(x),flat.percentile(x),m['z'],m['hensachi'],*variants['伤害转给冒险日'],*variants['T4第一种冒险日频率加倍']])
    write_json(output/'checks.json',report)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True);commands.add_parser('build')
    query=commands.add_parser('lookup');query.add_argument('tier',type=int,choices=range(1,5));query.add_argument('score',type=float)
    args=parser.parse_args()
    if args.command=='build':build(HERE)
    else:print(json.dumps(lookup(approved()[0],args.tier,args.score),ensure_ascii=False))
