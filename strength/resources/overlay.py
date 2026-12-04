"""Sparse correction of whole purchased family menus, retaining earlier content-addressed shards."""
from pathlib import Path
from collections import defaultdict
from contextlib import closing
import hashlib,json,math,sqlite3,zlib
from .card_diff import families,ro
from .schema import PROFILE_SCHEMA,pack,digest
NAME='resource-choice-overlay.sqlite3'

def open_level(cat,filename,level):
    """Apply only an overlay named by the same manifest as the original shard."""
    from .catalog import _checked_file
    base,patch=cat.directory/filename,getattr(cat,'patch_directory',cat.directory)/NAME
    if NAME not in cat.expected:return None
    for path in (base,patch):
        st=path.stat();_checked_file(str(path.resolve()),st.st_size,st.st_mtime_ns,cat.expected[path.name])
    return attach(base,patch,level)

def staged_catalog(directory,patch_directory=None):
    """Also usable while constructing an update which has not yet been activated."""
    from .catalog import Catalog
    class Applied(Catalog):
        def __init__(self,d):
            super().__init__(d)
            if patch_directory is not None:
                self.patch_directory=Path(patch_directory)
                target=json.loads((self.patch_directory/'resource-manifest.json').read_bytes())
                if target['profile_overlay']['base_manifest_sha256']!=hashlib.sha256(self.manifest_bytes).hexdigest():
                    raise ValueError('overlay belongs to a different source-index release')
                if any(target['files'].get(k)!=v for k,v in self.expected.items()):raise ValueError('immutable resource shard changed')
                self.expected=target['files']
        def _part(self,kind,part):
            key=kind,part
            if kind=='profiles' and NAME in self.expected and key not in self.files:
                row=self.conn.execute('SELECT filename FROM shard WHERE kind=? AND part=?',key).fetchone()
                if not row:return None
                self.files[key]=open_level(self,row[0],int(part))
            return super()._part(kind,part)
    return Applied(directory)

def attach(base,delta,level):
    """A read-only logical SQLite partition. Negative row IDs cannot collide with old per-level IDs."""
    level=int(level)
    if not 1<=level<=20:raise ValueError(level)
    c=sqlite3.connect(':memory:',uri=True);c.row_factory=sqlite3.Row
    c.execute('attach database ? as baseline',(Path(base).resolve().as_uri()+'?mode=ro',))
    c.execute('attach database ? as amend',(Path(delta).resolve().as_uri()+'?mode=ro',))
    c.executescript(f"""
      CREATE TEMP VIEW profile AS SELECT b.* FROM baseline.profile b WHERE NOT EXISTS
          (SELECT 1 FROM amend.replacement r WHERE b.identity=r.identity AND b.variant=r.variant AND b.level=r.level)
        UNION ALL SELECT -n,identity,variant,level,profile,state_hash,provenance FROM amend.profile WHERE level={level};
      CREATE TEMP VIEW incidence AS SELECT b.* FROM baseline.incidence b WHERE EXISTS (SELECT 1 FROM profile p WHERE p.n=b.n)
        UNION ALL SELECT -a.n,a.window,a.stock,a.candidate,a.member,-a.mass FROM amend.incidence a JOIN amend.profile p ON p.n=a.n WHERE p.level={level};
      CREATE TEMP VIEW state_set AS SELECT * FROM baseline.state_set UNION ALL SELECT a.* FROM amend.state_set a WHERE NOT EXISTS (SELECT 1 FROM baseline.state_set b WHERE b.digest=a.digest);
      CREATE TEMP VIEW local_state AS SELECT * FROM baseline.local_state UNION ALL SELECT -n,hash FROM amend.local_state;
      CREATE TEMP VIEW local_resource AS SELECT * FROM baseline.local_resource UNION ALL SELECT -n,id FROM amend.local_resource;
      CREATE TEMP VIEW local_relation AS SELECT * FROM baseline.local_relation UNION ALL SELECT -n,state FROM amend.local_relation;
      CREATE TEMP VIEW local_mass AS SELECT * FROM baseline.local_mass UNION ALL SELECT -n,literal FROM amend.local_mass;
      CREATE TEMP VIEW state_member AS SELECT * FROM baseline.state_member UNION ALL SELECT -resource,-relation,-state FROM amend.state_member;
      CREATE TEMP VIEW configuration AS SELECT p.identity,p.variant,p.level,p.profile,i.window,i.stock,i.candidate,i.member,m.literal AS admitted_mass
        FROM incidence i JOIN profile p ON p.n=i.n JOIN local_mass m ON m.n=i.mass;
    """)
    c.execute('pragma query_only=on');return c

