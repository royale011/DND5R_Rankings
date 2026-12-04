"""Persist signed, hand-authored source-specific judgements without generating grades."""
from pathlib import Path
import csv,hashlib,json,os,sqlite3,sys
AXES=('设计质量','主题','能力设计质量','主题与能力关联度','结构成熟度')
GRADES=set('S S- A+ A A- B+ B B- C+ C C- D+ D D- E+ E F'.split())
ROOT=Path(__file__).resolve().parents[2];STAGE=ROOT/'tmp/strength-vectors/stage'
SCHEMA="""
CREATE TABLE IF NOT EXISTS design_addition(identity TEXT NOT NULL,axis TEXT NOT NULL,grade TEXT NOT NULL,rationale TEXT NOT NULL,
 source_ids TEXT NOT NULL,origin_lines TEXT NOT NULL,edition TEXT NOT NULL,review_kind TEXT NOT NULL,author_receipt TEXT NOT NULL,
 PRIMARY KEY(identity,axis)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS commentary(identity TEXT NOT NULL,section_kind TEXT NOT NULL,body TEXT NOT NULL,source_ids TEXT NOT NULL,
 edition TEXT NOT NULL,author_receipt TEXT NOT NULL,PRIMARY KEY(identity,section_kind)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS source_citation(id TEXT PRIMARY KEY,acquired INTEGER,title TEXT NOT NULL,locator TEXT NOT NULL,
 source_hash TEXT,grant_condition TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS receipt(batch TEXT PRIMARY KEY,hash TEXT NOT NULL,identities INTEGER NOT NULL,judgements INTEGER NOT NULL) WITHOUT ROWID;
"""
def pack(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def sha(x):return hashlib.sha256(x if isinstance(x,bytes) else x.encode()).hexdigest()
def readonly(p):return sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
def commit(file,stage=STAGE):
 review=readonly(stage/'review-index.sqlite3');resources=readonly(stage/'resource-index.sqlite3');review.row_factory=sqlite3.Row;resources.row_factory=sqlite3.Row
 official={r['identity']:r for r in csv.DictReader((stage/'public-scope.csv').open(encoding='utf-8-sig'))}
 path=stage/'design-edits.sqlite3';out=sqlite3.connect(path);out.executescript(SCHEMA)
 original=file.read_bytes();tag=sha(original);rows=json.loads(original);changes=0
 try:
  for note in rows:
   k=note['identity'];doc=review.execute('SELECT * FROM document WHERE identity=?',(k,)).fetchone()
   if not doc:raise KeyError(k)
   source=[dict(r) for r in resources.execute("SELECT f.level,f.condition,r.id,r.name,r.kind,r.locator,r.hash FROM feature_gate f JOIN resource r ON f.resource_id=r.id WHERE f.identity=? ORDER BY f.level,r.kind,r.name,r.id",(k,))]
   before={r['axis']:dict(r) for r in review.execute('SELECT * FROM design WHERE identity=?',(k,))}
   links=[];comment=note.get('commentary')
   for ref in note['refs']:
    finds=[a for a in source if a['name'].casefold()==ref.casefold() or a['id']==ref]
    if not finds and ref.startswith('line:') and doc['origin_path']:
     nr=int(ref.split(':')[1]);finds=[dict(id='text:'+doc['original_sha256']+':'+str(nr),name='原稿证据',level=None,locator=doc['origin_path']+'#L'+str(nr),hash=doc['original_sha256'],condition='original commentary')]
    if not finds and ref.startswith('doc:'):
     rel,ptr=ref[4:].split('#',1);owner=ROOT/rel
     if not owner.is_file() or rel.startswith('homebrews'):raise KeyError(ref)
     h=sha(owner.read_bytes());finds=[dict(id='source:'+h+':'+ptr,name=ptr,level=None,locator=rel+'#'+ptr,hash=h,condition='printed supplemental rules')]
    if not finds:raise ValueError(('unresolved nominated evidence',k,ref))
    for a in finds:
     id=a['id'];links.append(id)
     out.execute('INSERT OR IGNORE INTO source_citation VALUES(?,?,?,?,?,?)',(id,a['level'],a['name'],a['locator'],a['hash'],a['condition']))
   links=list(dict.fromkeys(links));assert links
   lines=[dict(title=u[0],line=u[1]) for u in review.execute("SELECT title,source_line FROM section WHERE identity=? AND section_kind IN ('source','mechanics','editorial','design') ORDER BY ordinal",(k,))] if doc['origin_path'] else []
   for item in note['axes']:
    axis,grade,reason=item
    if axis not in AXES or grade not in GRADES or not reason.strip():raise ValueError((k,item))
    fix=bool(note.get('review_kind')=='invalid_legacy_design_scale' and before[axis]['grade'] and before[axis]['grade'] not in GRADES)
    if before[axis]['grade'] and not doc['shared_source'] and not fix:raise ValueError(('do not overwrite original grade',k,axis))
    kind='patron-specific; shared historical grade separately retained' if doc['shared_source'] else 'new source-verified review' if not doc['origin_path'] else 'previously ungraded axis only'
    if fix:kind='invalid_legacy_design_scale; separately reassessed against current edition; original grade and reason retained in review index'
    existing=out.execute('SELECT grade,rationale FROM design_addition WHERE identity=? AND axis=?',(k,axis)).fetchone()
    if existing and existing!=(grade,reason):raise ValueError(('conflicting new judgement',k,axis))
    out.execute('INSERT OR IGNORE INTO design_addition VALUES(?,?,?,?,?,?,?,?,?)',(k,axis,grade,reason,pack(links),pack(lines),'design-rubric-v2.1',kind,tag));changes+=1
   if comment:
    for section,body in comment.items():
     old=out.execute('SELECT body FROM commentary WHERE identity=? AND section_kind=?',(k,section)).fetchone()
     if old and old[0]!=body:raise ValueError(('conflicting commentary',k,section))
     out.execute('INSERT OR IGNORE INTO commentary VALUES(?,?,?,?,?,?)',(k,section,body,pack(links),'v2.41.4 + cited partner/UA text',tag))
  out.execute('INSERT OR REPLACE INTO receipt VALUES(?,?,?,?)',(file.name,tag,len(rows),changes));out.commit()
 finally:out.close();review.close();resources.close()
 print(file.name,len(rows),changes)
if __name__=='__main__':commit(Path(sys.argv[1]))
