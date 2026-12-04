"""Compare paid native menus, complete solver output, and every persistent action row before changing writers."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,importlib.util,json,os,sqlite3,sys,time,threading
from . import actions
from .assignment import registered_slot,SLOTS
from .cards import all_builds
from .handoff import atomic
from .store import ROOT,connection,digest,file_sha

PREVIOUS='d7bb372a1ccc1972b5a4a020c5ee2d6ba53723c9815e06992bb4342c88b0789b'

def predecessor(module):
    name=__package__+'._graph_before_'+module
    file=ROOT/'tmp/strength-vectors/damage-code'/PREVIOUS/(module+'.py')
    spec=importlib.util.spec_from_file_location(name,file);obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj;spec.loader.exec_module(obj);return obj

def graph_hash(db):
    h=hashlib.sha256();counts={}
    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        fields=','.join(r[1] for r in db.execute('PRAGMA table_info('+table+')'));n=0
        for row in db.execute('SELECT * FROM '+table+' ORDER BY '+fields):
            values=[{'hex':v.hex()} if isinstance(v,bytes) else v for v in row]
            h.update(digest((table,values)).encode());n+=1
        counts[table]=n
    if list(db.execute('PRAGMA foreign_key_check')):raise ValueError('incomplete graph relationship')
    return h.hexdigest(),counts

def fixtures(stage):
    from dpr.resource_matrix.model import targets
    examples=[('Wizard/Theurgy/Zeal Domain (PSA)/PSA','Wizard',20,'ranged_aoe'),
              ('Druid','Druid',20,'close_sustained'),('Paladin/Oath of Castigation/CrookedMoon24','Paladin',15,'close_sustained'),
              ('Warlock/Archfey Patron/XPHB','Warlock',19,'ranged_aoe')]
    for who,cls,lv,lane in examples:
        slot=SLOTS[registered_slot(who,cls,lv,'same')][0]
        file=stage/('damage-actions-pc-'+slot.lower()+'.sqlite3')
        if not file.is_file():file=ROOT/'tmp/strength-vectors/pc-production'/slot/'damage-actions.sqlite3'
        with closing(connection(file)) as src:
            key=src.execute("""SELECT a.profile,m.key,m.source_version FROM actor_card a JOIN menu_use u ON a.key=u.card
                JOIN menu m ON u.menu=m.key WHERE a.identity=? AND a.shelf='same' AND a.level=? AND u.lane=? ORDER BY a.profile LIMIT 1""",(who,lv,lane)).fetchone()
        card=next(c for c in all_builds(who,lv,'same') if c.label==key[0])
        alt=card.ports[lane.replace('aoe','burst')] if lane.endswith('aoe') else []
        yield who,key[1],(cls,lv,lane,card.ports[lane],alt,targets()[lv,lane],card.scopes,key[2])

def run(stage):
    from .execute import calculate
    from .sampler import Sampler
    from .graph_write_batch import busy,write
    stage=Path(stage);old=predecessor('actions');before=predecessor('execute');before.actions=old
    samples=list(fixtures(stage));metrics={};hashes={};receipts=[];ordered=[]
    with TemporaryDirectory(dir=stage.parent) as temp:
        scratch=Path(temp)
        for label,menu in [('old',old.save_menu),('new',actions.save_menu)]:
            folder=scratch/label
            with closing(actions.create_catalog(folder)) as db:
                times=[]
                for repeat in range(4):
                    start=time.perf_counter()
                    for who,expected,values in samples:
                        if menu(db,*values)!=expected:raise ValueError(('funded native identity',who,label))
                        db.commit()
                    times.append(time.perf_counter()-start)
                metrics[label]=times;hashes[label]=graph_hash(db)
        if hashes['old']!=hashes['new']:raise ValueError('native graph rows differ')
        for who,lv,lane,want_paid in [('Fighter',1,'close_burst',False),('Bard',4,'ranged_aoe',True)]:
            card=next(c for c in all_builds(who,lv) if c.selected==want_paid);values=[]
            with Sampler(scratch/'rolls','official',card.cls,lv,local_only=True) as shared:
                for name,solver in [('old',before.calculate),('new',calculate)]:
                    raw=solver(scratch/name,who,'same',card,lane,sampler=shared,scenario='paired graph storage control')
                    values.append((raw[0],raw[1],digest(raw[2])))
            if values[0]!=values[1]:raise ValueError(('complete paid case',who,lv,lane))
            receipts.append({'case':[who,lv,lane,card.label],'menu':values[0][0],'measurement':values[0][1],'complete_physical':values[0][2]})
        for name in ('old','new'):
            with closing(connection(scratch/name/'damage-actions.sqlite3')) as db:ordered.append(graph_hash(db))
        if ordered[0]!=ordered[1]:raise ValueError('funded actors, every candidate/route, every ordered offer or settlement differs')
        path=scratch/'contended.sqlite3';held=threading.Event();calls=[]
        def temporarily_occupied():
            with closing(sqlite3.connect(path)) as rival:
                rival.execute('CREATE TABLE once_only(a TEXT PRIMARY KEY)');rival.commit()
                rival.execute('BEGIN IMMEDIATE');held.set();time.sleep(.23);rival.commit()
        worker=threading.Thread(target=temporarily_occupied);worker.start();held.wait(4)
        with closing(sqlite3.connect(path,timeout=.01)) as claimant:
            start=time.monotonic()
            def submit():
                calls.append(1);claimant.execute('INSERT INTO once_only VALUES(?)',(receipts[0]['measurement'],))
            write(claimant,submit);elapsed=time.monotonic()-start
            if calls!=[1] or claimant.execute('SELECT a FROM once_only').fetchall()!=[(receipts[0]['measurement'],)]:
                raise ValueError('the same paid physical result was not committed exactly once under contention')
        worker.join()
    if not busy(sqlite3.OperationalError('database is locked')) or busy(sqlite3.OperationalError('disk I/O error')):raise ValueError('invalid transient-error filter')
    out={'predecessor_source':PREVIOUS,'native_menu_cases':[(w,inp[1],inp[2],len(inp[3])+len(inp[4]),k) for w,k,inp in samples],
         'all_native_rows_sha256':hashes['old'][0],'full_ledger_sha256':ordered[0][0],'full_tables':ordered[0][1],
         'actual_funded_controls':receipts,'cold_then_three_warm_wall_seconds':metrics,
         'legacy_writer_contended_for_seconds':elapsed,'actual_paid_output_submissions':len(calls),
         'new_write_source':{n:file_sha(Path(__file__).with_name(n)) for n in ('actions.py','execute.py','graph_write_batch.py')}}
    atomic(stage/'damage-graph-writer-controls.json',json.dumps(out,ensure_ascii=False,indent=2).encode());return out

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),ensure_ascii=False))
