"""Private reviewer queue. Every grade remains a human/model editorial judgement, never a computed default."""
from __future__ import annotations
from collections import Counter,defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import csv,json,os,re,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'tmp/strength-vectors/stage'
def read(p):return sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
def h(s):return sha256(s if isinstance(s,bytes) else s.encode()).hexdigest()
def j(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def atomic(path,b):
 q=path.with_name(path.name+'.part');q.write_bytes(b);os.replace(q,path)
@lru_cache(maxsize=12)
def data(path):
 return json.loads((ROOT/path).read_bytes())
def at(doc,path):
 for key in path.strip('/').split('/') if path else ():
  key=key.replace('~1','/').replace('~0','~');doc=doc[int(key)] if isinstance(doc,list) else doc[key]
 return doc
def textparts(x):
 if isinstance(x,str):yield x
 elif isinstance(x,list):
  for v in x:yield from textparts(v)
 elif isinstance(x,dict):
  if x.get('name'):yield str(x['name'])
  for tag in ('entries','entry','items','rows'):
   if tag in x:yield from textparts(x[tag])
def run(destination):
 destination.mkdir(parents=True,exist_ok=True,mode=0o700);os.chmod(destination,0o700)
 db=read(D/'review-index.sqlite3');db.row_factory=sqlite3.Row;resource=read(D/'resource-index.sqlite3');resource.row_factory=sqlite3.Row
 ids={r['身份']:r for r in csv.DictReader((ROOT/'docs/work-notes/published-coverage/identities.csv').open(encoding='utf-8-sig'))}
 sc={r['identity']:r for r in csv.DictReader((D/'public-scope.csv').open(encoding='utf-8-sig'))}
 out=destination/'source-packets.sqlite3';tmp=out.with_name(out.name+'.part')
 if tmp.exists():tmp.unlink()
 store=sqlite3.connect(tmp);decision_counts=Counter();store.executescript("""
 CREATE TABLE packet(packet_id TEXT PRIMARY KEY,resource_id TEXT NOT NULL,source TEXT,feature_name TEXT NOT NULL,file TEXT NOT NULL,pointer TEXT NOT NULL,
 object_hash TEXT,excerpt TEXT,preview_status TEXT NOT NULL,material_inherits TEXT NOT NULL) WITHOUT ROWID;
 CREATE TABLE agenda(identity TEXT PRIMARY KEY,role TEXT NOT NULL,variant_family TEXT NOT NULL,target TEXT NOT NULL,original TEXT,
 authority TEXT NOT NULL,level_limit INTEGER NOT NULL,required_axes TEXT NOT NULL,
 share_group TEXT,review_status TEXT NOT NULL,reference_sections TEXT NOT NULL,examples TEXT NOT NULL) WITHOUT ROWID;
 CREATE TABLE feature(identity TEXT NOT NULL,level INTEGER NOT NULL,packet_id TEXT NOT NULL,kind TEXT NOT NULL,condition TEXT NOT NULL,
 FOREIGN KEY(packet_id) REFERENCES packet,PRIMARY KEY(identity,level,packet_id,kind)) WITHOUT ROWID;
 CREATE INDEX packet_reuse ON feature(packet_id);
 CREATE TABLE design_source(identity TEXT NOT NULL,axis TEXT NOT NULL,old_grade TEXT,existing_reason TEXT,status TEXT,
 source_line INTEGER,origin_sha256 TEXT,PRIMARY KEY(identity,axis)) WITHOUT ROWID;
 CREATE TABLE build_step(identity TEXT,variant TEXT,level INTEGER,source_line INTEGER,composed_classes TEXT,acquisition TEXT,PRIMARY KEY(identity,variant,level)) WITHOUT ROWID;
 """)
 saved={};counts=Counter();work=[]
 def packet(source):
  rid=source['id']
  if rid in saved:return saved[rid]
  ref=source['pointer'];file=source['file'];name=source['name'];key=h(rid+'|'+str(source['hash']))[:32];inh=[];excerpt='';reason='full source in linked original'
  if file.endswith('.json') and (ROOT/file).is_file():
   row=at(data(file),ref)
   if isinstance(row,dict):
    txt=' '.join(' '.join(textparts(row.get('entries',[]))).split());excerpt=txt[:400]
    if txt:reason='verbatim excerpt; exact full clause linked'
    for e in resource.execute("SELECT target_id FROM dependency WHERE source_id=? AND relation='inherits'",(rid,)):
     t=resource.execute("SELECT id,file,pointer,hash FROM resource WHERE id=?",(e[0],)).fetchone()
     if t:inh.append(dict(t))
    if not txt and inh:reason='inherited printed text; follow exact referenced object'
  store.execute('INSERT INTO packet VALUES(?,?,?,?,?,?,?,?,?,?)',(key,rid,source['source'],name,file,ref,source['hash'],excerpt,reason,j(inh)))
  saved[rid]=key;return key
 consumed=[]
 for doc in db.execute('SELECT * FROM document ORDER BY identity'):
  key=doc['identity'];isbuild=doc['role']=='build';who=ids.get(key,{})
  des=db.execute('SELECT * FROM design WHERE identity=? ORDER BY axis',(key,)).fetchall()
  missing=[r['axis'] for r in des if not r['grade'] or not r['rationale']]
  if not missing and doc['original_sha256'] and not doc['shared_source']:continue
  qty=sum(bool(row['grade']) for row in des)
  whys=sum(bool(row['grade']) and bool(row['rationale']) for row in des)
  if not doc['original_sha256']:decision='no same-edition manuscript'
  elif doc['shared_source']:decision='shared source needs branch-specific decision'
  elif qty==5:decision='all five grades survive; missing individual rationale'
  elif qty==0:decision='same-edition manuscript; no design grade recorded'
  else:decision='missing '+str(5-qty)+' design grade(s)'
  if doc['shared_source']:missing=[r['axis'] for r in des]
  decision_counts[decision]+=1
  notes=[dict(x) for x in db.execute("""SELECT ordinal,title,source_line,section_kind,contains_legacy_value FROM section WHERE identity=? AND section_kind IN
   ('source','role','editorial','mechanics','community','open_questions','design') AND length(body)>4 ORDER BY ordinal""",(key,))]
  family=who.get('领域来源') or (who.get('来源','')+'/'+who.get('名称','') if 'Mage of ' in key else 'Blood Hunter/Order of the Profane Soul/BH2022' if who.get('分支') else key)
  todo='shared text requires patron-specific review' if doc['shared_source'] else 'no current manuscript' if not doc['original_sha256'] else 'missing original design axis or reason'
  evidence={}
  if not isbuild:
   auth=sc[key];evidence={'source':auth['source'],'book':auth['licensed_book'],'rule_locator':auth['original_locator'],'edition_witness':auth['original_hash'],'publication':auth['evidence']}
  else:evidence={'manuscript':doc['origin_path'],'hash':doc['original_sha256']}
  store.execute('INSERT INTO agenda VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(key,doc['role'],who.get('本职','build'),doc['path'],doc['origin_path'],
   evidence.get('publication') or doc['authority'],int(who.get('截止级',20)),j(missing),family,todo,j(notes),j(evidence)))
  store.executemany('INSERT INTO design_source VALUES(?,?,?,?,?,?,?)',((key,r['axis'],r['grade'],r['rationale'],r['state'],r['source_line'],r['source_sha256']) for r in des))
  if isbuild:
   for row in db.execute('SELECT variant,level,source_line,class_levels,added_class FROM build_level WHERE identity=?',(key,)):store.execute('INSERT INTO build_step VALUES(?,?,?,?,?,?)',(key,*tuple(row)))
  else:
   for feature in resource.execute("""SELECT f.level,f.condition,r.id,r.source,r.name,r.file,r.pointer,r.hash,r.kind FROM feature_gate f JOIN resource r ON f.resource_id=r.id
       WHERE f.identity=? ORDER BY f.level,r.kind,r.name,r.id""",(key,)):
    pid=packet(feature)
    store.execute('INSERT OR IGNORE INTO feature VALUES(?,?,?,?,?)',(key,feature['level'],pid,feature['kind'],feature['condition']))
  counts[todo]+=1
  work.append({'identity':key,'role':doc['role'],'status':todo,'decision_class':decision,'old_grade_count':qty,'individual_reason_count':whys,'axes_to_review':missing,'source':evidence,'source_packet_group':family,
               'same_text_to_check':None,'original_manuscript':doc['origin_path'],'original_comments':[x['ordinal'] for x in notes],
               'instruction':'Read every named feature at its actual acquisition level, then review the five design axes independently. Prior grades and numerical performance are evidence only.'})
 bins=defaultdict(list)
 for key in [x['identity'] for x in work]:
  current=store.execute("""SELECT group_concat(packet_id,'|') FROM (SELECT packet_id FROM feature WHERE identity=? AND kind='subclassFeature' ORDER BY level,packet_id)""",(key,)).fetchone()[0]
  if current:bins[h(current)].append(key)
 same={k:v for v in bins.values() if len(v)>1 for k in v}
 for info in work:info['same_text_to_check']=sorted(x for x in same.get(info['identity'],[]) if x!=info['identity'])
 assert store.execute('PRAGMA foreign_key_check').fetchone() is None;store.commit();store.close();os.replace(tmp,out)
 # Contiguous equal-family items improve reuse, though each host is still reviewed on its own.
 work.sort(key=lambda x:(x['source_packet_group'],x['identity']))
 fns=[]
 for i in range(0,len(work),10):
  f=destination/f'batch-{i//10+1:03d}.jsonl'
  atomic(f,(''.join(j(z)+'\n' for z in work[i:i+10])).encode());fns.append({'file':f.name,'records':len(work[i:i+10]),'sha256':h(f.read_bytes())})
 result={'identity_count':len(work),'reasons':dict(counts),'decision_classes':dict(decision_counts),'source_packets':len(saved),'batches':fns,'source_sha256':h(out.read_bytes()),
         'review_index':h((D/'review-index.sqlite3').read_bytes()),'queue_is_private':True,'grades_generated':0,'source_corpus':'public only'}
 atomic(destination/'manifest.json',(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode());print(len(work),dict(counts),len(saved),len(fns))
if __name__=='__main__':run(Path(sys.argv[1]))
