"""Reader view of the separate formation study. Never included in scoring data."""
import csv
import json
from math import isclose

from .storage import ROOT,checksum

PATH=ROOT/'docs/work-notes/career-options-20261218'
KITS=('support','reach','control','thorns')
BARDS=('low_coverage','control_shared_support','adept_at8_coverage')
MODES=('hour','noCast','ten')


def dataset(path=PATH):
    manifest=json.loads((path/'report.json').read_bytes())
    if (manifest['edition']!='career-choices-v1' or manifest['rankingEligible'] is not False
            or manifest['weightsChanged'] is not False or manifest['samples']!=256):
        raise ValueError('unexpected career study')
    def read(label):
        name=label+'.csv'
        if checksum(path/name)!=manifest['files'][name]:raise ValueError('modified study table '+name)
        with (path/name).open(encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))
    def index(label,*fields):
        entries=read(label)
        result={(int(r['tier']),r['team'],int(r['batch']),*(r[k]for k in fields)):r for r in entries}
        if len(result)!=len(entries):raise ValueError('duplicate comparison')
        return result

    raw=index('fighters','stock','kit')
    transitions=index('switch','stock','attacks')
    bard=index('bard-stages','path','mode')
    spend=index('reserve','stock','kit')
    if (len(raw),len(bard),len(spend))!=(200,180,160):
        raise ValueError('incomplete study')
    if len(transitions)!=80:raise ValueError('missing feat history')
    scores=path.with_name('wizard-options-20261218')
    school_manifest=json.loads((scores/'report.json').read_bytes())
    if school_manifest.get('rankEligible') is not False or checksum(scores/'stages.csv')!=school_manifest['files']['stages.csv']:
        raise ValueError('different Wizard research series')
    with (scores/'stages.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    if len(table)!=180:raise ValueError('incomplete Wizard stages')
    result={}
    for tier in range(1,5):
        for team,batch in (('both',0),('mixed',0),('bard',0),('both',1),('both',2)):
            prefix=tier,team,batch
            trial={}
            for s in ('20','40','60','recover'):
                kits={}
                for k in (KITS if s in ('20','40') else KITS[:1]):
                    a=raw[(*prefix,s,k)]
                    values=[float(a[key])for key in ('hybrid','archer','single','twin')]
                    if not isclose(sum(values[1:])/3,float(a['three']),abs_tol=1e-10):
                        raise ValueError('different archetype share')
                    if s in ('20','40'):
                        b=spend[(*prefix,s,k)]
                        if not isclose(float(b['regular']),values[0]-values[1],abs_tol=1e-10):
                            raise ValueError('changed paired reference')
                        values += [values[1]+float(b[key]) for key in ('reserve','heldout')]
                    kits[k]=[round(v,9)for v in values]
                if s in ('20','40'):
                    for n in ('2','3'):
                        change=transitions[(*prefix,s,n)]
                        kits['change'+n]=[round(float(change[k]),9)for k in ('hybrid','archer','single','twin')]
                trial[s]=kits
            trial['bard']=[[round(float(bard[(*prefix,b,m)]['day']),9) for m in MODES] for b in BARDS]
            trial['books']={}
            for r in table:
                if (int(r['tier']),r['team'],int(r['batch']))!=prefix:continue
                key=r['identity'].split('/')[1]
                v=[float(r[n]) for n in ('mixed','scout','weighted','naive')]
                if not isclose(v[0]*.75+v[1]*.25,v[2],abs_tol=1.e-8):
                    raise ValueError('unverified source proportions')
                trial['books'][key]=[round(x,9) for x in v]
            if len(trial['books'])!=9:raise ValueError('Wizard roster drift')
            result[f'{tier}/{team}/{batch}']=trial
    return result
