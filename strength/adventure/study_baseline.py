"""Closed Study-only control for the signed courier, one selected opening per identity.

All reported quantities concern one common task and are ineligible for ranking.
Each named trajectory keeps its manuscript and active multiclass identity.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile

from strength.function.source_world import definition
from . import field_edition, inputs, named_selection, party_edition, source_census
from . import matched_party_rules as fixture
from .live_pilot import ROOT, HERE, sha, tree, encode, write
from .native_edition import once
from .reassessment_report import table
from .source_access import stamp

VERSION='study-delivery-control-v2'
SEEDS=tuple(range(55111,55123))
DEADLINES=(180,84)
CONDITIONS=((180,False),(84,False),(84,True))
require=party_edition.require
SCRIPT='3a318cb1c0982f7d94f3d009c256c01a62d7c609cd2b8545fee82aff8a55288e'
POLICY='c5857b598cf57a9701f67e3917b23a7c4761343ec05cae9eb0a8fb8cfc32590c'


def publication():
    path=named_selection.ROSTER
    require(sha((ROOT/path).read_bytes())==named_selection.PINS[path],'wrong released roster')
    return json.loads((ROOT/path).read_bytes())


def seat(name,identity,cohort,raw,source,proof):
    require(type(raw['level']) is int and raw['level'] in fixture.LEVELS and
            raw['cls'] and raw['hp']>0 and raw['speed']>0,'unbound physical profile')
    return dict(pick=name,identity=identity,sourceId=source,profile=raw,profileSha256=stamp(raw),
                cohort=str(cohort),level=raw['level'],cls=raw['cls'],short=raw['short'],**proof)


def named_rows(work,index,level,keys,world):
    from strength.damage import named_cards
    from strength.function.named_profiles import raw
    from strength.storage import read_only
    from contextlib import closing
    # Each first card is checked against the published witness. Every later
    # card must match a fresh, separate reconstruction of the complete course.
    manifest=named_selection._isolated()
    directory=work/'named'
    directory.mkdir()
    named_cards.build_cards(directory,source_dir=index,original_inputs=True)
    with closing(read_only(directory/named_cards.PERSONAL_ARCHIVE)) as db:
        proofs={(r['id'],r['variant'],r['level']):r['proof'] for r in db.execute('SELECT * FROM build')}
    seen=set()
    for subject in manifest['identities']:
        key=subject['identity']
        if key not in keys:
            continue
        for course in subject['trajectories']:
            branch=course['variant']
            proof=course['levels'][level-1]
            card=named_cards.card(directory,key,level,branch)
            require(proofs[key,branch,level]==proof['card_sha256'] and
                    (card['id'],card['level'],card['variant'],card['source_sha256'])==
                    (key,level,branch,subject['manuscript']['sha256']), 'different named card')
            name=key if branch=='default' else key+'#'+branch
            require(name not in seen,'duplicate named seat')
            seen.add(name)
            yield seat(name,key,1,raw(card,world,historical=True),'named:'+proof['card_sha256'],
                       dict(variant=branch,manuscript=subject['manuscript'],career=card['levels']))
    require(keys=={q['identity'] for q in manifest['identities'] if q['identity'] in keys},
            'missing named subject')


def cold_seat(key, level, world, census):
    packet=inputs.produce(key,level)
    row=packet['profiles'][0]
    raw=row['alternatives'][0]
    require(packet['identity']==key and packet['level']==level and packet['window']==packet['stock']==0
            and not packet['paid'] and packet['variant']=='same','wrong opening')
    h=stamp(packet)
    if census:
        case=source_census.stamp(dict(identity=key,level=level))
        original=json.loads((census/'cases'/(case+'.json')).read_bytes())
        first=original['alternatives'][0]
        require(original['input_sha256']==h and original['identity']==key and original['level']==level and
                first['profile_sha256']==stamp(raw) and first['weight']==row['weight'] and
                first['family']==first['alternative']==0,'different submitted alternative')
    cohort=packet['cohort']
    require(cohort in world and packet['world']==world[cohort], 'different source environment')
    proof=dict(variant='same',family=0,alternative=0,familyWeight=row['weight'],inputSha256=h)
    return seat(key,key,cohort,raw,f"{packet['input_edition']}:{h}#/profiles/0/alternatives/0",proof)


def assemble(work,index,level,requested=None,census=None):
    require(type(level) is int and level in fixture.LEVELS,'invalid trial level')
    work=work.resolve()
    require(not work.exists() and not work.is_relative_to(ROOT) and
            not work.is_relative_to(index.resolve()),'use a new external directory')
    release=publication()
    require(all(sha((index/f).read_bytes())==h for f,h in release['index']['verified_hashes'].items()),
            'changed public index')
    scope=source_census.selected(index)
    names=set(release['formal_only'])
    require(len(scope)==release['cold_admitted_count'] and not names.intersection(scope) and
            len(scope)+len(names)==release['formal_count'],'incomplete roster')
    want=names|set(scope) if requested is None else set(requested)
    require(want and (requested is None or len(want)==len(requested)) and want<=names|set(scope),
            'unregistered or duplicate request')
    excluded={k for k in want-names if scope[k]['limit_level']<level}
    require(want-excluded,'no active level')
    work.mkdir(parents=True)
    selected={}
    with inputs.full_vocabulary():
        worlds={i:definition(i) for i in (0,1,4)}
    for k in sorted(((want-excluded)-names)|set(fixture.SUPPORT.values())):
        selected[k]=cold_seat(k,level,worlds,census)
    if want & names:
        for item in named_rows(work,index,level,want & names,worlds[1]):
            require(item['pick'] not in selected,'collision with a regular selection')
            selected[item['pick']]=item
    examined=sorted(n for n,r in selected.items() if r['identity'] in want)
    require({selected[n]['identity'] for n in examined}==want-excluded,'requested seat not covered')
    return selected,examined,sorted(excluded),worlds


def travel_control(raw):
    """Replace only the party factory and the optional road segment."""
    raw=once(raw,b'const [{openParty},',b"""import {openStudy as openParty} from './study_party.mjs';