def create(base,fresh,work,output):
    from ..storage import write_json,checksum
    base,fresh,work,output=map(Path,(base,fresh,work,output));output.mkdir(parents=True,exist_ok=True)
    original=json.loads((base/'resource-manifest.json').read_bytes())
    done=json.loads((fresh/'cold-input-receipt.json').read_bytes())
    differences=json.loads((work/'all-menu-differences.json').read_bytes())
    classed=json.loads((work/'all-menu-executed.json').read_bytes())
    meta=json.loads((work/'full-semantic-rules.json').read_bytes())
    for file,tables in meta.items():
        for t,row in tables.items():
            if row[-2:]!=[0,0] and (file,t)!=('resource-index.sqlite3','input_file'):raise ValueError(('A printed coordinate or rules table also changed. It needs its own shard.',file,t,row))
    path=output/NAME
    if path.exists():raise FileExistsError('Use a new correction staging directory.')
    c=sqlite3.connect(path);c.executescript(PROFILE_SCHEMA)
    c.executescript("""CREATE TABLE replacement(identity TEXT,variant TEXT,level INTEGER,PRIMARY KEY(identity,variant,level)) WITHOUT ROWID;
    CREATE TABLE source_file(path TEXT,sha256 TEXT,PRIMARY KEY(path)) WITHOUT ROWID;
    CREATE TABLE source_generation(k TEXT PRIMARY KEY,v TEXT) WITHOUT ROWID;""")
    c.executemany('insert into source_file values(?,?)',done['input_sha256s'].items())
    c.execute('insert into source_generation values(?,?)',('cold_input_receipt_sha256',checksum(fresh/'cold-input-receipt.json')))
    known={};dictionaries=defaultdict(dict);records=[]
    def integer(table,field,value):
        mem=dictionaries[table]
        if value not in mem:mem[value]=c.execute(f'insert into {table}({field}) values(?)',(value,)).lastrowid
        return mem[value]
    for lvrow in differences['levels']:
        lv=lvrow['level'];filename=f'resource-profiles-L{lv:02}.sqlite3'
        if checksum(base/filename)!=original['files'][filename] or checksum(fresh/filename)!=done['output_files'][filename]:
            raise ValueError(('unverified output',lv))
        with closing(ro(fresh/filename))as new:
            changed=sorted({(i,v) for i,v,paid,wh in lvrow['different']})
            for identity,variant in changed:
                c.execute('insert into replacement values(?,?,?)',(identity,variant,lv))
                for n,label,h,prov in new.execute('select n,profile,state_hash,provenance from profile where identity=? and variant=?',(identity,variant)):
                    if h not in known:
                        body=new.execute('select payload from state_set where digest=?',(h,)).fetchone()[0]
                        if hashlib.sha256(zlib.decompress(body)).hexdigest()!=h:raise ValueError(h)
                        c.execute('insert into state_set values(?,?)',(h,body));idx=integer('local_state','hash',h);known[h]=idx
                        for rel,ids in json.loads(zlib.decompress(body))['selection'].items():
                            for rid in ids:c.execute('insert or ignore into state_member values(?,?,?)',(integer('local_resource','id',rid),integer('local_relation','state',rel),idx))
                    newn=c.execute('insert into profile(identity,variant,level,profile,state_hash,provenance) values(?,?,?,?,?,?)',(identity,variant,lv,label,h,prov)).lastrowid
                    for w,g,ca,m,mass in new.execute('select i.window,i.stock,i.candidate,i.member,m.literal from incidence i join local_mass m on m.n=i.mass where i.n=?',(n,)):
                        c.execute('insert into incidence values(?,?,?,?,?,?)',(newn,w,g,ca,m,integer('local_mass','literal',mass)))
                records.append((identity,variant,lv))
    c.commit()
    assert not c.execute('pragma foreign_key_check').fetchone()
    details={t:c.execute('select count(*) from '+t).fetchone()[0] for t in ('replacement','profile','state_set','incidence','state_member','source_file')}
    c.close()
    for q in differences['levels']:
        l=q['level'];name=f'resource-profiles-L{l:02}.sqlite3'
        with closing(attach(base/name,path,l))as combined,closing(ro(fresh/name))as target:
            want=families(target);restored=families(combined)
            if any(restored[k]!=v for k,v in want.items()):raise ValueError(('Combined view does not reproduce precisely the new legal choices',l))
    distribution=defaultdict(lambda:defaultdict(int))
    for row in classed:distribution[row['identity']]['unchanged_in_final_function' if row['actual_equals_fresh'] else 'different_in_final_function']+=1
    proof=dict(complete=True,base_resource_manifest=checksum(base/'resource-manifest.json'),from_release=checksum(base/'release.json'),
               cold_source_manifest=checksum(fresh/'resource-manifest.json'),cold_source_receipt=checksum(fresh/'cold-input-receipt.json'),
               resource_shard_checks=meta,whole_window_count=sum(r['windows'] for r in differences['levels']),
               changed_windows=len(classed),changed_subjects=len(differences['identities']),impacted=records,changed_function_windows=distribution,
               view_validation='Every admitted identity, variant, paid/ordinary preparation, 20 levels, all 4 x 4 positions',tables=details,physical_change='signed combat and function source comparisons are separate from searchable resource selections',
               overlay_bytes=path.stat().st_size,overlay_sha256=checksum(path))
    write_json(output/'resource-choice-overlay-proof.json',proof)
    new_manifest={**original,'files':{**original['files'],NAME:checksum(path)},'evidence_files':{**original.get('evidence_files',{}),'resource-choice-overlay-proof.json':checksum(output/'resource-choice-overlay-proof.json')},'profile_overlay':{'file':NAME,'base_manifest_sha256':proof['base_resource_manifest'],'levels':sorted({r[2] for r in records}),'generator':'strength.resources.cold_cards'}}
    write_json(output/'resource-manifest.json',new_manifest)
    return proof
if __name__=='__main__':
    import sys
    proof=create(*sys.argv[1:]);print(proof['tables'],proof['whole_window_count'],proof['changed_windows'],proof['overlay_bytes'],flush=True)
