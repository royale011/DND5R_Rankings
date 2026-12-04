"""A bidirectional checkout of two real first-level assays in isolated, initially empty ledgers."""
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import sys
from .store import ROOT,connection,create,digest,file_sha


def run(op,record):
    from .source_snapshot import pin
    pin()
    from . import allocations as alloc,cross_host as cross
    from .assignment import policy,original_slot,owner_ok,SLOTS
    from .handoff import atomic
    from .replay import result_tables
    home=ROOT/'tmp/strength-vectors';actual=home/'stage';qa=home/'runtime/cross-host-acceptance'/record['generation']
    if not record['generation'].startswith('probe-') or not record['generation'][6:].isdigit():raise ValueError('invalid isolated control folder')
    stage=qa/'stage';alloc.STAGE=stage;alloc.NEXT_READ=0.;alloc.TOKEN=None;alloc.CURRENT={};cross.STAGE=stage
    cases=(('Fighter','same',1),('Fighter [已付款本职]','same',1));ed=policy()['edition']
    if op=='init':
        stage.mkdir(parents=True,exist_ok=True);(qa/'packets').mkdir(exist_ok=True);pc=qa/'pc-production';pc.mkdir(exist_ok=True)
        for name in ('public-scope.csv','public-scope-ready.json','damage-hosts.json'):
            atomic(stage/name,(actual/name).read_bytes())
        with closing(create(stage)) as db,closing(connection(actual/'damage.sqlite3')) as source,db:
            result_tables(db)
            db.executemany('INSERT OR IGNORE INTO source VALUES(?,?,?,?)',source.execute('SELECT * FROM source'))
            for who,shelf,lv in cases:
                r=source.execute('SELECT * FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()
                db.execute('INSERT OR IGNORE INTO identity VALUES(?,?,?,?,?,?)',tuple(r));ids=list(source.execute('SELECT * FROM cell WHERE who=? AND level=?',(r['id'],lv)))
                for cell in ids:
                    db.execute('INSERT OR IGNORE INTO cell VALUES(?,?,?,?)',tuple(cell))
                    for table in ('personal','full'):
                        raw=source.execute('SELECT * FROM '+table+' WHERE cell=?',(cell['id'],)).fetchone()
                        if raw:db.execute('INSERT OR REPLACE INTO '+table+' VALUES('+','.join('?' for _ in raw)+')',tuple(raw))
        with closing(sqlite3.connect(pc/'pc-cohorts.sqlite3')) as d,d:
            d.execute('CREATE TABLE IF NOT EXISTS unit(edition TEXT,identity TEXT,shelf TEXT,level INTEGER,rule TEXT,slot INTEGER,pid INTEGER,birth INTEGER,state TEXT,updated REAL,PRIMARY KEY(edition,identity,shelf,level,rule)) WITHOUT ROWID')
        with closing(connection(stage/'damage.sqlite3')) as d:count=d.execute('SELECT count(*) FROM current_cell').fetchone()[0]
        return {'host':cross.host(),'stage':str(stage),'source_bundle':pin(),'signed_cells_before':count}
    if op=='eligible':
        who,sh,lv=record['case'];return owner_ok(stage,who,'Fighter',lv,{'resources':[],'scenes':[]},sh,fresh=True)
    if op=='reserve':return cross.reserve(stage,record['grant_request'])
    if op=='propose':return cross.propose(stage,record['grants'])
    if op in ('prepare','commit','head','returned'):
        return cross.dispatch(op,record['body'],stage)
    if op=='work':
        grant=record['grant'];assert grant['receiver']==cross.host()
        ok=cross.work_one(stage,grant);assert ok
        ledger=stage if os.name=='posix' else qa/'pc-production'/SLOTS[grant['pc_slot']][0]
        return {'actual':cross.verified_case(ledger,grant['case']),'file':str(ledger/'exports'/json.loads((stage/'damage-work/cross-host/completed'/(grant['proof']+'.json')).read_bytes())['packet'])}
    if op=='read':
        g=record['grant'];who,sh,lv=g['case'];index=original_slot(who,'Fighter',lv);ledger=actual if index is None else home/'pc-production'/SLOTS[index][0]
        original=cross.verified_case(ledger,g['case'])
        try:cross.untouched(ledger,g['case'])
        except ValueError:pass
        else:raise ValueError('an independently published true case would have been transferred')
        return original
    if op=='check_packet':
        from .handoff import accept
        g=record['grant'];packet=qa/'packets'/cross.packet_id(record['name']);answer=accept(stage,packet)
        return {'actual':cross.verified_case(stage,g['case']),'received':answer['cells'],'packet':answer['sha256']}
    raise ValueError(op)


def paired():
    from .artifacts import SSH,BASE
    from .handoff import atomic
    import subprocess,shlex,time
    if os.name!='nt':raise ValueError('run the two-host acceptance from its authenticated Windows coordinator')
    generation='probe-'+str(time.time_ns());report={'scope':'isolated test, no published assignment or numerical row changed','generation':generation,'cases':[]}
    def call(machine,op,value,*,cpu=False):
        req=json.dumps({'generation':generation,**value},ensure_ascii=False).encode();program=['-B','-X','utf8','-m','strength.damage.cross_controls',op]
        if machine=='NERO-PC':
            args=[sys.executable,*program]
            if cpu:args=[sys.executable,'-B','-m','strength.windows_cpu','--tag','orchestration','--slots','1','--wait','1800','--',*args]
        else:
            cmd=['python3',*program]
            if cpu:cmd=['python3','strength/flow_cpu.py','--wait','1800','--tag','dpr-source-publish','1','--',*cmd]
            args=[*SSH,'cd '+shlex.quote(BASE)+' && '+shlex.join(cmd)]
        child=subprocess.run(args,input=req,capture_output=True,cwd=ROOT,timeout=2200)
        if child.returncode:raise RuntimeError((machine,op,child.stderr.decode(errors='replace')[-2500:]))
        return json.loads(child.stdout.decode('utf8').splitlines()[-1])
    stages={h:call(h,'init',{}) for h in ('NERO-PC','NERO-FLOW')}
    assert all(v['signed_cells_before']==0 for v in stages.values()) and len({v['source_bundle'] for v in stages.values()})==1
    for case,donor,recipient in [(['Fighter','same',1],'NERO-FLOW','NERO-PC'),(['Fighter [已付款本职]','same',1],'NERO-PC','NERO-FLOW')]:
        g=call(donor,'reserve',{'grant_request':{'case':case,'receiver':recipient}})
        assert not call(donor,'eligible',{'case':case}) and not call(recipient,'eligible',{'case':case})
        proposal=call('NERO-PC','propose',{'grants':[g]});acks={h:call(h,'prepare',{'body':proposal}) for h in stages}
        try:call(donor,'commit',{'body':{'proposal':proposal,'acknowledgments':{donor:acks[donor]}}})
        except RuntimeError as exc:
            if 'both host acknowledgments are required' not in str(exc):raise
        else:raise AssertionError('one acknowledgment started an unsanctioned receiver')
        final={'proposal':proposal,'acknowledgments':acks};a=call(donor,'commit',{'body':final});b=call(recipient,'commit',{'body':final});assert a==b
        assert not call(donor,'eligible',{'case':case}) and call(recipient,'eligible',{'case':case})
        paid=call(recipient,'work',{'grant':g},cpu=True);path=Path(paid['file']);name=path.name
        from .cross_host import packet_id
        packet_id(name)
        local=Path(stages['NERO-PC']['stage']).parent/'packets'/name;remote=stages['NERO-FLOW']['stage'].rsplit('/',1)[0]+'/packets/'+name
        cmd=f'put "{path.as_posix()}" "{remote}"\n' if recipient=='NERO-PC' else f'get "{paid["file"]}" "{local.as_posix()}"\n'
        subprocess.run(['sftp','-q','-b','-','-l','24576',*SSH[1:]],input=cmd.encode(),check=True,cwd=ROOT)
        checked=call(donor,'check_packet',{'grant':g,'name':name});repeated=call(donor,'check_packet',{'grant':g,'name':name})
        historic=call(donor,'read',{'grant':g})
        assert paid['actual']==checked['actual']==repeated['actual'] and checked['received']==6
        assert {k:r['values'] for k,r in historic.items()}=={k:r['values'] for k,r in paid['actual'].items()}
        report['cases'].append({'case':case,'origin':donor,'actual_receiver':recipient,'edition':g['source']['rules_revision'],'source_grant':g['proof'],
              'both_plan_sha256':a,'unrounded_values':{k:r['values'] for k,r in paid['actual'].items()},'fixed_proofs':{k:r['proof'] for k,r in paid['actual'].items()},
              'physical_packet':name,'compared_scalars':60,'repeated_merge_identical':True,'historical_ten_exact':True})
    heads=[call(h,'head',{'body':{}}) for h in stages];assert heads[0]==heads[1] and len(heads[0]['grants'])==2
    report.update(expected_original_executors_excluded=True,independent_verifying_hosts=list(stages),final_test_plan=heads[0]['sha256'],compared_unrounded_scalars=120)
    f=ROOT/'tmp/strength-vectors/stage/damage-cross-host-controls.json';atomic(f,json.dumps(report,ensure_ascii=False,indent=2).encode());return {'sha256':file_sha(f),'verified':120}


if __name__=='__main__':
    value=paired() if sys.argv[1]=='paired' else run(sys.argv[1],json.loads(sys.stdin.buffer.read()));print(json.dumps(value,ensure_ascii=False))