import {travel} from './study_travel.mjs';
const [,""")
    raw=once(raw,b'deadline=180,considerTime=false',b'deadline=180,considerTime=false,dash=false')
    raw=once(raw,b'  let session,paper;',b"""  let session,paper;
  const journey=dash?travel(distance,recipe.dashRef):null;""")
    raw=once(raw,b"6*Math.ceil(distance/o.own.state.speed)", b"(journey?6:6*Math.ceil(distance/o.own.state.speed))")
    raw=once(raw,b"if(kind==='walk')return {ok:true,effects:",b"""if(kind==='walk'&&journey&&!journey.finish(e.own.state.speed))return {ok:true,apply:true};
      if(kind==='walk')return {ok:true,apply:!!journey,effects:""")
    raw=once(raw,b"if(kind==='study'&&e.phase==='begin')",b"""if(kind==='walk'&&journey){journey.advance(e.now,state().speed);return;}
      if(kind==='study'&&e.phase==='begin')""")
    return once(raw,b'return {seed,sourceSnapshot:',b'return {seed,travel:journey?.log()??[],sourceSnapshot:')


def build(work,index,level,requested=None,census=None):
    selected,examined,excluded,worlds=assemble(work,index,level,requested,census)
    parent=party_edition.build(work,[f'{s}:{level}:0:0:0:0' for s in fixture.SUPPORT.values()])
    field_edition.verify(parent)
    raw=(HERE/'matched_party.mjs').read_bytes()
    policy=(HERE/'matched_party_policy.mjs').read_bytes()
    require(sha(raw)==SCRIPT and sha(policy)==POLICY,'changed reference fixture')
    raw=travel_control(raw)
    action='5etools-src/data/actions.json'
    h,rule=party_edition.document(action)
    require(h=='691dc03cdf01d79d58d5881c134b1be01a668ced5f400828b9b39fd66941b5e5'
            and rule['action'][6]['name']=='Dash' and rule['action'][6]['source']=='XPHB','unreviewed Dash')
    metadata=dict(fixture.evidence(),version=VERSION,support=fixture.SUPPORT,parent=parent.name,
                  selections=selected,examined=examined,excluded=excluded,worlds=worlds,level=level,
                  parentScript=SCRIPT,parentPolicy=POLICY,conditions=CONDITIONS,seeds=SEEDS,
                  dashRef=party_edition.source_ref(action,'/action/6',rule['action'][6]),
                  rankingEligible=False,spellAccess=False,producer=sha(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage=Path(tmp)/'control'
        write(stage/'recipe.json',encode(metadata))
        write(stage/'matched_party.mjs',raw)
        write(stage/'matched_party_policy.mjs',policy)
        for name in ('study_party.mjs','study_check.mjs','study_travel.mjs'):
            write(stage/name,(HERE/name).read_bytes())
        data=encode(tree(stage))
        write(stage/'manifest.json',data)
        folder=work/sha(data)
        stage.rename(folder)
    field_edition.verify(folder)
    return folder,metadata


def assess(r,entry):
    """Exact d20 distribution for this uninterrupted, single signed handoff."""
    f=r['observed']
    require(r['sourceId']==entry['sourceId'] and f['speed']==entry['profile']['speed']
            and f['skill']=='Investigation' and f['dc']==14 and f['exhaustion']==0
            and f['dice'] in (1,2) and r['deadline'] in DEADLINES,'wrong Study profile')
    scores=[max(f['floor'],n)+f['mod'] for n in range(1,21)]
    miss=sum(n<f['dc'] for n in scores)
    hit=1-Fraction(miss,20)**f['dice']
    # Study, request, release, 300-foot journey, accept. Exclusive cutoff.
    require(type(r['dash']) is bool and (r['deadline'],r['dash']) in CONDITIONS,'unreviewed travel')
    speed=f['speed']*(2 if r['dash'] else 1)
    travel=6*((300+speed-1)//speed)
    arrival=24+travel
    timely=arrival<r['deadline']
    require([s['seed'] for s in r['seeds']]==list(SEEDS),'changed seeds')
    passes=completed=0
    for s in r['seeds']:
        require(len(s['rolls'])==f['dice'] and all(type(n) is int and 1<=n<=20 for n in s['rolls'])
                and s['total']==max(scores[n-1] for n in s['rolls']), 'invalid Study check')
        passed=s['total']>=f['dc']
        if passed and r['dash']:
            remaining=300
            for tick,leg in enumerate(s['travel'],1):
                require(remaining>0 and leg['from']==300-remaining and leg['speed']==f['speed']
                        and leg['dash']==(remaining>f['speed']) and leg['at']==18+6*tick,
                        'invalid travel action or missing turn')
                remaining=max(0,remaining-speed)
                require(leg['to']==300-remaining,'movement did not reach its reported position')
            require(remaining==0 or not timely,'incomplete dash route')
        else:
            require(not s['travel'],'unexpected dash')
        if passed and timely:
            require(s['elapsed']==arrival, 'travel or action accounting mismatch')
        require(s['delivered'] is (passed and timely), 'handoff differs from independent calculation')
        passes+=int(passed)
        completed+=int(s['delivered'])
    require(passes==r['passed'] and completed==r['delivered'],'incorrect trial count')
    return dict(level=entry['level'],identity=entry['identity'],variant=entry['variant'],
                deadline=r['deadline'],dash=r['dash'],speed=f['speed'],arrival=arrival,mod=f['mod'],floor=f['floor'],
                dice=f['dice'],checks=passes,received=completed,attempts=len(SEEDS),checkChance=str(hit),
                receivedChance=str(hit if timely else 0),profile=entry['profileSha256'],trace=r['trace'])


def run(work,index,level,requested=None,census=None):
    folder,meta=build(work,index,level,requested,census)
    data=subprocess.check_output(['node','--v8-pool-size=1',str(folder/'study_check.mjs')],
                                 cwd=ROOT,timeout=1200)
    field_edition.verify(folder)
    field_edition.verify(work/meta['parent'])
    raw=json.loads(data)
    require([(r['seat'],r['deadline'],r['dash']) for r in raw]==[(n,t,d) for n in meta['examined'] for t,d in CONDITIONS],
            'incomplete comparison')
    rows=[]
    seen={}
    for r in raw:
        facts=[(x['seed'],x['rolls'],x['total']) for x in r['seeds']]
        require(seen.setdefault(r['seat'],facts)==facts,'timing altered the initial Study')
        rows.append(assess(r,meta['selections'][r['seat']]))
    summary=dict(edition=VERSION,level=level,identities=len({r['identity'] for r in rows}),
                 seats=len(meta['examined']),excluded=meta['excluded'],bundle=folder.name,
                 parent=meta['parent'],rankingEligible=False,receipt=sha(data),table=sha(table(rows)),
                 scope='one Study control; no spell, recovery, special actions or class scoring')
    write(work/'receipts.json',data)
    write(work/'seats.csv',table(rows))
    write(work/'report.json',encode(summary))
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('work','index'):
        parser.add_argument('--'+key,required=True,type=Path)
    parser.add_argument('--census',type=Path)
    parser.add_argument('--level',type=int,required=True)
    parser.add_argument('--identity',action='append')
    a=parser.parse_args()
    print(run(a.work.resolve(),a.index.resolve(),a.level,a.identity,a.census))
